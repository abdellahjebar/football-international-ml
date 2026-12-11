"""Cleaned data in a SQLite database (bonus of the brief, ADR 0006).

    python -m football_ml.database        # builds data/football.sqlite

Three tables: `matches` (the cleaned results with each team's Elo before the match), `teams` (records and current
Elo) and `predictions` (the final model on the test set, read from reports/predictions_test.csv). The analysis
queries are in sql/requetes.sql. The database is rebuilt from scratch each time, in a temporary file that replaces
the old one only once complete.
"""

import argparse
import os
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pandas as pd

from football_ml import analysis, cleaning, features

ROOT = Path(__file__).resolve().parents[2]
# data/football.sqlite by default; FOOTBALL_ML_DATABASE points elsewhere (the Docker services share a volume).
DATABASE = Path(os.environ.get("FOOTBALL_ML_DATABASE", ROOT / "data" / "football.sqlite"))
PREDICTIONS = ROOT / "reports" / "predictions_test.csv"
QUERIES = ROOT / "sql" / "requetes.sql"
TABLES = ("matches", "teams", "predictions")

SCHEMA = """
CREATE TABLE matches (
    match_id      INTEGER PRIMARY KEY,
    date          TEXT    NOT NULL CHECK (date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    year          INTEGER NOT NULL,
    home_team     TEXT    NOT NULL,
    away_team     TEXT    NOT NULL CHECK (away_team <> home_team),
    home_score    INTEGER NOT NULL CHECK (home_score >= 0),
    away_score    INTEGER NOT NULL CHECK (away_score >= 0),
    result        TEXT    NOT NULL CHECK (result IN ('H', 'D', 'A')),
    tournament    TEXT    NOT NULL,
    competition   TEXT    NOT NULL CHECK (competition IN ('friendly', 'qualification', 'tournament')),
    level         TEXT    NOT NULL,
    city          TEXT    NOT NULL,
    country       TEXT    NOT NULL,
    neutral       INTEGER NOT NULL CHECK (neutral IN (0, 1)),
    extreme_score INTEGER NOT NULL CHECK (extreme_score IN (0, 1)),
    home_elo      REAL    NOT NULL,
    away_elo      REAL    NOT NULL
);
CREATE INDEX matches_date ON matches (date);
CREATE INDEX matches_home_team ON matches (home_team);
CREATE INDEX matches_away_team ON matches (away_team);

CREATE TABLE teams (
    team          TEXT    PRIMARY KEY,
    matches       INTEGER NOT NULL CHECK (matches > 0),
    wins          INTEGER NOT NULL,
    draws         INTEGER NOT NULL,
    losses        INTEGER NOT NULL,
    goals_for     INTEGER NOT NULL,
    goals_against INTEGER NOT NULL,
    win_rate      REAL    NOT NULL,
    win_rate_low  REAL    NOT NULL,
    win_rate_high REAL    NOT NULL,
    elo           REAL    NOT NULL,
    first_match   TEXT    NOT NULL,
    last_match    TEXT    NOT NULL,
    CHECK (wins + draws + losses = matches)
);

CREATE TABLE predictions (
    match_id      INTEGER PRIMARY KEY REFERENCES matches (match_id),
    proba_h       REAL    NOT NULL CHECK (proba_h BETWEEN 0 AND 1),
    proba_d       REAL    NOT NULL CHECK (proba_d BETWEEN 0 AND 1),
    proba_a       REAL    NOT NULL CHECK (proba_a BETWEEN 0 AND 1),
    predicted     TEXT    NOT NULL CHECK (predicted IN ('H', 'D', 'A'))
);
"""

MATCH_KEY = ["date", "home_team", "away_team"]


def matches_table(results: pd.DataFrame, built: pd.DataFrame) -> pd.DataFrame:
    """The cleaned results with the Elo of both teams before each match (from `built`), numbered in date order."""
    table = results.assign(
        level=built["level"],
        home_elo=built["home_elo"],
        away_elo=built["away_elo"],
        date=results["date"].dt.strftime("%Y-%m-%d"),
        neutral=results["neutral"].astype(int),
        extreme_score=results["extreme_score"].astype(int),
    ).drop(columns=["total_goals", "goal_diff"])
    table.insert(0, "match_id", range(1, len(table) + 1))
    return table


def teams_table(results: pd.DataFrame, matches: pd.DataFrame, current: pd.DataFrame) -> pd.DataFrame:
    """Records of every team, its Elo after its last match (`current`, the builder's snapshot), first and last match."""
    appearances = pd.concat(
        [
            matches[["date", "home_team"]].set_axis(["date", "team"], axis=1),
            matches[["date", "away_team"]].set_axis(["date", "team"], axis=1),
        ]
    ).groupby("team")["date"]
    table = analysis.team_records(results).assign(
        elo=current["elo"].astype(float),
        first_match=appearances.min(),
        last_match=appearances.max(),
    )
    return table.rename_axis("team").reset_index()


def predictions_table(predictions: pd.DataFrame, matches: pd.DataFrame) -> pd.DataFrame:
    """The test predictions, linked to their match. Refuses a prediction that matches no match, or several."""
    predictions = predictions.assign(date=pd.to_datetime(predictions["date"]).dt.strftime("%Y-%m-%d"))
    # Two teams met twice on the same day in a few early matches: the key is unique only over the test period.
    candidates = matches.loc[matches["date"].isin(predictions["date"]), ["match_id", *MATCH_KEY]]
    linked = predictions.merge(candidates, on=MATCH_KEY, how="left", validate="one_to_one")
    if linked["match_id"].isna().any():
        missing = linked.loc[linked["match_id"].isna(), MATCH_KEY].head(3).to_dict("records")
        raise ValueError(f"Prédictions sans match correspondant, par exemple : {missing}")
    probabilities = linked[["proba_H", "proba_D", "proba_A"]]
    return pd.DataFrame(
        {
            "match_id": linked["match_id"].astype(int),
            "proba_h": probabilities["proba_H"],
            "proba_d": probabilities["proba_D"],
            "proba_a": probabilities["proba_A"],
            "predicted": probabilities.idxmax(axis=1).str.removeprefix("proba_"),
        }
    )


def build(path: Path = DATABASE, results: pd.DataFrame | None = None, predictions_path: Path = PREDICTIONS) -> Path:
    """Builds the database at `path` and returns it. The predictions are skipped if their file does not exist."""
    results = cleaning.load_clean_results() if results is None else results
    built, builder = features.build_features(results)
    matches = matches_table(results, built)
    tables = {"matches": matches, "teams": teams_table(results, matches, builder.snapshot())}
    if predictions_path.is_file():
        tables["predictions"] = predictions_table(pd.read_csv(predictions_path), matches)

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.unlink(missing_ok=True)
    try:
        with closing(sqlite3.connect(temporary)) as connection, connection:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.executescript(SCHEMA)
            for name, table in tables.items():
                table.to_sql(name, connection, if_exists="append", index=False)
            if problems := connection.execute("PRAGMA foreign_key_check").fetchall():
                raise sqlite3.IntegrityError(f"Clés étrangères invalides : {problems[:3]}")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return path


def read_queries(path: Path = QUERIES) -> dict[str, str]:
    """The queries of a SQL file, by name. Each query starts with a line `-- name: <name>`."""
    parts = re.split(r"^-- name: *(\S+) *$", path.read_text(encoding="utf-8"), flags=re.MULTILINE)
    return {name: query.strip() for name, query in zip(parts[1::2], parts[2::2], strict=True)}


def run_query(connection: sqlite3.Connection, query: str) -> pd.DataFrame:
    return pd.read_sql_query(query, connection)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Construit la base SQLite des matchs internationaux.")
    parser.add_argument("--output", type=Path, default=DATABASE, help="chemin de la base (défaut : %(default)s)")
    path = build(parser.parse_args(argv).output)
    with closing(sqlite3.connect(path)) as connection:
        counts = {
            table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]  # noqa: S608 (fixed names)
            for table in TABLES
        }
    print(f"Base construite : {path} ({', '.join(f'{table} {count}' for table, count in counts.items())})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

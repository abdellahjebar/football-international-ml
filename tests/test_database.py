import sqlite3
from contextlib import closing

import pandas as pd
import pytest

from football_ml import analysis, cleaning, database


@pytest.fixture(scope="module")
def results():
    return cleaning.load_clean_results()


@pytest.fixture(scope="module")
def path(results, tmp_path_factory):
    return database.build(tmp_path_factory.mktemp("db") / "football.sqlite", results=results)


@pytest.fixture(scope="module")
def connection(path):
    with closing(sqlite3.connect(path)) as connection:
        yield connection


def count(connection, table):
    return connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]  # noqa: S608


def test_tables_hold_every_match_team_and_test_prediction(connection, results):
    predictions = pd.read_csv(database.PREDICTIONS)

    assert count(connection, "matches") == len(results)
    assert count(connection, "teams") == analysis.team_records(results).shape[0]
    assert count(connection, "predictions") == len(predictions)


def test_team_records_match_pandas(connection, results):
    records = analysis.team_records(results)
    stored = pd.read_sql_query("SELECT team, matches, wins, draws, losses FROM teams", connection).set_index("team")

    pd.testing.assert_frame_equal(
        stored.sort_index(), records[["matches", "wins", "draws", "losses"]].sort_index(), check_dtype=False
    )


def test_constraints_reject_invalid_rows(path):
    # A separate connection, rolled back: the shared database stays untouched. Foreign keys are off by default.
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            connection.execute(
                "INSERT INTO matches VALUES (NULL, '2026-01-01', 2026, 'France', 'France', 1, 0, 'H', 'Friendly',"
                " 'friendly', 'friendly', 'Paris', 'France', 0, 0, 1500, 1500)"
            )
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            connection.execute("INSERT INTO predictions VALUES (999999, 0.5, 0.3, 0.2, 'H')")
        connection.rollback()


def test_predictions_without_a_match_are_refused(results, tmp_path):
    built = pd.DataFrame({"level": "friendly", "home_elo": 1500.0, "away_elo": 1500.0}, index=results.index)
    matches = database.matches_table(results, built)
    unknown = pd.DataFrame(
        {"date": ["2025-01-01"], "home_team": ["Atlantis"], "away_team": ["Lemuria"]}
        | {f"proba_{outcome}": [1 / 3] for outcome in "HDA"}
    )

    with pytest.raises(ValueError, match="sans match"):
        database.predictions_table(unknown, matches)


def test_a_failed_build_leaves_the_previous_database(results, tmp_path):
    path = tmp_path / "football.sqlite"
    path.write_bytes(b"previous")
    broken = tmp_path / "predictions.csv"
    pd.DataFrame(
        {"date": ["2025-01-01"], "home_team": ["Atlantis"], "away_team": ["Lemuria"]}
        | {f"proba_{outcome}": [1 / 3] for outcome in "HDA"}
    ).to_csv(broken, index=False)

    with pytest.raises(ValueError):
        database.build(path, results=results, predictions_path=broken)

    assert path.read_bytes() == b"previous"
    assert not path.with_name("football.sqlite.tmp").exists()


def test_every_query_runs_and_returns_rows(connection):
    queries = database.read_queries()

    assert len(queries) == 8
    for name, query in queries.items():
        assert not database.run_query(connection, query).empty, name


def test_queries_agree_with_pandas(connection, results):
    queries = database.read_queries()
    wins = database.run_query(connection, queries["plus_de_victoires"])
    biggest = database.run_query(connection, queries["plus_larges_victoires"])
    by_competition = database.run_query(connection, queries["precision_du_modele_par_competition"])
    predictions = pd.read_csv(database.PREDICTIONS)
    predicted = predictions[["proba_H", "proba_D", "proba_A"]].idxmax(axis=1).str.removeprefix("proba_")

    assert wins.loc[0, "team"] == analysis.team_records(results)["wins"].idxmax()
    assert biggest.loc[0, "margin"] == results["goal_diff"].abs().max()
    assert by_competition["matches"].sum() == len(predictions)
    overall = (by_competition["accuracy_pct"] * by_competition["matches"]).sum() / len(predictions)
    assert overall == pytest.approx(100 * (predicted == predictions["result"]).mean(), abs=0.1)


def test_main_builds_the_database(tmp_path, capsys):
    path = tmp_path / "out.sqlite"

    assert database.main(["--output", str(path)]) == 0
    assert path.is_file()
    assert "matches" in capsys.readouterr().out

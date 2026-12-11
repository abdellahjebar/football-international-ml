"""Preparation of the results for analysis and modelling (step 2 of the brief).

No match is removed: the raw data has no missing value, no identical row, and its extreme scores are
real matches (the world record, Australia 31-0 American Samoa in 2001, is one of them). They are
flagged instead, so each analysis decides what to do with them.
"""

import numpy as np
import pandas as pd

from football_ml import data

HOME_WIN, DRAW, AWAY_WIN = "H", "D", "A"
RESULTS = (HOME_WIN, DRAW, AWAY_WIN)

FRIENDLY, QUALIFICATION, TOURNAMENT = "friendly", "qualification", "tournament"
COMPETITIONS = (FRIENDLY, QUALIFICATION, TOURNAMENT)


def competition_type(tournament: pd.Series) -> pd.Series:
    """Friendly, qualification or tournament match.

    In the data, every qualifying competition ends with "qualification" and friendlies are "Friendly". Every
    other competition (World Cup, continental championships, Nations Leagues, regional cups) is a tournament.
    """
    kind = np.select(
        [tournament == "Friendly", tournament.str.endswith("qualification")],
        [FRIENDLY, QUALIFICATION],
        default=TOURNAMENT,
    )
    return pd.Series(kind, index=tournament.index, dtype="str")


def iqr_upper_fence(values: pd.Series, factor: float = 1.5) -> float:
    """Tukey's upper fence: third quartile plus `factor` times the interquartile range."""
    q1, q3 = values.quantile([0.25, 0.75])
    return float(q3 + factor * (q3 - q1))


def clean_results(results: pd.DataFrame) -> pd.DataFrame:
    """Sorted by date and enriched with the outcome, the goals, the type of competition and an extreme score flag.

    The sort is stable: matches of the same day keep the order of the file.
    """
    clean = results.sort_values("date", kind="stable").reset_index(drop=True)
    clean["result"] = pd.Series(
        np.select(
            [clean["home_score"] > clean["away_score"], clean["home_score"] == clean["away_score"]],
            [HOME_WIN, DRAW],
            default=AWAY_WIN,
        ),
        index=clean.index,
        dtype="str",
    )
    clean["total_goals"] = clean["home_score"] + clean["away_score"]
    clean["goal_diff"] = clean["home_score"] - clean["away_score"]
    clean["year"] = clean["date"].dt.year
    clean["competition"] = competition_type(clean["tournament"])
    clean["extreme_score"] = clean["total_goals"] > iqr_upper_fence(clean["total_goals"])
    return clean


def load_clean_results() -> pd.DataFrame:
    """The raw results, checked against their schema, then cleaned."""
    return clean_results(data.load_results())

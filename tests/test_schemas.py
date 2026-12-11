import pandas as pd
import pandera.errors
import pytest

from football_ml import schemas


def match(**changes):
    row = {
        "date": pd.Timestamp("2026-06-11"),
        "home_team": "Mexico",
        "away_team": "South Africa",
        "home_score": 2,
        "away_score": 0,
        "tournament": "FIFA World Cup",
        "city": "Mexico City",
        "country": "Mexico",
        "neutral": False,
    }
    return {**row, **changes}


def results(*rows):
    return pd.DataFrame(list(rows)).astype({"home_score": "int64", "away_score": "int64"})


def test_a_valid_match_passes():
    schemas.Results.validate(results(match()))


@pytest.mark.parametrize(
    ("changes", "rule"),
    [
        ({"home_score": -1}, "greater_than_or_equal_to"),
        ({"away_team": "Mexico"}, "deux_equipes_differentes"),
        ({"date": pd.Timestamp("1872-11-29")}, "greater_than_or_equal_to"),
        ({"date": pd.Timestamp.now().normalize() + pd.Timedelta(days=1)}, "pas_de_match_futur"),
        ({"tournament": ""}, "str_length"),
    ],
)
def test_a_broken_rule_stops_the_loading(changes, rule):
    with pytest.raises(pandera.errors.SchemaError, match=rule):
        schemas.Results.validate(results(match(**changes)))


def test_an_identical_row_is_refused():
    with pytest.raises(pandera.errors.SchemaError, match="unique"):
        schemas.Results.validate(results(match(), match()))


def test_two_meetings_on_the_same_day_with_different_scores_are_kept():
    # Tahiti v New Caledonia, February 1974: a series of friendlies recorded on one date.
    schemas.Results.validate(results(match(), match(home_score=1, away_score=2)))


def test_an_unexpected_column_is_refused():
    # Structural errors (columns) are grouped by pandera in SchemaErrors, even without lazy validation.
    with pytest.raises(pandera.errors.SchemaErrors, match="column 'attendance' not in DataFrameSchema"):
        schemas.Results.validate(results(match(attendance=80_000)))


def test_a_scorer_must_belong_to_one_of_the_two_teams():
    goal = {
        "date": pd.Timestamp("2026-06-11"),
        "home_team": "Mexico",
        "away_team": "South Africa",
        "team": "Brazil",
        "scorer": "X",
        "minute": 10.0,
        "own_goal": False,
        "penalty": False,
        "assist": None,
    }
    goals = pd.DataFrame([goal]).astype({"assist": "str"})
    goals["assist"] = pd.Series([None], dtype="str")

    with pytest.raises(pandera.errors.SchemaError, match="buteur_d_une_des_deux_equipes"):
        schemas.Goalscorers.validate(goals)

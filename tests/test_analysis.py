import numpy as np
import pandas as pd
import pytest
from scipy.stats import binomtest

from football_ml import analysis, cleaning


def matches(rows, neutral=False, tournament="Friendly"):
    """Clean results from (date, home team, away team, home score, away score) rows."""
    frame = pd.DataFrame(rows, columns=["date", "home_team", "away_team", "home_score", "away_score"])
    frame["date"] = pd.to_datetime(frame["date"])
    frame["tournament"] = tournament
    frame["neutral"] = neutral
    return cleaning.clean_results(frame)


@pytest.mark.parametrize(("wins", "matches_played"), [(19, 20), (95, 100), (0, 10), (10, 10)])
def test_wilson_interval_matches_scipy(wins, matches_played):
    low, high = analysis.wilson_interval(wins, matches_played)
    expected = binomtest(wins, matches_played).proportion_ci(method="wilson")

    assert (low, high) == pytest.approx((expected.low, expected.high), abs=1e-12)


def test_wilson_interval_penalises_small_samples():
    # Same 95 % win rate: the team with fewer matches gets a lower bound far below.
    small, large = analysis.wilson_interval([19, 95], [20, 100])[0]

    assert small == pytest.approx(0.764, abs=1e-3)
    assert large == pytest.approx(0.888, abs=1e-3)


def test_team_records_count_home_and_away_matches():
    results = matches([("2026-01-01", "A", "B", 2, 1), ("2026-01-02", "B", "A", 1, 1), ("2026-01-03", "C", "A", 0, 3)])

    records = analysis.team_records(results)

    assert records.loc["A", ["matches", "wins", "draws", "losses", "goals_for", "goals_against"]].tolist() == [
        3,
        2,
        1,
        0,
        6,
        2,
    ]
    assert records.loc["B", ["wins", "draws", "losses"]].tolist() == [0, 1, 1]
    assert records.loc["A", "win_rate"] == pytest.approx(2 / 3)
    assert records.loc["A", "win_rate_low"] < 2 / 3 < records.loc["A", "win_rate_high"]


def test_outcome_shares_in_h_d_a_order_with_missing_outcomes_at_zero():
    results = pd.concat(
        [
            matches([("2026-01-01", "A", "B", 2, 1), ("2026-01-02", "A", "B", 0, 0)]),
            matches([("2026-01-03", "A", "B", 1, 0)], neutral=True),
        ]
    )

    shares = analysis.outcome_shares(results, "neutral")

    assert shares.columns.tolist() == ["H", "D", "A"]
    assert shares.loc[False].tolist() == [0.5, 0.5, 0.0]
    assert shares.loc[True].tolist() == [1.0, 0.0, 0.0]


def test_association_measures_effect_size():
    home_wins = [("2026-01-01", "A", "B", 1, 0)] * 50
    away_wins = [("2026-01-01", "A", "B", 0, 1)] * 50
    linked = pd.concat([matches(home_wins), matches(away_wins, neutral=True)])
    unlinked = pd.concat([matches(home_wins + away_wins), matches(home_wins + away_wins, neutral=True)])

    assert analysis.association(linked, "neutral")["cramers_v"] == pytest.approx(1.0)
    independent = analysis.association(unlinked, "neutral")
    assert independent["cramers_v"] == pytest.approx(0.0)
    assert independent["p_value"] == pytest.approx(1.0)


def test_mean_goals_by_ranks_on_the_lower_bound_and_skips_single_matches():
    results = pd.concat(
        [
            # Many matches with 4 goals: narrow interval.
            matches([("2026-01-01", "A", "B", 2, 2), ("2026-01-02", "A", "B", 3, 1)] * 20, tournament="Big Cup"),
            # Higher mean, but only two very different matches: wide interval.
            matches([("2026-01-01", "C", "D", 9, 0), ("2026-01-02", "C", "D", 1, 0)], tournament="Small Cup"),
            matches([("2026-01-01", "E", "F", 10, 0)], tournament="Single"),
        ]
    )

    goals = analysis.mean_goals_by(results, "tournament")

    assert goals.index.tolist() == ["Big Cup", "Small Cup"]
    assert goals.loc["Small Cup", "mean"] > goals.loc["Big Cup", "mean"]
    assert (goals["low"] <= goals["mean"]).all()
    assert goals.loc["Small Cup", "low"] == 0
    assert (goals["mean"] <= goals["high"]).all()


def test_goals_per_year_fills_missing_years_and_weights_the_rolling_mean():
    results = matches(
        [
            ("2000-01-01", "A", "B", 1, 0),
            ("2000-02-01", "A", "B", 1, 0),
            ("2000-03-01", "A", "B", 1, 0),
            ("2002-01-01", "A", "B", 3, 2),
        ]
    )

    years = analysis.goals_per_year(results, window=3)

    assert years.index.tolist() == [2000, 2001, 2002]
    assert years["matches"].tolist() == [3, 0, 1]
    assert np.isnan(years.loc[2001, "mean_goals"])
    # 2001: (3 goals + 5 goals) / 4 matches, not the mean of the two yearly means.
    assert years.loc[2001, "rolling_mean_goals"] == pytest.approx(2.0)

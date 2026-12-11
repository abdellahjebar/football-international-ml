import numpy as np
import pandas as pd
import pytest

from football_ml import cleaning, features


def matches(rows):
    """Clean results from (date, home, away, home score, away score, tournament, neutral) rows."""
    columns = ["date", "home_team", "away_team", "home_score", "away_score", "tournament", "neutral"]
    frame = pd.DataFrame(rows, columns=columns)
    frame["date"] = pd.to_datetime(frame["date"])
    return cleaning.clean_results(frame)


@pytest.mark.parametrize(
    ("tournament", "level", "weight"),
    [
        ("FIFA World Cup", "world_cup", 60),
        ("Olympic Games", "world_cup", 60),
        ("UEFA Euro", "continental", 50),
        ("Confederations Cup", "continental", 50),
        ("FIFA World Cup qualification", "qualifier", 40),
        ("UEFA Nations League", "qualifier", 40),
        ("Gulf Cup", "tournament", 30),
        ("Friendly", "friendly", 20),
    ],
)
def test_competition_level_and_weight(tournament, level, weight):
    assert features.competition_level(tournament) == level
    assert features.LEVEL_WEIGHTS[level] == weight


@pytest.mark.parametrize(
    ("goal_difference", "multiplier"), [(0, 1), (1, 1), (-1, 1), (2, 1.5), (3, 1.75), (4, 1.875), (10, 2.625)]
)
def test_goal_multiplier(goal_difference, multiplier):
    assert features.goal_multiplier(goal_difference) == pytest.approx(multiplier)


def test_expected_score():
    assert features.expected_score(0) == pytest.approx(0.5)
    # 100 points of home advantage between equal teams: 64 % expected.
    assert features.expected_score(100) == pytest.approx(0.6401, abs=1e-4)
    assert features.expected_score(-200) == pytest.approx(1 - features.expected_score(200))


def test_elo_change_by_hand():
    # Equal teams, home friendly won 1-0: 20 x 1 x (1 - 0.6401).
    assert features.elo_change(1500, 1500, 1, 0, 20, neutral=False) == pytest.approx(7.198, abs=1e-3)
    # Equal teams, neutral World Cup match won 2-0: 60 x 1.5 x (1 - 0.5).
    assert features.elo_change(1500, 1500, 2, 0, 60, neutral=True) == pytest.approx(45)
    # A home draw between equal teams costs the home team points.
    assert features.elo_change(1500, 1500, 1, 1, 20, neutral=False) < 0


def test_first_match_starts_from_the_initial_rating_with_no_form():
    built, _ = features.build_features(matches([("2026-01-01", "A", "B", 1, 0, "Friendly", False)]))

    first = built.iloc[0]
    assert first["home_elo"] == first["away_elo"] == 1500
    assert first["home_matches"] == 0
    assert np.isnan(first["home_win_rate"])
    assert first["elo_expected"] == pytest.approx(0.6401, abs=1e-4)
    assert first["level"] == "friendly"


def test_variables_come_from_previous_matches_only():
    built, _ = features.build_features(
        matches(
            [
                ("2026-01-01", "A", "B", 3, 0, "Friendly", False),
                ("2026-01-02", "A", "C", 1, 1, "Friendly", True),
                ("2026-01-03", "B", "A", 2, 1, "Friendly", False),
            ]
        )
    )

    third = built.iloc[2]
    assert third["away_matches"] == 2
    assert third["away_win_rate"] == 0.5
    assert third["away_draw_rate"] == 0.5
    assert third["away_goals_for"] == 2.0
    assert third["away_goals_against"] == 0.5
    assert third["home_loss_rate"] == 1.0
    assert third["elo_diff"] < 0


def test_the_form_window_keeps_only_the_last_matches():
    rows = [(f"2026-01-0{day}", "A", "B", 1, 0, "Friendly", True) for day in range(1, 4)]
    rows.append(("2026-01-04", "A", "B", 0, 0, "Friendly", True))
    rows.append(("2026-01-05", "A", "B", 0, 0, "Friendly", True))

    built, _ = features.build_features(matches(rows), window=2)

    # Before the fifth match, the last two are a win and a draw; over all four, it would be 75 % wins.
    assert built.iloc[4]["home_win_rate"] == 0.5
    assert built.iloc[4]["home_draw_rate"] == 0.5
    assert built.iloc[4]["home_matches"] == 4


def test_a_match_never_sees_its_own_score():
    rows = [
        ("2026-01-01", "A", "B", 1, 0, "Friendly", False),
        ("2026-01-02", "A", "B", 2, 2, "Friendly", False),
    ]
    changed = [rows[0], ("2026-01-02", "A", "B", 9, 0, "Friendly", False)]

    original, _ = features.build_features(matches(rows))
    altered, _ = features.build_features(matches(changed))

    pd.testing.assert_series_equal(original.iloc[1], altered.iloc[1])


def test_two_matches_on_the_same_day_do_not_see_each_other():
    # Argentina and Uruguay played twice on 15 August 1916, in Avellaneda and in Montevideo.
    built, _ = features.build_features(
        matches(
            [
                ("1916-08-15", "Argentina", "Uruguay", 3, 1, "Copa Newton", False),
                ("1916-08-15", "Uruguay", "Argentina", 1, 2, "Copa Lipton", False),
            ]
        )
    )

    assert built["home_matches"].tolist() == [0, 0]
    assert built["home_elo"].tolist() == [1500, 1500]


def test_results_must_be_sorted_by_date():
    unsorted = pd.DataFrame({"date": pd.to_datetime(["2026-01-02", "2026-01-01"])})

    with pytest.raises(ValueError, match="triés par date"):
        features.build_features(unsorted)


@pytest.fixture(scope="module")
def real():
    results = cleaning.load_clean_results()
    built, builder = features.build_features(results)
    return results, built, builder


def test_real_data_future_matches_change_nothing_in_the_past(real):
    results, built, _ = real
    past = results[results["date"] < "2000-01-01"]

    truncated, _ = features.build_features(past)

    pd.testing.assert_frame_equal(truncated, built.loc[past.index])


def test_real_data_every_match_has_its_variables(real):
    results, built, _ = real

    assert built.index.equals(results.index)
    assert built[["home_elo", "away_elo", "elo_diff", "elo_expected"]].notna().all().all()
    # Ratings are zero-sum: their mean stays at the initial value.
    assert np.mean([state.elo for state in real[2].teams.values()]) == pytest.approx(1500)


def test_real_data_ratings_are_plausible(real):
    results, _, _ = real
    _, builder = features.build_features(results[results["date"] <= "2024-12-31"])

    top = builder.snapshot().head(10).index
    assert {"Spain", "Argentina", "France"} <= set(top)

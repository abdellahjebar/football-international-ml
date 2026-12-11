import pandas as pd
import pytest

from football_ml import cleaning


def results(rows):
    columns = ["date", "home_team", "away_team", "home_score", "away_score"]
    frame = pd.DataFrame(rows, columns=columns)
    frame["date"] = pd.to_datetime(frame["date"])
    frame["tournament"] = "Friendly"
    return frame


def test_outcome_and_goals():
    clean = cleaning.clean_results(
        results([("2026-01-01", "A", "B", 2, 1), ("2026-01-02", "A", "B", 1, 1), ("2026-01-03", "A", "B", 0, 3)])
    )

    assert clean["result"].tolist() == ["H", "D", "A"]
    assert clean["total_goals"].tolist() == [3, 2, 3]
    assert clean["goal_diff"].tolist() == [1, 0, -3]
    assert clean["year"].tolist() == [2026, 2026, 2026]


def test_competition_type():
    tournaments = pd.Series(["Friendly", "FIFA World Cup qualification", "FIFA World Cup", "UEFA Nations League"])

    assert cleaning.competition_type(tournaments).tolist() == ["friendly", "qualification", "tournament", "tournament"]


def test_sorted_by_date_keeping_the_file_order_within_a_day():
    clean = cleaning.clean_results(
        results([("2026-01-02", "C", "D", 0, 0), ("2026-01-01", "A", "B", 1, 0), ("2026-01-01", "B", "A", 0, 1)])
    )

    assert clean[["home_team", "away_team"]].to_numpy().tolist() == [["A", "B"], ["B", "A"], ["C", "D"]]
    assert clean.index.tolist() == [0, 1, 2]


def test_no_match_is_removed_and_the_input_is_left_untouched():
    raw = results([("2026-01-02", "C", "D", 0, 0), ("2026-01-01", "A", "B", 31, 0)])
    before = raw.copy()

    clean = cleaning.clean_results(raw)

    assert len(clean) == 2
    pd.testing.assert_frame_equal(raw, before)


def test_iqr_upper_fence():
    # Q1 = 2, Q3 = 4: fence = 4 + 1.5 * 2.
    assert cleaning.iqr_upper_fence(pd.Series([1, 2, 2, 3, 4, 4, 5])) == pytest.approx(7.0)


def test_extreme_scores_are_flagged_not_removed():
    rows = [("2026-01-01", "A", "B", 1, 1)] * 8 + [("2026-01-02", "Australia", "American Samoa", 31, 0)]

    clean = cleaning.clean_results(results(rows))

    assert clean["extreme_score"].tolist() == [False] * 8 + [True]


def test_real_data_keeps_every_match():
    clean = cleaning.load_clean_results()

    assert len(clean) == 50_093
    assert set(clean["result"]) == set(cleaning.RESULTS)
    assert clean["date"].is_monotonic_increasing
    assert clean["competition"].value_counts().to_dict() == {
        "friendly": 18_280,
        "qualification": 16_036,
        "tournament": 15_777,
    }

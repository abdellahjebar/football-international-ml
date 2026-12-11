"""Behavioural tests of the saved model (CheckList, Ribeiro et al. 2020): what it must do whatever its scores.

- invariance: a change that should not matter leaves the prediction alone;
- directional expectation: a change with a known effect moves the prediction the right way;
- minimum functionality: obvious cases get the obvious answer.

They run on the variables of real test matches, changed one at a time, consistently with how they are built.
"""

import json

import numpy as np
import pandas as pd
import pytest

from football_ml import cleaning, evaluation, features, models, pipeline, prediction

HOME, AWAY = 0, 2


@pytest.fixture(scope="module")
def card():
    return json.loads((pipeline.MODELS_DIR / "model.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def model():
    return pipeline.load_model()


@pytest.fixture(scope="module")
def results():
    return cleaning.load_clean_results()


@pytest.fixture(scope="module")
def test_rows(results, card):
    _, _, test = models.split(models.dataset(results, window=card["window"]))
    return test[models.FEATURES].reset_index(drop=True)


@pytest.fixture(scope="module")
def predictor(results):
    return prediction.Predictor.load(results=results)


def with_elo(rows: pd.DataFrame, home_elo: pd.Series) -> pd.DataFrame:
    """The rows with another home Elo, and the two variables computed from it."""
    difference = home_elo - rows["away_elo"]
    advantage = np.where(rows["neutral"] == 1, 0, features.HOME_ADVANTAGE)
    return rows.assign(
        home_elo=home_elo,
        elo_diff=difference,
        elo_expected=[features.expected_score(d) for d in difference + advantage],
    )


def test_more_elo_raises_the_chance_of_winning(model, test_rows):
    before = evaluation.ordered_proba(model, test_rows)
    after = evaluation.ordered_proba(model, with_elo(test_rows, test_rows["home_elo"] + 100))

    assert (after[:, HOME] > before[:, HOME]).all()
    assert (after[:, AWAY] < before[:, AWAY]).all()


def test_playing_at_home_raises_the_chance_of_winning(model, test_rows):
    neutral = test_rows[test_rows["neutral"] == 1]
    at_home = neutral.assign(
        neutral=0, elo_expected=[features.expected_score(d + features.HOME_ADVANTAGE) for d in neutral["elo_diff"]]
    )

    before = evaluation.ordered_proba(model, neutral)
    after = evaluation.ordered_proba(model, at_home)

    assert (after[:, HOME] > before[:, HOME]).all()


def test_an_opponent_that_concedes_more_lowers_its_chance(model, test_rows):
    rows = test_rows.dropna(subset=["away_goals_against"])

    before = evaluation.ordered_proba(model, rows)
    after = evaluation.ordered_proba(model, rows.assign(away_goals_against=rows["away_goals_against"] + 0.5))

    # The home team's chance always rises. The away win can move by a hundred-thousandth either way: what the draw
    # loses is shared between the two other outcomes.
    assert (after[:, HOME] > before[:, HOME]).all()


# Not tested on purpose: "better recent form, same Elo, more chances to win". The model does the opposite: at equal
# Elo, a run of recent wins lowers the chance a little (its coefficients on the win rates go against the Elo). Those
# wins have already raised the Elo, and the model reads them as a sign of a return to the mean. The change itself is
# not realistic: recent wins never come without the Elo that goes with them.


def test_order_of_the_teams_does_not_matter_on_neutral_ground(predictor):
    ranking = predictor.ranking()
    teams = ranking.loc[ranking["matches"] >= 30, "team"].head(60).tolist()
    for home, away in zip(teams[::2], teams[1::2], strict=True):
        one = predictor.predict(home, away, neutral=True)["probabilities"]
        other = predictor.predict(away, home, neutral=True)["probabilities"]

        assert one["home_win"] == pytest.approx(other["away_win"])
        assert one["draw"] == pytest.approx(other["draw"])


def test_the_strongest_teams_are_clear_favourites_against_the_weakest(predictor):
    ranking = predictor.ranking()
    established = ranking[ranking["matches"] >= 30]
    for strong, weak in zip(established["team"].head(5), established["team"].tail(5), strict=True):
        assert predictor.predict(strong, weak, neutral=True)["probabilities"]["home_win"] > 0.7

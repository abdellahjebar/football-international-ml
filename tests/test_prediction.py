import math

import numpy as np
import pandas as pd
import pytest

from football_ml import cleaning, database, prediction


@pytest.fixture(scope="module")
def results():
    return cleaning.load_clean_results()


@pytest.fixture(scope="module")
def predictor(results):
    return prediction.Predictor.load(results=results)


def test_probabilities_sum_to_one(predictor):
    result = predictor.predict("France", "Brazil", neutral=True)

    assert math.isclose(sum(result["probabilities"].values()), 1)
    assert result["most_likely"] == max(result["probabilities"], key=result["probabilities"].get)
    assert result["level"] == "friendly"


def test_home_advantage_and_elo_move_the_prediction(predictor):
    at_home = predictor.predict("France", "Brazil")["probabilities"]["home_win"]
    neutral = predictor.predict("France", "Brazil", neutral=True)["probabilities"]["home_win"]
    weak = predictor.predict("San Marino", "Brazil", neutral=True)["probabilities"]["home_win"]

    assert at_home > neutral > weak


def test_prediction_matches_the_pipeline_on_a_test_match(results):
    # With the data stopped the day before, the predictor must give back what the pipeline saved for that match.
    # A match at home: on neutral ground the predictor averages both orders on purpose (ADR 0007).
    saved = pd.read_csv(database.PREDICTIONS, parse_dates=["date"]).merge(
        results[["date", "home_team", "away_team", "neutral"]], on=["date", "home_team", "away_team"]
    )
    saved = saved[~saved["neutral"]].iloc[0]
    match = results[
        (results["date"] == saved["date"])
        & (results["home_team"] == saved["home_team"])
        & (results["away_team"] == saved["away_team"])
    ].iloc[0]
    before = prediction.Predictor.load(results=results[results["date"] < saved["date"]])

    result = before.predict(match["home_team"], match["away_team"], bool(match["neutral"]), match["tournament"])

    np.testing.assert_allclose(
        list(result["probabilities"].values()), saved[["proba_H", "proba_D", "proba_A"]].astype(float)
    )


def test_unknown_names_are_refused_with_suggestions(predictor):
    with pytest.raises(prediction.UnknownNameError) as error:
        predictor.predict("brasil", "France")
    assert "Brazil" in error.value.suggestions

    with pytest.raises(prediction.UnknownNameError) as error:
        predictor.predict("France", "Brazil", tournament="Frendly")
    assert error.value.suggestions[0] == "Friendly"


def test_an_unknown_team_is_not_added_to_the_state(predictor):
    count = len(predictor.builder.teams)

    with pytest.raises(prediction.UnknownNameError):
        predictor.team_state("Atlantis")

    assert len(predictor.builder.teams) == count


def test_a_team_cannot_play_itself(predictor):
    with pytest.raises(ValueError, match="elle-même"):
        predictor.predict("France", "France")


def test_ranking_is_sorted_by_elo(predictor):
    ranking = predictor.ranking()

    assert ranking["elo"].is_monotonic_decreasing
    assert len(ranking) == len(predictor.teams)

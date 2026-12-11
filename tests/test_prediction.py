import datetime
import math

import numpy as np
import pandas as pd
import pytest

from football_ml import cleaning, database, features, models, prediction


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


def test_explanation_covers_every_group_and_keeps_probabilities_summing_to_one(predictor):
    explanation = predictor.predict("France", "Brazil")["explanation"]

    assert list(explanation) == list(models.FEATURE_GROUPS)
    # Each effect is a difference of two distributions: it moves probability between outcomes and sums to zero.
    assert all(math.isclose(sum(shift.values()), 0, abs_tol=1e-9) for shift in explanation.values())


def test_elo_explains_a_lopsided_match(predictor):
    explanation = predictor.predict("San Marino", "England", tournament="FIFA World Cup qualification")["explanation"]

    largest = max(explanation, key=lambda group: abs(explanation[group]["away_win"]))
    assert largest == "Elo"
    assert explanation["Elo"]["away_win"] > 0.3


def test_explanation_on_neutral_ground_does_not_depend_on_the_order(predictor):
    first = predictor.predict("France", "Brazil", neutral=True)["explanation"]
    second = predictor.predict("Brazil", "France", neutral=True)["explanation"]

    for group in models.FEATURE_GROUPS:
        assert math.isclose(first[group]["home_win"], second[group]["away_win"], abs_tol=1e-12)
        assert math.isclose(first[group]["draw"], second[group]["draw"], abs_tol=1e-12)


def test_the_average_match_is_played_at_home(predictor):
    # Most training matches are not on neutral ground: the ground has no effect for a match at home.
    assert predictor.reference["neutral"] is False
    shift = predictor.predict("France", "Brazil")["explanation"]["Terrain neutre"]
    assert all(value == 0 for value in shift.values())
    assert predictor.predict("France", "Brazil", neutral=True)["explanation"]["Terrain neutre"]["draw"] != 0


def test_a_provisional_rating_gives_a_warning(predictor):
    ranking = predictor.ranking()
    newcomer = ranking.loc[ranking["matches"] < features.PROVISIONAL_MATCHES, "team"].iloc[0]

    assert predictor.predict("France", "Brazil")["warnings"] == []
    warnings = predictor.predict(newcomer, "France")["warnings"]
    assert len(warnings) == 1
    assert newcomer in warnings[0]


def test_each_prediction_names_the_model_file(predictor):
    version = predictor.predict("France", "Brazil")["model_version"]

    assert version == prediction.model_version(prediction.MODELS_DIR / "model.skops")
    assert len(version) == 12
    assert int(version, 16) >= 0


def test_data_becomes_stale_after_a_missed_international_window(predictor):
    last = predictor.data_until.date()
    limit = last + datetime.timedelta(days=prediction.STALE_AFTER_DAYS)

    assert predictor.data_age(last) == 0
    assert not predictor.is_stale(limit)
    assert predictor.is_stale(limit + datetime.timedelta(days=1))

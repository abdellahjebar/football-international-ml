import numpy as np
import pandas as pd
import pytest

from football_ml import cleaning, evaluation, models


@pytest.fixture(scope="module")
def data():
    return models.dataset(cleaning.load_clean_results())


def test_dataset_has_identity_variables_and_outcome(data):
    assert len(data) == 50_093
    assert set(models.FEATURES) <= set(data.columns)
    assert data["neutral"].isin([0, 1]).all()


def test_split_is_chronological_and_never_overlaps(data):
    train, validation, test = models.split(data, train_start=2000)

    assert train["year"].min() == 2000
    assert train["date"].max() <= pd.Timestamp("2022-12-31") < validation["date"].min()
    assert validation["date"].max() <= pd.Timestamp("2024-12-31") < test["date"].min()
    assert test["date"].min().year == 2025
    assert not set(train.index) & set(validation.index)
    assert not set(validation.index) & set(test.index)


def test_every_model_gives_probabilities_on_new_matches(data):
    train, validation, _ = models.split(data, train_start=2015)
    for name, model in {**models.baselines(), **models.candidates()}.items():
        model.fit(train[models.FEATURES], train[models.TARGET])

        proba = evaluation.ordered_proba(model, validation[models.FEATURES])

        assert proba.shape == (len(validation), 3), name
        np.testing.assert_allclose(proba.sum(axis=1), 1, err_msg=name)


def test_the_linear_model_handles_a_team_without_history(data):
    train, validation, _ = models.split(data, train_start=2015)
    model = models.candidates()["Régression logistique"].fit(train[models.FEATURES], train[models.TARGET])
    newcomer = validation[models.FEATURES].head(1).copy()
    newcomer[[column for column in models.TEAM_COLUMNS if column.startswith("home_") and "rate" in column]] = np.nan

    assert np.isfinite(model.predict_proba(newcomer)).all()


def test_elo_beats_historical_frequencies(data):
    train, validation, _ = models.split(data)
    references = models.baselines()
    scores = {}
    for name in ("Fréquences", "Elo seul"):
        model = references[name].fit(train[models.FEATURES], train[models.TARGET])
        scores[name] = evaluation.scores(validation[models.TARGET], evaluation.ordered_proba(model, validation))

    assert scores["Elo seul"]["log_loss"] < scores["Fréquences"]["log_loss"]

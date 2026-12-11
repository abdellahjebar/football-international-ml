import dataclasses
import json

import numpy as np
import pandas as pd
import pytest
import skops.io
from scipy.stats import loguniform

from football_ml import cleaning, models, pipeline, report


def test_time_weights_halve_every_half_life():
    weights = pipeline.time_weights(pd.Series([2022, 2012, 2002]), end_year=2022, half_life=10)

    np.testing.assert_allclose(weights, [1, 0.5, 0.25])


@pytest.fixture(scope="module")
def dataset():
    return models.dataset(cleaning.load_clean_results())


def test_training_rows_follow_the_start_setting(dataset):
    train, weights = pipeline.training_rows(dataset, "2010")
    weighted, decay = pipeline.training_rows(dataset, "1990 pondéré")

    assert train["year"].min() == 2010
    assert weights is None
    assert weighted["year"].min() == 1990
    assert len(decay) == len(weighted)
    assert decay.max() == 1


@pytest.mark.parametrize("name", list(pipeline.SEARCH_SPACES))
def test_search_spaces_match_the_pipelines(name):
    model = models.candidates()[name]
    sample = {
        key: (space.rvs(random_state=0) if hasattr(space, "rvs") else space[0])
        for key, space in pipeline.SEARCH_SPACES[name].items()
    }

    model.set_params(**sample)

    assert isinstance(pipeline.SEARCH_SPACES["Régression logistique"]["model__alpha"], type(loguniform(1, 2)))


@dataclasses.dataclass
class Unexpected:
    value: int = 1


def test_load_model_refuses_unexpected_types(tmp_path):
    path = tmp_path / "model.skops"
    skops.io.dump({"payload": Unexpected()}, path)

    with pytest.raises(ValueError, match="Types inattendus"):
        pipeline.load_model(path)


def test_run_writes_a_loadable_model_and_its_card(tmp_path):
    config = pipeline.Config(windows=(10,), starts=("1990", "2015 pondéré"), n_iter=1, n_splits=2)

    card = pipeline.run(config, tmp_path / "models", tmp_path / "reports")

    saved = json.loads((tmp_path / "models" / "model.json").read_text())
    assert saved["model"] == card["model"] in pipeline.SEARCH_SPACES
    assert saved["trained_until"] == ("2022-12-31" if saved["calibrated"] else "2024-12-31")
    assert saved["test_period"][0].startswith("2025-01")
    assert {"Elo seul", "Fréquences", card["model"]} == set(saved["test"])
    for name in ("reglages.csv", "optimisation.csv", "predictions_test.csv", "sous_groupes.csv"):
        assert (tmp_path / "reports" / name).is_file()
    for name in report.FIGURES.values():
        assert (tmp_path / "reports" / "figures" / name).is_file()
    assert "## Limites et recommandations" in (tmp_path / "models" / "MODEL_CARD.md").read_text(encoding="utf-8")

    model = pipeline.load_model(tmp_path / "models" / "model.skops")
    predictions = pd.read_csv(tmp_path / "reports" / "predictions_test.csv")
    np.testing.assert_allclose(predictions[["proba_H", "proba_D", "proba_A"]].sum(axis=1), 1)
    _, _, test = models.split(models.dataset(cleaning.load_clean_results()))
    assert model.predict_proba(test[models.FEATURES].head(3)).shape == (3, 3)
    assert saved["quality_gate"]["passed"]

    # Training is reproducible (ML Test Score, test Infra 1): a second run gives the same model and predictions.
    again = pipeline.run(config, tmp_path / "models_again", tmp_path / "reports_again")
    assert again["params"] == card["params"]
    pd.testing.assert_frame_equal(predictions, pd.read_csv(tmp_path / "reports_again" / "predictions_test.csv"))


def test_main_prints_the_chosen_model(monkeypatch, capsys):
    monkeypatch.setattr(
        pipeline, "run", lambda config: {"model": "M", "test": {"M": {"log_loss": 0.9}}, "n": config.n_iter}
    )

    assert pipeline.main(["--n-iter", "3"]) == 0
    assert "Modèle retenu : M" in capsys.readouterr().out


@pytest.mark.parametrize(
    "proba",
    [
        np.array([[0.5, 0.3, np.nan]]),
        np.array([[1.2, -0.1, -0.1]]),
        np.array([[0.5, 0.3, 0.3]]),
        np.array([[0.5, 0.5]]),
    ],
)
def test_invalid_probabilities_are_refused(proba):
    with pytest.raises(pipeline.QualityGateError):
        pipeline.check_probabilities(proba)


def test_quality_gate_refuses_a_model_no_better_than_the_elo_alone(dataset):
    train, _ = pipeline.training_rows(dataset, "2010")
    _, validation, _ = models.split(dataset)
    elo_alone = pipeline._fit(models.baselines()["Elo seul"], train, None)

    with pytest.raises(pipeline.QualityGateError, match="ne bat pas"):
        pipeline.quality_gate(elo_alone, dataset, "2010", validation)


def test_quality_gate_lets_a_better_model_through(dataset):
    train, _ = pipeline.training_rows(dataset, "2010")
    _, validation, _ = models.split(dataset)
    model = pipeline._fit(models.candidates()["Régression logistique"], train, None)

    gate = pipeline.quality_gate(model, dataset, "2010", validation)

    assert gate["passed"]
    assert gate["high"] < 0

"""Reproduces the whole modelling from the raw data: `python -m football_ml.pipeline`.

1. Settings: training start and form window, chosen per model on the 2023-2024 validation (ADR 0003).
2. Hyperparameters: randomised search with time-ordered cross-validation on the training set, scored by log loss.
3. Model choice on the validation set and quality gate: the model must beat the Elo alone there, with confidence,
   or nothing is saved. Then calibration by a rule set in advance:
   temperature scaling is fitted on one validation year and measured on the other, both ways. It is kept only if
   the paired bootstrap interval of the log loss difference stays below zero.
   - kept: the final model is trained up to 2022 and calibrated on 2023-2024;
   - not kept: the final model is retrained up to 2024, with the same settings.
4. One measurement on the test set (from 2025), saved model (skops) and model card (ADR 0006).
5. Report on the test set by slice, and figures of the model (`football_ml.report`).

The notebook 04 reads what this script writes in `models/` and `reports/`.
"""

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
import skops.io
from scipy.stats import loguniform, randint
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from sklearn.model_selection import RandomizedSearchCV, TimeSeriesSplit

from football_ml import cleaning, data, evaluation, features, models

ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = ROOT / "models"
REPORTS_DIR = ROOT / "reports"

WINDOWS = (5, 10, 20)
# A start year, or "1990 pondéré": every match since 1990, older ones weighted down (half-life of 10 years).
STARTS = ("1990", "2000", "2010", "1990 pondéré")
HALF_LIFE = 10

SEARCH_SPACES = {
    "Régression logistique": {"model__alpha": loguniform(1e-3, 1e3)},
    "Forêt aléatoire": {
        "model__max_depth": [4, 6, 8, 10, 12, 16, None],
        "model__min_samples_leaf": randint(5, 300),
        "model__max_features": ["sqrt", 0.3, 0.5, 0.8],
    },
    "Gradient boosting": {
        "model__learning_rate": loguniform(0.01, 0.3),
        "model__max_iter": randint(50, 600),
        "model__max_leaf_nodes": randint(4, 64),
        "model__min_samples_leaf": randint(20, 400),
        "model__l2_regularization": loguniform(1e-3, 10),
    },
}


@dataclass
class Config:
    windows: tuple = WINDOWS
    starts: tuple = STARTS
    n_iter: int = 25
    n_splits: int = 5
    seed: int = models.RANDOM_STATE
    model_names: tuple = tuple(SEARCH_SPACES)


def training_rows(dataset: pd.DataFrame, start: str) -> tuple[pd.DataFrame, np.ndarray | None]:
    """Training rows for a start setting, and their weights (None when every match counts the same)."""
    weighted = start.endswith("pondéré")
    train, _, _ = models.split(dataset, train_start=int(start.split()[0]))
    if not weighted:
        return train, None
    return train, time_weights(train["year"], end_year=models.TRAIN_END.year)


def time_weights(years: pd.Series, end_year: int, half_life: float = HALF_LIFE) -> np.ndarray:
    """Weight halved every `half_life` years before `end_year`."""
    return 0.5 ** ((end_year - years.to_numpy()) / half_life)


def _fit(model, train: pd.DataFrame, weights):
    extra = {} if weights is None else {"model__sample_weight": weights}
    return model.fit(train[models.FEATURES], train[models.TARGET], **extra)


def rows_until(dataset: pd.DataFrame, start: str, until: pd.Timestamp) -> pd.DataFrame:
    """Matches from the start year of a setting up to `until`: the training rows of the final model and references."""
    return dataset[(dataset["year"] >= int(start.split()[0])) & (dataset["date"] <= until)]


def validation_log_loss(model, validation: pd.DataFrame) -> float:
    return float(
        evaluation.match_log_loss(validation[models.TARGET], evaluation.ordered_proba(model, validation)).mean()
    )


def compare_settings(results: pd.DataFrame, config: Config) -> pd.DataFrame:
    """Validation log loss of each model with its default settings, for every window and training start."""
    rows = []
    for window in config.windows:
        dataset = models.dataset(results, window=window)
        _, validation, _ = models.split(dataset)
        for start in config.starts:
            train, weights = training_rows(dataset, start)
            for name in config.model_names:
                model = _fit(models.candidates()[name], train, weights)
                rows.append(
                    {
                        "model": name,
                        "window": window,
                        "start": start,
                        "log_loss": validation_log_loss(model, validation),
                    }
                )
    return pd.DataFrame(rows)


def tune(name: str, train: pd.DataFrame, weights, config: Config) -> RandomizedSearchCV:
    """Randomised search of the hyperparameters, with time-ordered folds of the training set."""
    model = models.candidates()[name]
    if "n_jobs" in model.named_steps["model"].get_params():
        # The search runs the folds in parallel: the forest itself uses one core, to avoid nested parallelism.
        model.set_params(model__n_jobs=1)
    search = RandomizedSearchCV(
        model,
        SEARCH_SPACES[name],
        n_iter=config.n_iter,
        scoring="neg_log_loss",
        cv=TimeSeriesSplit(n_splits=config.n_splits),
        random_state=config.seed,
        n_jobs=-1,
    )
    extra = {} if weights is None else {"model__sample_weight": weights}
    return search.fit(train[models.FEATURES], train[models.TARGET], **extra)


def calibration_check(model, validation: pd.DataFrame) -> dict:
    """Temperature scaling fitted on one validation year and measured on the other, both ways."""
    years = validation["year"]
    raw, calibrated, outcomes = [], [], []
    for fit_year, eval_year in ((years.min(), years.max()), (years.max(), years.min())):
        fit_part, eval_part = validation[years == fit_year], validation[years == eval_year]
        calibrator = CalibratedClassifierCV(FrozenEstimator(model), method="temperature")
        calibrator.fit(fit_part[models.FEATURES], fit_part[models.TARGET])
        raw.append(evaluation.ordered_proba(model, eval_part))
        calibrated.append(evaluation.ordered_proba(calibrator, eval_part))
        outcomes.append(eval_part[models.TARGET].to_numpy())
    y = np.concatenate(outcomes)
    difference = evaluation.bootstrap_difference(y, np.vstack(calibrated), np.vstack(raw))
    return {**difference, "kept": difference["high"] < 0}


class QualityGateError(Exception):
    """The chosen model is not good enough to be saved."""


def check_probabilities(proba: np.ndarray) -> None:
    """Raises QualityGateError unless every row is a probability distribution over the three outcomes."""
    valid = (
        proba.ndim == 2
        and proba.shape[1] == len(cleaning.RESULTS)
        and np.isfinite(proba).all()
        and ((proba >= 0) & (proba <= 1)).all()
        and np.allclose(proba.sum(axis=1), 1)
    )
    if not valid:
        raise QualityGateError("Probabilités invalides : manquantes, hors de [0, 1] ou de somme différente de 1.")


def quality_gate(estimator, dataset: pd.DataFrame, start: str, validation: pd.DataFrame) -> dict:
    """The chosen model must beat the Elo alone on the validation set, with confidence, before it is saved
    (ML Test Score, test Infra 4). Both are trained on the same rows; raises QualityGateError otherwise."""
    train, weights = training_rows(dataset, start)
    reference = _fit(models.baselines()["Elo seul"], train, weights)
    proba = evaluation.ordered_proba(estimator, validation)
    check_probabilities(proba)
    versus = evaluation.bootstrap_difference(
        validation[models.TARGET], proba, evaluation.ordered_proba(reference, validation)
    )
    if versus["high"] >= 0:
        raise QualityGateError(
            f"Le modèle ne bat pas l'Elo seul de façon sûre sur la validation : écart {versus['difference']:+.4f}, "
            f"intervalle [{versus['low']:+.4f} ; {versus['high']:+.4f}]."
        )
    return {**versus, "passed": True}


def run(config: Config | None = None, models_dir: Path = MODELS_DIR, reports_dir: Path = REPORTS_DIR) -> dict:
    """Runs every step and writes the model, its card, the reports and the figures of the model. Returns the card."""
    config = config or Config()
    models_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)
    results = cleaning.load_clean_results()

    # 1. Settings, model by model.
    settings = compare_settings(results, config)
    settings.to_csv(reports_dir / "reglages.csv", index=False)
    best_settings = settings.loc[settings.groupby("model")["log_loss"].idxmin()].set_index("model")
    # Before optimisation: default hyperparameters, window of 10 matches, training from 1990.
    default = (settings["window"] == features.DEFAULT_WINDOW) & (settings["start"] == str(models.DEFAULT_TRAIN_START))
    before = settings[default].set_index("model")["log_loss"]

    # 2. Hyperparameters, with the settings of each model.
    rows, tuned, datasets = [], {}, {}
    for name in config.model_names:
        window, start = int(best_settings.loc[name, "window"]), best_settings.loc[name, "start"]
        if window not in datasets:
            datasets[window] = models.dataset(results, window=window)
        dataset = datasets[window]
        train, weights = training_rows(dataset, start)
        _, validation, _ = models.split(dataset)
        search = tune(name, train, weights, config)
        tuned[name] = (search.best_estimator_, window, start)
        proba = evaluation.ordered_proba(search.best_estimator_, validation)
        rows.append(
            {
                "model": name,
                "window": window,
                "start": start,
                "params": json.dumps(
                    {k.removeprefix("model__"): v for k, v in search.best_params_.items()}, default=str
                ),
                "cv_log_loss": -search.best_score_,
                "log_loss_before": before.loc[name],
                **{
                    f"{metric}_after": value
                    for metric, value in evaluation.scores(validation[models.TARGET], proba).items()
                },
            }
        )
    search_table = pd.DataFrame(rows)
    search_table.to_csv(reports_dir / "optimisation.csv", index=False)

    # 3. Model choice and calibration rule.
    chosen = search_table.loc[search_table["log_loss_after"].idxmin(), "model"]
    estimator, window, start = tuned[chosen]
    dataset = datasets[window]
    _, validation, test = models.split(dataset)
    gate = quality_gate(estimator, dataset, start, validation)
    calibration = calibration_check(estimator, validation)
    if calibration["kept"]:
        final = CalibratedClassifierCV(FrozenEstimator(estimator), method="temperature")
        final.fit(validation[models.FEATURES], validation[models.TARGET])
        trained_until = models.TRAIN_END
    else:
        final_train = rows_until(dataset, start, models.VALIDATION_END)
        weights = (
            time_weights(final_train["year"], end_year=models.VALIDATION_END.year)
            if start.endswith("pondéré")
            else None
        )
        final = _fit(clone(estimator), final_train, weights)
        trained_until = models.VALIDATION_END

    # 4. One measurement on the test set, with the references trained on the same period.
    references = {}
    reference_train = rows_until(dataset, start, trained_until)
    for name in ("Fréquences", "Elo seul"):
        references[name] = _fit(models.baselines()[name], reference_train, None)
    test_proba = {chosen: evaluation.ordered_proba(final, test)}
    check_probabilities(test_proba[chosen])
    test_proba |= {name: evaluation.ordered_proba(model, test) for name, model in references.items()}
    test_scores = {name: evaluation.scores(test[models.TARGET], proba) for name, proba in test_proba.items()}
    test_versus_elo = evaluation.bootstrap_difference(test[models.TARGET], test_proba[chosen], test_proba["Elo seul"])

    predictions = test[
        ["date", "home_team", "away_team", "tournament", "home_score", "away_score", models.TARGET]
    ].copy()
    predictions[["proba_H", "proba_D", "proba_A"]] = test_proba[chosen]
    predictions.to_csv(reports_dir / "predictions_test.csv", index=False)

    skops.io.dump(final, models_dir / "model.skops")
    card = {
        "model": chosen,
        "window": window,
        "training_start": start,
        "trained_until": str(trained_until.date()),
        "params": json.loads(search_table.set_index("model").loc[chosen, "params"]),
        "quality_gate": gate,
        "calibrated": bool(calibration["kept"]),
        "calibration_check": calibration,
        "features": models.FEATURES,
        "classes": list(cleaning.RESULTS),
        "validation": search_table.set_index("model").loc[chosen].filter(like="_after").to_dict(),
        "test": test_scores,
        "test_versus_elo": test_versus_elo,
        "test_period": [str(test["date"].min().date()), str(test["date"].max().date())],
        "data": {"source": data.SOURCE_URL, "commit": data.SOURCE_COMMIT},
        "versions": {"scikit-learn": sklearn.__version__, "pandas": pd.__version__, "numpy": np.__version__},
    }
    (models_dir / "model.json").write_text(json.dumps(card, indent=2, ensure_ascii=False, default=float) + "\n")

    # 5. Report: quality by slice of the test set and figures of the model (imported here: report uses this module).
    from football_ml import report

    report.run(models_dir, reports_dir, reports_dir / "figures", results)
    return card


def load_model(path: Path = MODELS_DIR / "model.skops"):
    """Loads the saved model, after checking that it only contains expected scikit-learn and numpy types."""
    untrusted = skops.io.get_untrusted_types(file=path)
    unexpected = [name for name in untrusted if not name.startswith(("sklearn.", "numpy.", "scipy."))]
    if unexpected:
        raise ValueError(f"Types inattendus dans le modèle : {unexpected}")
    return skops.io.load(path, trusted=untrusted)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--n-iter", type=int, default=Config.n_iter, help="combinaisons testées par modèle")
    arguments = parser.parse_args(argv)
    card = run(Config(n_iter=arguments.n_iter))
    print(f"Modèle retenu : {card['model']} (log loss de test {card['test'][card['model']]['log_loss']:.4f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss

from football_ml import evaluation

Y = np.array(["H", "D", "A", "H"])
PROBA = np.array([[0.6, 0.3, 0.1], [0.3, 0.4, 0.3], [0.2, 0.3, 0.5], [0.5, 0.25, 0.25]])


def test_log_loss_matches_scikit_learn():
    expected = log_loss(Y, PROBA[:, [2, 1, 0]], labels=["A", "D", "H"])

    assert evaluation.scores(Y, PROBA)["log_loss"] == pytest.approx(expected)


def test_rps_by_hand():
    # Home win predicted at 60/30/10: cumulative gaps (0.6 - 1, 0.9 - 1) -> (0.16 + 0.01) / 2.
    assert evaluation.rps(np.array(["H"]), np.array([[0.6, 0.3, 0.1]])) == pytest.approx(0.085)
    # The RPS rewards being close: for an away win, 0/100/0 is better than 100/0/0.
    draw_guess = evaluation.rps(np.array(["A"]), np.array([[0.0, 1.0, 0.0]]))
    home_guess = evaluation.rps(np.array(["A"]), np.array([[1.0, 0.0, 0.0]]))
    assert draw_guess < home_guess == pytest.approx(1.0)


def test_brier_by_hand():
    # (0.6 - 1)² + 0.3² + 0.1² = 0.26.
    assert evaluation.brier(np.array(["H"]), np.array([[0.6, 0.3, 0.1]])) == pytest.approx(0.26)


def test_perfect_predictions():
    perfect = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0]])

    result = evaluation.scores(Y, perfect)

    assert result["log_loss"] == pytest.approx(0)
    assert result["rps"] == result["brier"] == 0
    assert result["accuracy"] == result["f1_macro"] == 1


def test_classification_metrics_use_the_most_likely_outcome():
    assert evaluation.predicted_outcome(PROBA).tolist() == ["H", "D", "A", "H"]
    assert evaluation.confusion(Y, PROBA).to_numpy().trace() == 4
    report = evaluation.per_class(Y, PROBA)
    assert report.index.tolist() == ["H", "D", "A"]
    assert report.loc["H", "support"] == 2


def test_ordered_proba_puts_columns_in_h_d_a_order():
    X = np.array([[0.0], [1.0], [2.0]] * 10)
    y = np.array(["A", "D", "H"] * 10)
    model = LogisticRegression().fit(X, y)

    proba = evaluation.ordered_proba(model, X)

    assert list(model.classes_) == ["A", "D", "H"]
    np.testing.assert_allclose(proba, model.predict_proba(X)[:, [2, 1, 0]])


def test_bootstrap_difference_detects_a_better_model():
    rng = np.random.default_rng(1)
    y = rng.choice(["H", "D", "A"], size=500, p=[0.5, 0.25, 0.25])
    good = np.where((y[:, None] == np.array(["H", "D", "A"])), 0.6, 0.2)
    flat = np.full((500, 3), 1 / 3)

    result = evaluation.bootstrap_difference(y, good, flat)

    assert result["low"] <= result["difference"] <= result["high"] < 0


def test_grouped_permutation_importance_finds_the_informative_group():
    import pandas as pd

    rng = np.random.default_rng(0)
    signal = rng.normal(size=600)
    y = np.where(signal > 0.4, "H", np.where(signal < -0.4, "A", "D"))
    features = pd.DataFrame(
        {"signal": signal, "copy": signal + rng.normal(scale=0.1, size=600), "noise": rng.normal(size=600)}
    )
    model = LogisticRegression().fit(features, y)

    importance = evaluation.grouped_permutation_importance(
        model, features, y, {"Signal": ["signal", "copy"], "Bruit": ["noise"]}, repeats=3
    )

    assert importance.index.tolist() == ["Signal", "Bruit"]
    assert importance.loc["Signal", "importance"] > 0.3
    assert abs(importance.loc["Bruit", "importance"]) < 0.02

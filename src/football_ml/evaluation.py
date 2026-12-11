"""Evaluation of probabilistic predictions of H, D and A (step 5 of the brief, ADR 0004).

Probabilities are always in the order H, D, A: the ranked probability score needs that order, since a draw is
closer to a home win than an away win is.
"""

import numpy as np
import pandas as pd
from sklearn import metrics

from football_ml.cleaning import RESULTS


def ordered_proba(model, features: pd.DataFrame) -> np.ndarray:
    """Probabilities of a fitted classifier, with columns reordered to H, D, A (scikit-learn sorts them A, D, H)."""
    proba = model.predict_proba(features)
    order = [list(model.classes_).index(outcome) for outcome in RESULTS]
    return proba[:, order]


def _one_hot(y_true) -> np.ndarray:
    return (np.asarray(y_true)[:, None] == np.array(RESULTS)).astype(float)


def match_log_loss(y_true, proba: np.ndarray) -> np.ndarray:
    """Log loss of each match: minus the log of the probability given to what happened."""
    eps = np.finfo(float).eps
    return -np.log(np.clip((_one_hot(y_true) * proba).sum(axis=1), eps, 1))


def rps(y_true, proba: np.ndarray) -> float:
    """Ranked probability score (Constantinou and Fenton, 2012): 0 is perfect, lower is better."""
    gaps = np.cumsum(proba, axis=1) - np.cumsum(_one_hot(y_true), axis=1)
    return float(np.mean(np.sum(gaps[:, :-1] ** 2, axis=1) / (len(RESULTS) - 1)))


def brier(y_true, proba: np.ndarray) -> float:
    """Multi-class Brier score: mean squared gap between the probabilities and what happened (0 to 2)."""
    return float(np.mean(np.sum((proba - _one_hot(y_true)) ** 2, axis=1)))


def predicted_outcome(proba: np.ndarray) -> np.ndarray:
    """The most likely outcome of each match."""
    return np.array(RESULTS)[np.argmax(proba, axis=1)]


def scores(y_true, proba: np.ndarray) -> dict[str, float]:
    """Every metric of the brief, plus the probabilistic ones. Log loss is the selection criterion."""
    y_pred = predicted_outcome(proba)
    precision, recall, f1, _ = metrics.precision_recall_fscore_support(
        y_true, y_pred, labels=list(RESULTS), average="macro", zero_division=0
    )
    return {
        "log_loss": float(match_log_loss(y_true, proba).mean()),
        "rps": rps(y_true, proba),
        "brier": brier(y_true, proba),
        "accuracy": metrics.accuracy_score(y_true, y_pred),
        "precision_macro": float(precision),
        "recall_macro": float(recall),
        "f1_macro": float(f1),
    }


def per_class(y_true, proba: np.ndarray) -> pd.DataFrame:
    """Precision, recall, F1 and support of each outcome."""
    precision, recall, f1, support = metrics.precision_recall_fscore_support(
        y_true, predicted_outcome(proba), labels=list(RESULTS), average=None, zero_division=0
    )
    return pd.DataFrame(
        {"precision": precision, "recall": recall, "f1": f1, "support": support}, index=pd.Index(RESULTS, name="result")
    )


def confusion(y_true, proba: np.ndarray) -> pd.DataFrame:
    """Confusion matrix: real outcomes in rows, predicted outcomes in columns."""
    matrix = metrics.confusion_matrix(y_true, predicted_outcome(proba), labels=list(RESULTS))
    return pd.DataFrame(matrix, index=pd.Index(RESULTS, name="réel"), columns=pd.Index(RESULTS, name="prédit"))


def bootstrap_difference(
    y_true, proba_a: np.ndarray, proba_b: np.ndarray, samples: int = 2000, confidence: float = 0.95, seed: int = 0
) -> dict[str, float]:
    """Paired bootstrap of the log loss difference A - B on the same matches.

    A negative difference whose interval stays below zero means A is better than B with confidence.
    """
    differences = match_log_loss(y_true, proba_a) - match_log_loss(y_true, proba_b)
    mean, low, high = bootstrap_mean(differences, samples, confidence, seed)
    return {"difference": mean, "low": low, "high": high}


def bootstrap_mean(values, samples: int = 2000, confidence: float = 0.95, seed: int = 0) -> tuple[float, float, float]:
    """Mean of `values` and its percentile bootstrap interval."""
    values = np.asarray(values, dtype=float)
    rng = np.random.default_rng(seed)
    means = values[rng.integers(0, len(values), size=(samples, len(values)))].mean(axis=1)
    tail = (1 - confidence) / 2
    low, high = np.quantile(means, [tail, 1 - tail])
    return float(values.mean()), float(low), float(high)


def grouped_permutation_importance(
    model, features: pd.DataFrame, y_true, groups: dict[str, list[str]], repeats: int = 10, seed: int = 0
) -> pd.DataFrame:
    """Increase of the log loss when the columns of a group are shuffled together, breaking their link with y.

    Correlated variables are shuffled as one group: shuffled one by one, each would look unimportant because the
    others still carry the same information.
    """
    rng = np.random.default_rng(seed)
    reference = match_log_loss(y_true, ordered_proba(model, features)).mean()
    rows = {}
    for name, columns in groups.items():
        increases = []
        for _ in range(repeats):
            shuffled = features.copy()
            order = rng.permutation(len(features))
            shuffled[columns] = features[columns].to_numpy()[order]
            increases.append(match_log_loss(y_true, ordered_proba(model, shuffled)).mean() - reference)
        rows[name] = {"importance": float(np.mean(increases)), "std": float(np.std(increases))}
    return pd.DataFrame(rows).T.sort_values("importance", ascending=False)

"""Data set, chronological split and scikit-learn pipelines of the models (ADR 0003).

Every model is a scikit-learn pipeline: the preprocessing learnt on the training set (imputation, scaling,
encoding) is applied unchanged to the validation and test sets, which avoids another kind of leakage.
"""

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from football_ml import features
from football_ml.cleaning import HOME_WIN

TRAIN_END = pd.Timestamp("2022-12-31")
VALIDATION_END = pd.Timestamp("2024-12-31")
DEFAULT_TRAIN_START = 1990
RANDOM_STATE = 42

TEAM_COLUMNS = [f"{side}_{name}" for side in ("home", "away") for name in features.TEAM_VARIABLES]
NUMERIC = [*TEAM_COLUMNS, "elo_diff", "elo_expected", "neutral"]
CATEGORICAL = ["level"]
FEATURES = NUMERIC + CATEGORICAL
ELO_ONLY = ["elo_diff", "neutral"]
# Groups of related variables, shuffled together to measure their importance.
FEATURE_GROUPS = {
    "Elo": ["home_elo", "away_elo", "elo_diff", "elo_expected"],
    "Forme récente": [f"{side}_{rate}_rate" for side in ("home", "away") for rate in ("win", "draw", "loss")],
    "Buts récents": [f"{side}_goals_{kind}" for side in ("home", "away") for kind in ("for", "against")],
    "Expérience": ["home_matches", "away_matches"],
    "Terrain neutre": ["neutral"],
    "Niveau de la compétition": ["level"],
}
TARGET = "result"


def dataset(results: pd.DataFrame, window: int = features.DEFAULT_WINDOW) -> pd.DataFrame:
    """One row per match: identity, pre-match variables and outcome. Variables use the whole history since 1872."""
    built, _ = features.build_features(results, window=window)
    identity = results[["date", "year", "home_team", "away_team", "tournament", "home_score", "away_score", TARGET]]
    data = pd.concat([identity, built], axis=1)
    data["neutral"] = data["neutral"].astype(int)
    return data


def split(
    data: pd.DataFrame, train_start: int = DEFAULT_TRAIN_START
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Training (from `train_start` to 2022), validation (2023-2024) and test (from 2025) sets."""
    train = data[(data["year"] >= train_start) & (data["date"] <= TRAIN_END)]
    validation = data[(data["date"] > TRAIN_END) & (data["date"] <= VALIDATION_END)]
    test = data[data["date"] > VALIDATION_END]
    return train, validation, test


def _preprocessing(scale: bool) -> ColumnTransformer:
    """Numbers (imputed and scaled for the linear model) and the one-hot encoded competition level.

    Form variables are missing before a team's first match: the linear model imputes them and keeps an indicator,
    the tree models handle missing values natively.
    """
    numeric = (
        make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler())
        if scale
        else "passthrough"
    )
    return ColumnTransformer(
        [
            ("numeric", numeric, NUMERIC),
            ("level", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL),
        ],
        verbose_feature_names_out=False,
    )


def baselines() -> dict[str, object]:
    """The three references to beat (ADR 0003)."""
    return {
        "Toujours domicile": DummyClassifier(strategy="constant", constant=HOME_WIN),
        "Fréquences": DummyClassifier(strategy="prior"),
        "Elo seul": Pipeline(
            [
                ("select", ColumnTransformer([("elo", StandardScaler(), ELO_ONLY)])),
                ("model", LogisticRegression(max_iter=1000)),
            ]
        ),
    }


def candidates() -> dict[str, Pipeline]:
    """The three models of the brief, with default settings (before optimisation)."""
    return {
        "Régression logistique": Pipeline(
            [("prepare", _preprocessing(scale=True)), ("model", LogisticRegression(max_iter=1000))]
        ),
        "Forêt aléatoire": Pipeline(
            [
                ("prepare", _preprocessing(scale=False)),
                ("model", RandomForestClassifier(n_estimators=300, n_jobs=-1, random_state=RANDOM_STATE)),
            ]
        ),
        "Gradient boosting": Pipeline(
            [
                ("prepare", _preprocessing(scale=False)),
                ("model", HistGradientBoostingClassifier(random_state=RANDOM_STATE)),
            ]
        ),
    }

import numpy as np
import pandas as pd
import pytest

from football_ml import model_card, models, pipeline, prediction


def test_numbers_are_written_the_french_way():
    assert model_card.number(-0.00943, 4, sign=True) == chr(0x2212) + "0,0094"
    assert model_card.number(0.0005, 4, sign=True) == "+0,0005"
    assert model_card.percent(0.2181) == "21,8 %"
    assert model_card.thousands(14531) == "14" + chr(0x202F) + "531"


def test_neutral_ground_is_seen_from_the_team_named_first():
    rows = pd.DataFrame(
        {
            "neutral": [1, 1, 1, 1, 0],
            "result": ["H", "H", "D", "A", "A"],
            "elo_diff": [10.0, 30.0, 0.0, -20.0, 500.0],
            "elo_expected": [0.5, 0.6, 0.5, 0.4, 0.9],
        }
    )

    neutral = model_card.Neutral.of(rows)

    assert neutral.matches == 4
    assert (neutral.first_wins, neutral.second_wins) == (0.5, 0.25)
    assert neutral.elo_gap == pytest.approx(5.0)
    assert neutral.points == pytest.approx(0.625)
    assert neutral.expected == pytest.approx(0.5)


def test_a_model_without_coefficients_has_none():
    forest = models.candidates()["Forêt aléatoire"]
    data = pd.DataFrame(np.zeros((3, len(models.FEATURES))), columns=models.FEATURES)
    data["level"] = "friendly"
    forest.fit(data, ["H", "D", "A"])

    assert model_card.coefficients(forest) is None


def test_the_card_names_the_served_model():
    text = (pipeline.MODELS_DIR / model_card.FILE_NAME).read_text(encoding="utf-8")
    version = prediction.model_version(pipeline.MODELS_DIR / "model.skops")

    assert f"`{version}`" in text
    for section in (
        "Détails du modèle",
        "Usage prévu",
        "Facteurs",
        "Mesures",
        "Données d'évaluation",
        "Données d'entraînement",
        "Analyses quantitatives",
        "Considérations éthiques",
        "Limites et recommandations",
    ):
        assert f"## {section}" in text

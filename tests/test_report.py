import shutil

import numpy as np
import pandas as pd
import pytest

from football_ml import cleaning, evaluation, model_card, pipeline, report


@pytest.fixture(scope="module")
def results():
    return cleaning.load_clean_results()


@pytest.fixture(scope="module")
def by_team(results):
    return report.confederations(results)


@pytest.mark.parametrize(
    ("team", "confederation"),
    [
        ("France", "UEFA"),
        ("Brazil", "CONMEBOL"),
        ("Nigeria", "CAF"),
        ("Japan", "AFC"),
        ("Australia", "AFC"),  # left the OFC for the AFC in 2006, before the period looked at
        ("United States", "CONCACAF"),
        ("New Zealand", "OFC"),
    ],
)
def test_confederation_of_a_team(by_team, team, confederation):
    assert by_team[team] == confederation


def test_teams_outside_confederations_have_none(by_team):
    assert "Tibet" not in by_team.index


def test_confederations_ignore_the_test_period(results):
    # A team whose only continental matches are in the test period gets no confederation.
    late = pd.DataFrame(
        {
            "date": pd.to_datetime(["2025-06-01"]),
            "year": [2025],
            "home_team": ["Atlantis"],
            "away_team": ["France"],
            "tournament": ["UEFA Nations League"],
        }
    )
    assert "Atlantis" not in report.confederations(pd.concat([results, late])).index


def test_match_confederation():
    by_team = pd.Series({"France": "UEFA", "Spain": "UEFA", "Brazil": "CONMEBOL"})
    home = pd.Series(["France", "France", "France"])
    away = pd.Series(["Spain", "Brazil", "Tibet"])

    kinds = report.match_confederation(home, away, by_team)

    assert kinds.tolist() == ["UEFA", report.INTERCONTINENTAL, report.OTHER]


def test_provisional_teams_have_fewer_than_30_matches():
    test = pd.DataFrame(
        {
            "home_team": ["France", "France"],
            "away_team": ["Spain", "Spain"],
            "home_matches": [30, 29],
            "away_matches": [500, 500],
            "tournament": ["Friendly", "Friendly"],
            "year": [2025, 2026],
        }
    )

    slices = report.slice_columns(test, pd.Series({"France": "UEFA", "Spain": "UEFA"}))

    assert slices["Expérience"].tolist() == list(report.EXPERIENCE_LABELS)
    assert slices["Compétition"].tolist() == ["Amicaux", "Amicaux"]
    assert slices["Année"].tolist() == ["2025", "2026"]


def test_slice_table_adds_up():
    rng = np.random.default_rng(0)
    y = pd.Series(rng.choice(list(cleaning.RESULTS), size=300))
    proba = rng.dirichlet([2, 1, 1.5], size=300)
    slices = pd.DataFrame({"Année": rng.choice(["2025", "2026"], size=300)})

    table = report.slice_table(y, slices, proba, proba, samples=200)

    overall = table.iloc[0]
    assert overall["matches"] == 300
    assert overall["log_loss"] == pytest.approx(evaluation.match_log_loss(y, proba).mean())
    assert overall["log_loss_low"] <= overall["log_loss"] <= overall["log_loss_high"]
    assert table.loc[table["slice"] == "Année", "matches"].sum() == 300
    # Compared with itself, the model is no better and no worse on any slice.
    assert (table["difference"] == 0).all()


def test_run_writes_the_slices_and_the_figures(results, tmp_path):
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()
    shutil.copy(pipeline.REPORTS_DIR / "predictions_test.csv", reports_dir)

    table = report.run(pipeline.MODELS_DIR, reports_dir, tmp_path / "figures", results, tmp_path / "card.md")

    assert set(table["slice"]) == {"Ensemble", *report.SLICES}
    overall = table.iloc[0]
    card = pd.read_json(pipeline.MODELS_DIR / "model.json", typ="series")
    assert overall["log_loss"] == pytest.approx(card["test"][card["model"]]["log_loss"])
    assert overall["difference"] == pytest.approx(card["test_versus_elo"]["difference"])
    assert (reports_dir / "sous_groupes.csv").is_file()
    for name in report.FIGURES.values():
        assert (tmp_path / "figures" / name).is_file()
    # The versioned model card is the one the saved model gives: regenerate it with the pipeline after any change.
    assert (tmp_path / "card.md").read_text(encoding="utf-8") == (pipeline.MODELS_DIR / model_card.FILE_NAME).read_text(
        encoding="utf-8"
    )


def test_run_refuses_predictions_the_model_does_not_give(results, tmp_path):
    predictions = pd.read_csv(pipeline.REPORTS_DIR / "predictions_test.csv")
    predictions["proba_H"], predictions["proba_A"] = predictions["proba_A"], predictions["proba_H"]
    predictions.to_csv(tmp_path / "predictions_test.csv", index=False)

    with pytest.raises(ValueError, match="relancer le pipeline"):
        report.run(pipeline.MODELS_DIR, tmp_path, tmp_path / "figures", results)

"""Report on the saved model: quality by slice of the test set and figures of the model.

    python -m football_ml.report          # reads models/ and reports/predictions_test.csv, writes reports/ and
                                          # models/MODEL_CARD.md

The pipeline calls it after the test measurement; this command rebuilds the report without the hyperparameter
search. The test set describes the model here: nothing in this report is used to change it (ADR 0003).

A single score can hide a slice where the model is weak (ML Test Score, test Model 6). The test matches are cut by:
- experience: World Football Elo considers the rating of a team with fewer than 30 matches provisional;
- confederation, deduced from the continental competitions each team played before the test period;
- type of competition and year (2026 is further from the end of training than 2025).
"""

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from football_ml import cleaning, evaluation, models, pipeline, plots
from football_ml.features import PROVISIONAL_MATCHES

OTHER, INTERCONTINENTAL = "Hors confédérations", "Intercontinental"
# Official competitions of each confederation. Regional cups that mix confederations (Arab Cup, for instance) and
# the cups of teams outside FIFA are left out.
CONFEDERATION_TOURNAMENTS = {
    "UEFA": ("UEFA Euro", "UEFA Euro qualification", "UEFA Nations League"),
    "CAF": (
        "African Cup of Nations",
        "African Cup of Nations qualification",
        "African Nations Championship",
        "African Nations Championship qualification",
    ),
    "AFC": (
        "AFC Asian Cup",
        "AFC Asian Cup qualification",
        "AFC Challenge Cup",
        "AFC Challenge Cup qualification",
        "AFC Solidarity Cup",
    ),
    "CONCACAF": (
        "Gold Cup",
        "Gold Cup qualification",
        "CONCACAF Nations League",
        "CONCACAF Nations League qualification",
        "CONCACAF Championship",
        "CONCACAF Championship qualification",
        "CFU Caribbean Cup",
        "CFU Caribbean Cup qualification",
    ),
    "CONMEBOL": ("Copa América", "Copa América qualification"),
    "OFC": ("Oceania Nations Cup", "Oceania Nations Cup qualification"),
}
CONFEDERATION_START = 2010
EXPERIENCE_LABELS = ("Deux équipes établies", "Au moins une équipe provisoire")
SLICES = ("Expérience", "Confédération", "Compétition", "Année")
FIGURES = {
    "confusion": "modele_matrice_de_confusion.png",
    "reliability": "modele_calibration.png",
    "slices": "modele_sous_groupes.png",
    "importance": "modele_variables_influentes.png",
}


def confederations(results: pd.DataFrame, start: int = CONFEDERATION_START) -> pd.Series:
    """Confederation of each team: the one whose official competitions it played most, from `start` to the end of
    the validation period (before the test). Teams that played none of them are absent."""
    lookup = {name: confederation for confederation, names in CONFEDERATION_TOURNAMENTS.items() for name in names}
    period = results[(results["year"] >= start) & (results["date"] <= models.VALIDATION_END)]
    confederation = period["tournament"].map(lookup)
    played = pd.concat(
        [
            pd.DataFrame({"team": period["home_team"], "confederation": confederation}),
            pd.DataFrame({"team": period["away_team"], "confederation": confederation}),
        ]
    ).dropna()
    counts = played.value_counts().reset_index()
    # Most matches first, then alphabetical order: a tie always gives the same answer.
    counts = counts.sort_values(["team", "count", "confederation"], ascending=[True, False, True])
    return counts.drop_duplicates("team").set_index("team")["confederation"]


def match_confederation(home: pd.Series, away: pd.Series, by_team: pd.Series) -> pd.Series:
    """The confederation of both teams when they share it, otherwise intercontinental, or outside confederations."""
    home_confederation = home.map(by_team).fillna(OTHER)
    away_confederation = away.map(by_team).fillna(OTHER)
    outside = (home_confederation == OTHER) | (away_confederation == OTHER)
    kind = np.select(
        [outside, home_confederation == away_confederation], [OTHER, home_confederation], default=INTERCONTINENTAL
    )
    return pd.Series(kind, index=home.index, dtype="str")


def slice_columns(test: pd.DataFrame, by_team: pd.Series) -> pd.DataFrame:
    """The slices of each test match, from what was known before it."""
    provisional = (test["home_matches"] < PROVISIONAL_MATCHES) | (test["away_matches"] < PROVISIONAL_MATCHES)
    return pd.DataFrame(
        {
            "Expérience": np.where(provisional, EXPERIENCE_LABELS[1], EXPERIENCE_LABELS[0]),
            "Confédération": match_confederation(test["home_team"], test["away_team"], by_team),
            "Compétition": cleaning.competition_type(test["tournament"]).map(plots.COMPETITION_LABELS),
            "Année": test["year"].astype(str),
        },
        index=test.index,
    )


def slice_table(
    y_true: pd.Series, slices: pd.DataFrame, proba: np.ndarray, reference: np.ndarray, samples: int = 2000
) -> pd.DataFrame:
    """Log loss of the model and difference with the reference (Elo alone) for every group, with 95 % intervals."""
    y_true = np.asarray(y_true)
    groups = [("Ensemble", "Tous les matchs", np.ones(len(y_true), dtype=bool))]
    for column in slices.columns:
        for group in slices[column].value_counts().index:
            groups.append((column, group, (slices[column] == group).to_numpy()))
    rows = []
    for column, group, mask in groups:
        losses = evaluation.match_log_loss(y_true[mask], proba[mask])
        log_loss, low, high = evaluation.bootstrap_mean(losses, samples)
        versus = evaluation.bootstrap_difference(y_true[mask], proba[mask], reference[mask], samples)
        accuracy = (evaluation.predicted_outcome(proba[mask]) == y_true[mask]).mean()
        rows.append(
            {
                "slice": column,
                "group": group,
                "matches": int(mask.sum()),
                "accuracy": float(accuracy),
                "log_loss": log_loss,
                "log_loss_low": low,
                "log_loss_high": high,
                "reference_log_loss": float(evaluation.match_log_loss(y_true[mask], reference[mask]).mean()),
                "difference": versus["difference"],
                "difference_low": versus["low"],
                "difference_high": versus["high"],
            }
        )
    return pd.DataFrame(rows)


def run(
    models_dir: Path = pipeline.MODELS_DIR,
    reports_dir: Path = pipeline.REPORTS_DIR,
    figures_dir: Path = plots.FIGURES_DIR,
    results: pd.DataFrame | None = None,
    card_path: Path | None = None,
) -> pd.DataFrame:
    """Writes reports/sous_groupes.csv, the figures of the model and its model card (`models/MODEL_CARD.md` unless
    `card_path` says otherwise), and returns the table of slices."""
    from football_ml import model_card, prediction  # imported here: both modules import this one

    card = json.loads((models_dir / "model.json").read_text(encoding="utf-8"))
    results = cleaning.load_clean_results() if results is None else results
    dataset = models.dataset(results, window=card["window"])
    _, validation, test = models.split(dataset)

    model = pipeline.load_model(models_dir / "model.skops")
    proba = evaluation.ordered_proba(model, test)
    saved = pd.read_csv(reports_dir / "predictions_test.csv")[["proba_H", "proba_D", "proba_A"]].to_numpy()
    if proba.shape != saved.shape or not np.allclose(proba, saved):
        raise ValueError("Le modèle sauvegardé ne redonne pas les prédictions enregistrées : relancer le pipeline.")

    # The reference is trained like in the pipeline: same rows as the final model.
    reference_rows = pipeline.rows_until(dataset, card["training_start"], pd.Timestamp(card["trained_until"]))
    reference = pipeline._fit(models.baselines()["Elo seul"], reference_rows, None)
    reference_proba = evaluation.ordered_proba(reference, test)

    table = slice_table(test[models.TARGET], slice_columns(test, confederations(results)), proba, reference_proba)
    table.to_csv(reports_dir / "sous_groupes.csv", index=False)

    # Importance as in the notebook: the chosen settings trained on the training set, shuffled on the validation set.
    chosen_train, weights = pipeline.training_rows(dataset, card["training_start"])
    chosen = models.candidates()[card["model"]].set_params(**{f"model__{k}": v for k, v in card["params"].items()})
    pipeline._fit(chosen, chosen_train, weights)
    importance = evaluation.grouped_permutation_importance(
        chosen, validation[models.FEATURES], validation[models.TARGET], models.FEATURE_GROUPS
    )

    figures_dir.mkdir(parents=True, exist_ok=True)
    figures = {
        "confusion": plots.confusion_matrices({"Test (2025-2026)": evaluation.confusion(test[models.TARGET], proba)}),
        "reliability": plots.reliability(test[models.TARGET], proba),
        "slices": plots.slices(table),
        "importance": plots.importance(importance),
    }
    for name, figure in figures.items():
        figure.savefig(figures_dir / FIGURES[name], dpi=150, bbox_inches="tight")
        plt.close(figure)

    text = model_card.render(
        card,
        prediction.model_version(models_dir / "model.skops"),
        table,
        importance,
        model_card.coefficients(model),
        reference_rows,
        proba,
        test[models.TARGET],
    )
    (card_path or models_dir / model_card.FILE_NAME).write_text(text, encoding="utf-8")
    return table


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args(argv)
    table = run()
    print(f"Sous-groupes : {len(table)} groupes, figures dans {plots.FIGURES_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Prediction of a match to come with the saved model, shared by the API and the dashboard.

The variables of a match to come are those of `features.FeatureBuilder` after the last match of the data, with
the form window of the saved model (read from its card): the same code that built the training data.

On neutral ground, the prediction is the average of both orders of the teams (ADR 0007): in the data, the team named
first wins more often even at equal Elo, but for a match to come the order a user types is arbitrary.

Each prediction comes with an explanation: for each group of variables, how far the probabilities move when that
group alone takes its average value of the training matches (the most frequent value for the ground and the
competition level). The expected score of the Elo is computed again from the Elo gap and the ground, so that
the ground's effect includes the home advantage. On neutral ground, the effects too are averaged over both orders.
The effects do not add up exactly to the prediction: the model is linear in the log-odds, not in the probabilities.
"""

import difflib
import hashlib
import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from football_ml import cleaning, evaluation, features, models, pipeline

MODELS_DIR = pipeline.MODELS_DIR
OUTCOME_LABELS = {cleaning.HOME_WIN: "home_win", cleaning.DRAW: "draw", cleaning.AWAY_WIN: "away_win"}
# The longest gap between two FIFA international windows runs from November to March, about four months: data older
# than that has missed a whole window of matches.
STALE_AFTER_DAYS = 120


class UnknownNameError(ValueError):
    """A team or competition that is not in the data, with the closest known names."""

    def __init__(self, kind: str, name: str, suggestions: list[str]):
        self.kind, self.name, self.suggestions = kind, name, suggestions
        hint = f" Vouliez-vous dire : {', '.join(suggestions)} ?" if suggestions else ""
        super().__init__(f"{kind} inconnue : {name!r}.{hint}")


def closest(name: str, known: list[str], limit: int = 3) -> list[str]:
    """The known names closest to `name`, ignoring case, best first."""
    lowered = {value.lower(): value for value in known}
    return [lowered[match] for match in difflib.get_close_matches(name.lower(), list(lowered), n=limit, cutoff=0.6)]


def reference_values(built: pd.DataFrame) -> dict:
    """Average match of `built`: mean of each variable, most frequent ground and competition level."""
    values = built.drop(columns=["neutral", "level"]).mean().to_dict()  # the mean skips missing form
    values["neutral"] = bool(built["neutral"].mode()[0])
    values["level"] = built["level"].mode()[0]
    return values


def model_version(path: Path) -> str:
    """Short fingerprint of the saved model file: it changes whenever the model is retrained."""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def _labelled(values) -> dict[str, float]:
    return {OUTCOME_LABELS[outcome]: float(value) for outcome, value in zip(cleaning.RESULTS, values, strict=True)}


@dataclass
class Predictor:
    """The saved model with the current state of every team."""

    model: object
    card: dict
    builder: features.FeatureBuilder
    tournaments: list[str]
    data_until: pd.Timestamp
    reference: dict
    version: str
    teams: list[str] = field(init=False)

    def __post_init__(self):
        self.teams = sorted(self.builder.teams)

    @classmethod
    def load(cls, models_dir: Path = MODELS_DIR, results: pd.DataFrame | None = None) -> "Predictor":
        card = json.loads((models_dir / "model.json").read_text(encoding="utf-8"))
        results = cleaning.load_clean_results() if results is None else results
        built, builder = features.build_features(results, window=card["window"])
        training = (results["year"] >= int(card["training_start"])) & (
            results["date"] <= pd.Timestamp(card["trained_until"])
        )
        return cls(
            model=pipeline.load_model(models_dir / "model.skops"),
            card=card,
            builder=builder,
            tournaments=sorted(results["tournament"].unique()),
            data_until=results["date"].max(),
            reference=reference_values(built[training]),
            version=model_version(models_dir / "model.skops"),
        )

    def data_age(self, today: date) -> int:
        """Days between the last match of the data and `today`."""
        return (today - self.data_until.date()).days

    def is_stale(self, today: date) -> bool:
        """True when the data has missed at least one international window (STALE_AFTER_DAYS)."""
        return self.data_age(today) > STALE_AFTER_DAYS

    def check_team(self, team: str) -> str:
        # Membership test first: the builder's dictionary would otherwise create a new team on access.
        if team not in self.builder.teams:
            raise UnknownNameError("Équipe", team, closest(team, self.teams))
        return team

    def check_tournament(self, tournament: str) -> str:
        if tournament not in self.tournaments:
            raise UnknownNameError("Compétition", tournament, closest(tournament, self.tournaments))
        return tournament

    def team_state(self, team: str) -> dict:
        """Elo, number of matches and recent form of a team (over the model's window), before its next match."""
        return self.builder.teams[self.check_team(team)].variables()

    def ranking(self) -> pd.DataFrame:
        """Every team with its current state, highest Elo first."""
        return self.builder.snapshot().rename_axis("team").reset_index()

    def _proba(self, rows: list[dict]) -> np.ndarray:
        """Probabilities (H, D, A) of one match given in one order, or in both orders on neutral ground."""
        frame = pd.DataFrame(rows)[models.FEATURES]
        frame["neutral"] = frame["neutral"].astype(int)
        proba = evaluation.ordered_proba(self.model, frame)
        # On neutral ground the order of the teams is arbitrary: average both orders (ADR 0007).
        return proba[0] if len(proba) == 1 else (proba[0] + proba[1][::-1]) / 2

    def _average(self, row: dict, columns: list[str]) -> dict:
        """`row` with `columns` set to the average match. The expected score follows the Elo gap and the ground."""
        row = {**row, **{name: self.reference[name] for name in columns}}
        advantage = 0 if row["neutral"] else features.HOME_ADVANTAGE
        return {**row, "elo_expected": features.expected_score(row["elo_diff"] + advantage)}

    def predict(self, home_team: str, away_team: str, neutral: bool = False, tournament: str = "Friendly") -> dict:
        """Probabilities of a home win, a draw and an away win for a match played after the last one of the data.

        Raises UnknownNameError for a name that is not in the data and ValueError when both teams are the same.
        """
        if home_team == away_team:
            raise ValueError("Une équipe ne peut pas jouer contre elle-même.")
        self.check_team(home_team)
        self.check_team(away_team)
        self.check_tournament(tournament)
        orders = [(home_team, away_team), (away_team, home_team)] if neutral else [(home_team, away_team)]
        rows = [self.builder.variables(first, second, neutral, tournament) for first, second in orders]
        proba = self._proba(rows)
        explanation = {
            group: _labelled(proba - self._proba([self._average(row, columns) for row in rows]))
            for group, columns in models.FEATURE_GROUPS.items()
        }
        probabilities = _labelled(proba)
        row = rows[0]
        warnings = [
            f"Elo provisoire pour {team} : {matches} matchs joués, moins de {features.PROVISIONAL_MATCHES}."
            for team, matches in ((home_team, row["home_matches"]), (away_team, row["away_matches"]))
            if matches < features.PROVISIONAL_MATCHES
        ]
        return {
            "probabilities": probabilities,
            "most_likely": max(probabilities, key=probabilities.get),
            "home_elo": row["home_elo"],
            "away_elo": row["away_elo"],
            "level": row["level"],
            "explanation": explanation,
            "warnings": warnings,
            "model_version": self.version,
        }

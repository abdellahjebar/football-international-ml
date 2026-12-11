"""Prediction of a match to come with the saved model, shared by the API and the dashboard.

The variables of a match to come are those of `features.FeatureBuilder` after the last match of the data, with
the form window of the saved model (read from its card): the same code that built the training data.

On neutral ground, the prediction is the average of both orders of the teams (ADR 0007): in the data, the team named
first wins more often even at equal Elo, but for a match to come the order a user types is arbitrary.
"""

import difflib
import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from football_ml import cleaning, evaluation, features, models, pipeline

MODELS_DIR = pipeline.MODELS_DIR
OUTCOME_LABELS = {cleaning.HOME_WIN: "home_win", cleaning.DRAW: "draw", cleaning.AWAY_WIN: "away_win"}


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


@dataclass
class Predictor:
    """The saved model with the current state of every team."""

    model: object
    card: dict
    builder: features.FeatureBuilder
    tournaments: list[str]
    data_until: pd.Timestamp
    teams: list[str] = field(init=False)

    def __post_init__(self):
        self.teams = sorted(self.builder.teams)

    @classmethod
    def load(cls, models_dir: Path = MODELS_DIR, results: pd.DataFrame | None = None) -> "Predictor":
        card = json.loads((models_dir / "model.json").read_text(encoding="utf-8"))
        results = cleaning.load_clean_results() if results is None else results
        _, builder = features.build_features(results, window=card["window"])
        return cls(
            model=pipeline.load_model(models_dir / "model.skops"),
            card=card,
            builder=builder,
            tournaments=sorted(results["tournament"].unique()),
            data_until=results["date"].max(),
        )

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

    def _proba(self, row: dict):
        frame = pd.DataFrame([row])[models.FEATURES].assign(neutral=int(row["neutral"]))
        return evaluation.ordered_proba(self.model, frame)[0]

    def predict(self, home_team: str, away_team: str, neutral: bool = False, tournament: str = "Friendly") -> dict:
        """Probabilities of a home win, a draw and an away win for a match played after the last one of the data.

        Raises UnknownNameError for a name that is not in the data and ValueError when both teams are the same.
        """
        if home_team == away_team:
            raise ValueError("Une équipe ne peut pas jouer contre elle-même.")
        self.check_team(home_team)
        self.check_team(away_team)
        self.check_tournament(tournament)
        row = self.builder.variables(home_team, away_team, neutral, tournament)
        proba = self._proba(row)
        if neutral:
            # On neutral ground the order of the teams is arbitrary: average both orders (ADR 0007).
            swapped = self._proba(self.builder.variables(away_team, home_team, neutral, tournament))
            proba = (proba + swapped[::-1]) / 2
        probabilities = {OUTCOME_LABELS[outcome]: float(p) for outcome, p in zip(cleaning.RESULTS, proba, strict=True)}
        return {
            "probabilities": probabilities,
            "most_likely": max(probabilities, key=probabilities.get),
            "home_elo": row["home_elo"],
            "away_elo": row["away_elo"],
            "level": row["level"],
        }

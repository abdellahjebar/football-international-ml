"""Prediction API (bonus of the brief, ADR 0006).

    uvicorn football_ml.api:app            # then http://localhost:8000/docs
    python -m football_ml.api web/openapi.json   # writes the contract the interface generates its types from

The model and the state of the teams are loaded once, when the application starts (`lifespan`), not on each
request. A name that is not in the data is refused with the closest known names: a team in the path gives a 404,
a team or competition in the body of a prediction a 422, like any other invalid field.

Each prediction carries the version of the model that made it (a fingerprint of the model file) and `GET /model`
returns the card of that model. `GET /health` says how old the data is: the service still answers with stale data,
but flags it, since the Elo of the teams no longer includes their latest matches.
"""

import argparse
import json
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

import football_ml
from football_ml.prediction import STALE_AFTER_DAYS, Predictor, UnknownNameError

Outcome = Literal["home_win", "draw", "away_win"]


class PredictionRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [{"home_team": "France", "away_team": "Brazil", "neutral": True, "tournament": "Friendly"}]
        },
    )

    home_team: str = Field(description="Équipe qui reçoit, ou première nommée sur terrain neutre.", min_length=1)
    away_team: str = Field(description="Équipe qui se déplace.", min_length=1)
    neutral: bool = Field(False, description="Match joué sur terrain neutre.")
    tournament: str = Field("Friendly", description="Compétition, telle qu'elle est nommée dans les données.")

    @model_validator(mode="after")
    def different_teams(self) -> "PredictionRequest":
        if self.home_team == self.away_team:
            raise ValueError("Une équipe ne peut pas jouer contre elle-même.")
        return self


class Probabilities(BaseModel):
    home_win: float = Field(ge=0, le=1)
    draw: float = Field(ge=0, le=1)
    away_win: float = Field(ge=0, le=1)


class Shift(BaseModel):
    home_win: float = Field(ge=-1, le=1)
    draw: float = Field(ge=-1, le=1)
    away_win: float = Field(ge=-1, le=1)


class PredictionResponse(BaseModel):
    home_team: str
    away_team: str
    neutral: bool
    tournament: str
    level: str = Field(description="Niveau de la compétition, qui fixe le poids du match dans l'Elo.")
    probabilities: Probabilities
    most_likely: Outcome
    home_elo: float
    away_elo: float
    data_until: str = Field(description="Date du dernier match connu : l'état des équipes est celui de ce jour.")
    explanation: dict[str, Shift] = Field(
        description="Pour chaque groupe de variables, écart de probabilité dû à ce groupe : la prédiction moins la"
        " prédiction où ce groupe prend sa valeur moyenne de l'entraînement. Les écarts ne s'additionnent pas"
        " exactement."
    )
    warnings: list[str] = Field(description="Limites de cette prédiction, par exemple un Elo encore provisoire.")
    model_version: str = Field(description="Empreinte du fichier du modèle qui a fait la prédiction.")


class TeamState(BaseModel):
    team: str
    elo: float
    matches: int
    win_rate: float | None = Field(description="Part de victoires sur les derniers matchs (fenêtre du modèle).")
    draw_rate: float | None
    loss_rate: float | None
    goals_for: float | None = Field(description="Buts marqués par match sur les derniers matchs.")
    goals_against: float | None


class Health(BaseModel):
    status: Literal["ok"]
    model: str
    model_version: str
    trained_until: str
    data_until: str
    data_age_days: int = Field(description="Jours écoulés depuis le dernier match connu.")
    data_stale: bool = Field(
        description=f"Données de plus de {STALE_AFTER_DAYS} jours : au moins une fenêtre internationale manque."
    )
    teams: int


class ModelInfo(BaseModel):
    version: str = Field(description="Empreinte du fichier du modèle.")
    card: dict[str, Any] = Field(description="Fiche du modèle : choix, réglages, mesures, données, versions.")


def _missing_to_none(state: dict) -> dict:
    return {key: (None if value != value else value) for key, value in state.items()}  # NaN != NaN


def create_app(load: Callable[[], Predictor] = Predictor.load, today: Callable[[], date] = date.today) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.predictor = load()
        yield

    app = FastAPI(
        title="Football international : prédiction",
        description="Probabilités de victoire à domicile, de nul et de victoire à l'extérieur d'un match international"
        " à venir, avec le modèle du projet (régression logistique sur l'Elo et la forme récente).",
        version=football_ml.__version__,
        lifespan=lifespan,
    )

    def get_predictor(request: Request) -> Predictor:
        return request.app.state.predictor

    PredictorDependency = Annotated[Predictor, Depends(get_predictor)]

    @app.get("/", include_in_schema=False)
    def root() -> RedirectResponse:
        return RedirectResponse("/docs")

    @app.get("/health", summary="État du service")
    def health(predictor: PredictorDependency) -> Health:
        now = today()
        return Health(
            status="ok",
            model=predictor.card["model"],
            model_version=predictor.version,
            trained_until=predictor.card["trained_until"],
            data_until=str(predictor.data_until.date()),
            data_age_days=predictor.data_age(now),
            data_stale=predictor.is_stale(now),
            teams=len(predictor.teams),
        )

    @app.get("/model", summary="Fiche du modèle qui sert les prédictions")
    def model(predictor: PredictorDependency) -> ModelInfo:
        return ModelInfo(version=predictor.version, card=predictor.card)

    @app.get("/teams", summary="Toutes les équipes, de la mieux classée à la moins bien classée (Elo)")
    def teams(predictor: PredictorDependency) -> list[TeamState]:
        return [TeamState(**_missing_to_none(row)) for row in predictor.ranking().to_dict("records")]

    @app.get("/tournaments", summary="Toutes les compétitions, telles qu'elles sont nommées dans les données")
    def tournaments(predictor: PredictorDependency) -> list[str]:
        return predictor.tournaments

    @app.get(
        "/teams/{team}",
        summary="État actuel d'une équipe",
        responses={status.HTTP_404_NOT_FOUND: {"description": "Équipe inconnue, avec les noms les plus proches."}},
    )
    def team(team: str, predictor: PredictorDependency) -> TeamState:
        try:
            state = predictor.team_state(team)
        except UnknownNameError as error:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, detail={"message": str(error), "suggestions": error.suggestions}
            ) from error
        return TeamState(team=team, **_missing_to_none(state))

    @app.post(
        "/predictions",
        summary="Prédire l'issue d'un match à venir",
        responses={status.HTTP_422_UNPROCESSABLE_CONTENT: {"description": "Équipe ou compétition inconnue."}},
    )
    def predict(request: PredictionRequest, predictor: PredictorDependency) -> PredictionResponse:
        try:
            result = predictor.predict(request.home_team, request.away_team, request.neutral, request.tournament)
        except UnknownNameError as error:
            field = (
                "tournament"
                if error.kind == "Compétition"
                else ("home_team" if error.name == request.home_team else "away_team")
            )
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=[
                    {
                        "loc": ["body", field],
                        "msg": str(error),
                        "type": "unknown_name",
                        "input": error.name,
                        "suggestions": error.suggestions,
                    }
                ],
            ) from error
        return PredictionResponse(**request.model_dump(), **result, data_until=str(predictor.data_until.date()))

    return app


app = create_app()


def _as_javascript(value: Any) -> Any:
    """`value` with whole floats as integers: 1.0 is written 1, as JavaScript writes it.

    release-please rewrites the version of the contract with JavaScript: without this, it would also turn every 1.0
    into 1, and the contract would no longer match the API.
    """
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, dict):
        return {key: _as_javascript(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_as_javascript(item) for item in value]
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Écrit le contrat OpenAPI de l'API.")
    parser.add_argument("output", type=Path, help="fichier JSON à écrire")
    arguments = parser.parse_args(argv)
    # The schema does not need the model: the application is not started.
    contract = _as_javascript(app.openapi())
    arguments.output.write_text(json.dumps(contract, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

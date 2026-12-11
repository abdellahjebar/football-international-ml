import datetime
import json
import math
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import football_ml
from football_ml import api, prediction

ROOT = Path(api.__file__).parents[2]


@pytest.fixture(scope="module")
def predictor():
    return prediction.Predictor.load()


@pytest.fixture(scope="module")
def client(predictor):
    # The context manager runs the lifespan: the model is loaded once for all the tests of the module.
    with TestClient(api.create_app(lambda: predictor)) as client:
        yield client


def test_health_describes_the_model(client):
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["model"] == "Régression logistique"
    assert body["teams"] > 300
    assert len(body["model_version"]) == 12
    assert body["data_age_days"] >= 0


@pytest.mark.parametrize(
    ("days", "stale"), [(prediction.STALE_AFTER_DAYS, False), (prediction.STALE_AFTER_DAYS + 1, True)]
)
def test_health_flags_stale_data(predictor, days, stale):
    today = predictor.data_until.date() + datetime.timedelta(days=days)
    with TestClient(api.create_app(lambda: predictor, today=lambda: today)) as client:
        body = client.get("/health").json()

    assert body["status"] == "ok"
    assert body["data_age_days"] == days
    assert body["data_stale"] is stale


def test_model_card(client):
    response = client.get("/model")

    assert response.status_code == 200
    body = response.json()
    assert body["version"] == client.get("/health").json()["model_version"]
    assert body["card"]["model"] == "Régression logistique"
    assert body["card"]["quality_gate"]["passed"] is True


def test_root_redirects_to_the_documentation(client):
    response = client.get("/", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"] == "/docs"


def test_prediction(client):
    response = client.post("/predictions", json={"home_team": "France", "away_team": "Brazil", "neutral": True})

    assert response.status_code == 200
    body = response.json()
    assert math.isclose(sum(body["probabilities"].values()), 1)
    assert body["most_likely"] in body["probabilities"]
    assert body["tournament"] == "Friendly"
    assert body["data_until"] == "2026-11-17"
    assert body["model_version"] == client.get("/health").json()["model_version"]
    assert set(body["explanation"]) == {
        "Elo",
        "Forme récente",
        "Buts récents",
        "Expérience",
        "Terrain neutre",
        "Niveau de la compétition",
    }
    assert set(body["explanation"]["Elo"]) == {"home_win", "draw", "away_win"}
    assert body["warnings"] == []


@pytest.mark.parametrize(
    ("payload", "field", "suggestion"),
    [
        ({"home_team": "Brasil", "away_team": "France"}, "home_team", "Brazil"),
        ({"home_team": "France", "away_team": "Brasil"}, "away_team", "Brazil"),
        ({"home_team": "France", "away_team": "Spain", "tournament": "Frendly"}, "tournament", "Friendly"),
    ],
)
def test_unknown_names_give_a_422_with_suggestions(client, payload, field, suggestion):
    response = client.post("/predictions", json=payload)

    assert response.status_code == 422
    error = response.json()["detail"][0]
    assert error["loc"] == ["body", field]
    assert suggestion in error["suggestions"]


@pytest.mark.parametrize(
    "payload",
    [
        {"home_team": "France", "away_team": "France"},
        {"home_team": "France"},
        {"home_team": "France", "away_team": "Brazil", "neutral": "peut-être"},
        {"home_team": "France", "away_team": "Brazil", "score": 2},
    ],
)
def test_invalid_requests_give_a_422(client, payload):
    assert client.post("/predictions", json=payload).status_code == 422


def test_teams_are_ranked_by_elo(client):
    teams = client.get("/teams").json()

    elos = [team["elo"] for team in teams]
    assert elos == sorted(elos, reverse=True)
    assert {"team", "elo", "matches", "win_rate"} <= set(teams[0])


def test_team(client):
    response = client.get("/teams/France")

    assert response.status_code == 200
    assert response.json()["team"] == "France"


def test_unknown_team_gives_a_404_with_suggestions(client):
    response = client.get("/teams/Frnace")

    assert response.status_code == 404
    assert "France" in response.json()["detail"]["suggestions"]


def test_openapi_documents_the_endpoints(client):
    paths = client.get("/openapi.json").json()["paths"]

    assert {"/health", "/model", "/teams", "/teams/{team}", "/tournaments", "/predictions"} <= set(paths)


def test_tournaments(client):
    tournaments = client.get("/tournaments").json()

    assert "Friendly" in tournaments
    assert "FIFA World Cup" in tournaments
    assert tournaments == sorted(tournaments)


def test_the_versioned_contract_is_up_to_date(tmp_path):
    # The interface generates its types from web/openapi.json: regenerate both after changing the API.
    assert api.main([str(tmp_path / "openapi.json")]) == 0
    assert (tmp_path / "openapi.json").read_text(encoding="utf-8") == (ROOT / "web" / "openapi.json").read_text(
        encoding="utf-8"
    )


def test_the_api_carries_the_version_of_the_project():
    # release-please bumps pyproject.toml and, through extra-files, the version of the versioned contract.
    config = json.loads((ROOT / "release-please-config.json").read_text(encoding="utf-8"))
    contract = json.loads((ROOT / "web" / "openapi.json").read_text(encoding="utf-8"))

    assert api.app.version == football_ml.__version__
    assert contract["info"]["version"] == football_ml.__version__
    assert {"type": "json", "path": "web/openapi.json", "jsonpath": "$.info.version"} in config["packages"]["."][
        "extra-files"
    ]


def test_the_contract_is_written_as_javascript_writes_it():
    # release-please rewrites the contract with JavaScript, which writes 1.0 as 1: the file must already be that way.
    contract = (ROOT / "web" / "openapi.json").read_text(encoding="utf-8")

    assert '"maximum": 1,' in contract
    assert ".0," not in contract
    assert ".0\n" not in contract

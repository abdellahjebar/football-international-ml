import math

import pytest
from fastapi.testclient import TestClient

from football_ml import api, prediction


@pytest.fixture(scope="module")
def client():
    # The context manager runs the lifespan: the model is loaded once for all the tests of the module.
    with TestClient(api.create_app(prediction.Predictor.load)) as client:
        yield client


def test_health_describes_the_model(client):
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["model"] == "Régression logistique"
    assert body["teams"] > 300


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

    assert {"/health", "/teams", "/teams/{team}", "/predictions"} <= set(paths)

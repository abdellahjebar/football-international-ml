from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from football_ml import database

DASHBOARD = str(Path(database.__file__).with_name("dashboard.py"))


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    return database.build(tmp_path_factory.mktemp("db") / "football.sqlite")


@pytest.fixture
def app(built, monkeypatch):
    # The dashboard runs in this process: it reads the database path from the module at each query.
    monkeypatch.setattr(database, "DATABASE", built)
    app = AppTest.from_file(DASHBOARD, default_timeout=120)
    app.run()
    assert not app.exception, app.exception
    return app


def test_every_tab_renders(app):
    assert [tab.label for tab in app.tabs] == ["Une équipe", "Comparer", "Prédire un match", "Le modèle"]
    assert app.selectbox(key="team").value == "France"
    assert len(app.multiselect(key="compared").value) == 5
    assert any("Régression logistique" in table.value.to_string() for table in app.dataframe)


def test_choosing_another_team_updates_the_page(app):
    app.selectbox(key="team").set_value("Brazil").run()

    assert not app.exception
    assert any("Elo de Brazil" in header.value for header in app.subheader)


def test_prediction_gives_three_probabilities(app):
    app.button[0].click().run()

    assert not app.exception
    shown = [metric.value for metric in app.metric if metric.label.startswith(("Victoire de", "Match nul"))]
    assert len(shown) == 3
    assert sum(int(value.removesuffix(" %")) for value in shown) in (99, 100, 101)


def test_prediction_is_explained(app):
    app.button[0].click().run()

    assert any(header.value == "Ce qui pèse dans la prédiction" for header in app.subheader)
    explanation = next(table.value for table in app.dataframe if "Variables" in table.value.columns)
    assert len(explanation) == 6
    assert any("Modèle " in caption.value for caption in app.caption)


def test_a_provisional_rating_is_flagged(app):
    app.selectbox(key="home").set_value("Kárpátalja")  # 11 matches in the data
    app.button[0].click().run()

    assert any("Elo provisoire pour Kárpátalja" in warning.value for warning in app.warning)


def test_same_team_twice_shows_an_error(app):
    app.selectbox(key="away").set_value("France")
    app.button[0].click().run()

    assert "elle-même" in app.error[0].value


def test_colors_stay_with_their_team(app):
    compared = app.multiselect(key="compared")
    first = dict(app.session_state["colors"])

    compared.unselect("France").run()
    after = app.session_state["colors"]

    assert "France" not in after
    assert all(after[team] == first[team] for team in after)


def test_missing_database_shows_how_to_build_it(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "DATABASE", tmp_path / "absent.sqlite")
    app = AppTest.from_file(DASHBOARD, default_timeout=60).run()

    assert "python -m football_ml.database" in app.error[0].value

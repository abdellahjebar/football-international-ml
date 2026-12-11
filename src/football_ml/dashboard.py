"""Dashboard of the project (bonus of the brief, ADR 0006).

    streamlit run src/football_ml/dashboard.py        # then http://localhost:8501

It reads the SQLite database built by `python -m football_ml.database` and predicts with the same code as the API
(`prediction.Predictor`). Tables are cached with `st.cache_data`, the model with `st.cache_resource`: both load once.
"""

import json
import sqlite3
from contextlib import closing
from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

from football_ml import database, pipeline
from football_ml.prediction import Predictor, UnknownNameError

# Validated categorical palette of the project's figures (plots.py), in its fixed order.
PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
TEXT, TEXT_SECONDARY, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
MAX_COMPARED = len(PALETTE)
DEFAULT_TEAM = "France"
DEFAULT_COMPARED = ["France", "Spain", "Argentina", "Brazil", "England"]
OUTCOME_NAMES = {"home_win": "Victoire de {home}", "draw": "Match nul", "away_win": "Victoire de {away}"}
LEVEL_NAMES = {
    "world_cup": "Coupe du monde",
    "continental": "championnat continental",
    "qualifier": "qualifications ou Ligue des nations",
    "tournament": "autre tournoi",
    "friendly": "amical",
}


def thousands(value: int) -> str:
    return f"{value:,}".replace(",", chr(0x202F))  # narrow no-break space, the French thousands separator


def percent(value: float, digits: int = 0) -> str:
    return f"{100 * value:.{digits}f} %".replace(".", ",")


@st.cache_data(show_spinner=False)
def query(sql: str, params: tuple = ()) -> pd.DataFrame:
    """Runs a read-only query on the database."""
    with closing(sqlite3.connect(f"file:{database.DATABASE}?mode=ro", uri=True)) as connection:
        return pd.read_sql_query(sql, connection, params=params)


@st.cache_resource(show_spinner="Chargement du modèle…")
def predictor() -> Predictor:
    return Predictor.load()


@st.cache_data(show_spinner=False)
def model_card() -> dict:
    return json.loads((pipeline.MODELS_DIR / "model.json").read_text(encoding="utf-8"))


def teams() -> pd.DataFrame:
    table = query("SELECT * FROM teams ORDER BY team")
    active = table["last_match"] >= "2025-01-01"
    table.loc[active, "rank"] = table.loc[active, "elo"].rank(ascending=False, method="min")
    return table.set_index("team")


def elo_history(names: list[str]) -> pd.DataFrame:
    """Elo of each team before each of its matches, with the opponent and the score as seen by the team."""
    marks = ", ".join("?" * len(names))
    history = query(
        f"""
        SELECT date, home_team AS team, home_elo AS elo, away_team AS opponent,
               home_score AS scored, away_score AS conceded, tournament
        FROM matches WHERE home_team IN ({marks})
        UNION ALL
        SELECT date, away_team, away_elo, home_team, away_score, home_score, tournament
        FROM matches WHERE away_team IN ({marks})
        ORDER BY date
        """,  # noqa: S608 (only placeholders are formatted in)
        tuple(names) * 2,
    )
    history["date"] = pd.to_datetime(history["date"])
    history["score"] = history["scored"].astype(str) + "-" + history["conceded"].astype(str)
    return history


def styled(chart: alt.Chart) -> alt.Chart:
    return (
        chart.configure_view(stroke=None)
        .configure_axis(
            labelColor=TEXT_SECONDARY, titleColor=TEXT_SECONDARY, gridColor=GRID, domainColor=AXIS, tickColor=AXIS
        )
        .configure_legend(labelColor=TEXT, titleColor=TEXT_SECONDARY, orient="top")
    )


def elo_chart(history: pd.DataFrame, colors: dict[str, str]) -> alt.Chart:
    """Elo curves with a crosshair: the nearest match of each team is shown on hover, with its details."""
    hover = alt.selection_point(fields=["date"], nearest=True, on="pointerover", empty=False, clear="pointerout")
    color = alt.Color(
        "team:N",
        title=None,
        scale=alt.Scale(domain=list(colors), range=list(colors.values())),
        legend=alt.Legend(symbolType="stroke", symbolStrokeWidth=2) if len(colors) > 1 else None,
    )
    base = alt.Chart(history).encode(
        x=alt.X("date:T", title=None),
        y=alt.Y("elo:Q", title="Elo avant le match", scale=alt.Scale(zero=False)),
        color=color,
    )
    lines = base.mark_line(strokeWidth=2, interpolate="step-after")
    points = (
        base.mark_point(filled=True, size=70, stroke="#ffffff", strokeWidth=2)
        .encode(
            opacity=alt.condition(hover, alt.value(1), alt.value(0)),
            tooltip=[
                alt.Tooltip("team:N", title="Équipe"),
                alt.Tooltip("date:T", title="Date", format="%d/%m/%Y"),
                alt.Tooltip("elo:Q", title="Elo", format=".0f"),
                alt.Tooltip("opponent:N", title="Adversaire"),
                alt.Tooltip("score:N", title="Score"),
                alt.Tooltip("tournament:N", title="Compétition"),
            ],
        )
        .add_params(hover)
    )
    rule = alt.Chart(history).mark_rule(color=AXIS).encode(x="date:T").transform_filter(hover)
    return styled(alt.layer(lines, rule, points).properties(height=380))


def explanation_table(result: dict, home: str, away: str) -> pd.DataFrame:
    """Effect of each group of variables on the three outcomes, in percentage points, largest first."""
    table = pd.DataFrame(result["explanation"]).T.mul(100)
    table = table.rename(
        columns={outcome: name.format(home=home, away=away) for outcome, name in OUTCOME_NAMES.items()}
    )
    order = table.iloc[:, 0].abs().sort_values(ascending=False).index
    return table.loc[order].rename_axis("Variables").reset_index()


def explanation_chart(table: pd.DataFrame) -> alt.Chart:
    """Diverging bars: effect of each group on the first outcome (blue raises it, orange lowers it)."""
    outcome = table.columns[1]
    data = table.assign(effect=table[outcome], sign=table[outcome].ge(0).map({True: "raises", False: "lowers"}))
    bars = (
        alt.Chart(data)
        .mark_bar(cornerRadiusEnd=4, height=18)
        .encode(
            x=alt.X("effect:Q", title=f"Effet sur « {outcome} » (points de pourcentage)"),
            y=alt.Y("Variables:N", sort=None, title=None),
            color=alt.Color("sign:N", scale=alt.Scale(domain=["raises", "lowers"], range=PALETTE[:2]), legend=None),
            tooltip=[alt.Tooltip("Variables:N")]
            + [alt.Tooltip(f"{column}:Q", format="+.1f") for column in table.columns[1:]],
        )
    )
    zero = alt.Chart(pd.DataFrame({"effect": [0]})).mark_rule(color=AXIS).encode(x="effect:Q")
    return styled(alt.layer(zero, bars).properties(height=36 * len(table)))


def stable_colors(selected: list[str]) -> dict[str, str]:
    """A color per team that stays the same while the team is selected, whatever is added or removed around it."""
    assigned = st.session_state.setdefault("colors", {})
    for team in list(assigned):
        if team not in selected:
            del assigned[team]
    for team in selected:
        if team not in assigned:
            assigned[team] = next(color for color in PALETTE if color not in assigned.values())
    return {team: assigned[team] for team in selected}


def team_tab(table: pd.DataFrame) -> None:
    names = list(table.index)
    team = st.selectbox("Équipe", names, index=names.index(DEFAULT_TEAM), key="team")
    row = table.loc[team]
    columns = st.columns(4)
    columns[0].metric(
        "Elo actuel",
        f"{row['elo']:.0f}",
        help="Après son dernier match. Rang parmi les équipes qui ont joué depuis 2025.",
    )
    if pd.notna(row["rank"]):
        columns[0].caption(f"{int(row['rank'])}ᵉ sur {int(table['rank'].notna().sum())} équipes actives")
    columns[1].metric("Matchs", thousands(int(row["matches"])))
    columns[1].caption(f"{row['first_match'][:4]} à {row['last_match'][:4]}")
    columns[2].metric("Victoires", percent(row["win_rate"]))
    columns[2].caption(f"IC à 95 % : {percent(row['win_rate_low'])} à {percent(row['win_rate_high'])}")
    columns[3].metric("Buts par match", f"{row['goals_for'] / row['matches']:.2f}".replace(".", ","))
    columns[3].caption(f"encaissés : {row['goals_against'] / row['matches']:.2f}".replace(".", ","))

    st.subheader(f"Elo de {team} depuis {row['first_match'][:4]}")
    history = elo_history([team])
    st.altair_chart(elo_chart(history, {team: PALETTE[0]}), width="stretch", theme=None)
    st.caption("Faites glisser pour vous déplacer, molette pour zoomer : le graphique est interactif.")

    st.subheader("Derniers matchs")
    recent = history.tail(10).iloc[::-1]
    st.dataframe(
        recent[["date", "opponent", "score", "tournament", "elo"]].rename(
            columns={
                "date": "Date",
                "opponent": "Adversaire",
                "score": "Score",
                "tournament": "Compétition",
                "elo": "Elo avant",
            }
        ),
        hide_index=True,
        width="stretch",
        column_config={
            "Date": st.column_config.DateColumn(format="DD/MM/YYYY"),
            "Elo avant": st.column_config.NumberColumn(format="%.0f"),
        },
    )


def compare_tab(table: pd.DataFrame) -> None:
    selected = st.multiselect(
        f"Équipes à comparer ({MAX_COMPARED} au plus)",
        list(table.index),
        default=DEFAULT_COMPARED,
        max_selections=MAX_COMPARED,
        key="compared",
    )
    if not selected:
        st.info("Choisissez au moins une équipe.")
        return
    colors = stable_colors(selected)
    chart = elo_chart(elo_history(selected), colors)
    st.altair_chart(chart, width="stretch", theme=None)

    rows = table.loc[selected]
    comparison = pd.DataFrame(
        {
            "Équipe": selected,
            "Elo actuel": rows["elo"].round().astype(int).to_numpy(),
            "Rang": rows["rank"].to_numpy(),
            "Matchs": rows["matches"].to_numpy(),
            "Victoires": (100 * rows["win_rate"]).to_numpy(),
            "Nuls": (100 * rows["draws"] / rows["matches"]).to_numpy(),
            "Buts marqués par match": (rows["goals_for"] / rows["matches"]).to_numpy(),
            "Buts encaissés par match": (rows["goals_against"] / rows["matches"]).to_numpy(),
        }
    )
    st.dataframe(
        comparison,
        hide_index=True,
        width="stretch",
        column_config={
            "Rang": st.column_config.NumberColumn(format="%d"),
            "Victoires": st.column_config.NumberColumn(format="%.1f %%"),
            "Nuls": st.column_config.NumberColumn(format="%.1f %%"),
            "Buts marqués par match": st.column_config.NumberColumn(format="%.2f"),
            "Buts encaissés par match": st.column_config.NumberColumn(format="%.2f"),
        },
    )


def prediction_tab(model: Predictor) -> None:
    st.markdown(
        "Le modèle part de l'état des équipes après le dernier match connu "
        f"(**{model.data_until:%d/%m/%Y}**) : Elo et forme sur les {model.card['window']} derniers matchs."
    )
    if model.is_stale(date.today()):
        st.warning(
            f"Les données datent de {model.data_age(date.today())} jours : au moins une fenêtre internationale "
            "manque. Pour les mettre à jour : changer le commit et les empreintes de `football_ml/data.py` (ADR 0001), "
            "puis relancer le pipeline.",
            icon=":material/schedule:",
        )
    with st.form("prediction"):
        left, right = st.columns(2)
        home = left.selectbox("Équipe à domicile", model.teams, index=model.teams.index("France"), key="home")
        away = right.selectbox("Équipe à l'extérieur", model.teams, index=model.teams.index("Brazil"), key="away")
        tournament = left.selectbox("Compétition", model.tournaments, index=model.tournaments.index("Friendly"))
        neutral = right.checkbox("Terrain neutre", value=False)
        submitted = st.form_submit_button("Prédire", type="primary")
    if not submitted:
        return
    try:
        result = model.predict(home, away, neutral, tournament)
    except (UnknownNameError, ValueError) as error:
        st.error(str(error))
        return
    columns = st.columns(3)
    for column, (outcome, probability) in zip(columns, result["probabilities"].items(), strict=True):
        label = OUTCOME_NAMES[outcome].format(home=home, away=away)
        column.metric(
            label, percent(probability), help="Issue la plus probable" if outcome == result["most_likely"] else None
        )
    st.caption(
        f"Elo : {home} {result['home_elo']:.0f}, {away} {result['away_elo']:.0f}. "
        f"Niveau de la compétition : {LEVEL_NAMES[result['level']]}."
        + ("" if neutral else f" {home} joue à domicile : environ 100 points d'Elo en plus.")
    )
    for warning in result["warnings"]:
        st.warning(warning + " Sa note bouge encore beaucoup d'un match à l'autre.", icon=":material/info:")
    st.subheader("Ce qui pèse dans la prédiction")
    table = explanation_table(result, home, away)
    st.altair_chart(explanation_chart(table), use_container_width=True)
    st.dataframe(
        table,
        hide_index=True,
        column_config={column: st.column_config.NumberColumn(format="%+.1f pts") for column in table.columns[1:]},
    )
    st.caption(
        "Effet d'un groupe de variables : la prédiction moins la prédiction où ce groupe prend sa valeur d'un match "
        "moyen de l'entraînement, les autres restant fixés. Les effets ne s'additionnent pas exactement. "
        f"Modèle {result['model_version']}."
    )


def model_tab() -> None:
    card = model_card()
    test = card["test"]
    start, end = card["test_period"]
    count = thousands(query("SELECT COUNT(*) AS n FROM predictions")["n"][0])
    st.markdown(
        f"Modèle retenu : **{card['model'].lower()}**, entraîné jusqu'au {card['trained_until']}, mesuré une seule "
        f"fois sur les {count} matchs joués du {start} au {end}, jamais utilisés pour les choix. "
        f"Version du fichier : `{predictor().version}`."
    )
    st.dataframe(
        pd.DataFrame(
            {
                "Modèle": [card["model"], "Elo seul", "Fréquences historiques"],
                "Log loss": [test[name]["log_loss"] for name in (card["model"], "Elo seul", "Fréquences")],
                "Issues trouvées": [100 * test[name]["accuracy"] for name in (card["model"], "Elo seul", "Fréquences")],
            }
        ),
        hide_index=True,
        column_config={
            "Log loss": st.column_config.NumberColumn(format="%.3f", help="Plus bas = meilleur (critère de choix)."),
            "Issues trouvées": st.column_config.NumberColumn(format="%.1f %%"),
        },
    )
    gain = card["test_versus_elo"]
    st.caption(
        f"Écart de log loss avec l'Elo seul : {gain['difference']:+.4f}, intervalle de confiance à 95 % "
        f"[{gain['low']:+.4f} ; {gain['high']:+.4f}] (bootstrap apparié) : le gain est faible mais sûr."
    )
    queries = database.read_queries()
    left, right = st.columns(2)
    with left:
        st.subheader("Par type de compétition")
        st.dataframe(query(queries["precision_du_modele_par_competition"]), hide_index=True)
    with right:
        st.subheader("Plus grandes surprises")
        st.dataframe(query(queries["plus_grandes_surprises"]), hide_index=True)
    st.caption("Ces deux tableaux sont deux requêtes de sql/requetes.sql, exécutées sur la base SQLite.")


def main() -> None:
    st.set_page_config(page_title="Football international", layout="wide")
    st.title("Football international")
    count = thousands(int(query("SELECT COUNT(*) AS n FROM matches")["n"][0]))
    st.caption(f"{count} matchs internationaux depuis 1872 : bilans, Elo, comparaison et prédiction.")
    if not database.DATABASE.is_file():
        st.error(
            f"Base introuvable : {database.DATABASE}. Construisez-la avec `python -m football_ml.database`, "
            "ou lancez tout le projet avec `docker compose up --build`."
        )
        st.stop()
    table = teams()
    team, compare, predict, model = st.tabs(["Une équipe", "Comparer", "Prédire un match", "Le modèle"])
    with team:
        team_tab(table)
    with compare:
        compare_tab(table)
    with predict:
        prediction_tab(predictor())
    with model:
        model_tab()


main()

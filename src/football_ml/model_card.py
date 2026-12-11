"""Model card of the saved model (Mitchell et al., 2019, "Model Cards for Model Reporting").

The pipeline writes it next to the model, in `models/MODEL_CARD.md`, from the card `model.json`, the report by slice
and the model itself: every figure of the card is computed, none is typed by hand. The sections follow the paper:
model details, intended use, factors, metrics, evaluation data, training data, quantitative analyses, ethical
considerations, caveats and recommendations.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from football_ml import features, prediction
from football_ml.report import FIGURES

FILE_NAME = "MODEL_CARD.md"
METRIC_NAMES = {"log_loss": "Log loss", "rps": "RPS", "brier": "Brier", "accuracy": "Issues trouvées"}


def number(value: float, digits: int = 3, sign: bool = False) -> str:
    """French decimal comma and a true minus sign."""
    return f"{value:{'+' if sign else ''}.{digits}f}".replace(".", ",").replace("-", chr(0x2212))


def percent(value: float, digits: int = 1) -> str:
    return f"{number(100 * value, digits)} %"


def thousands(value: int) -> str:
    return f"{int(value):,}".replace(",", chr(0x202F))  # narrow no-break space, the French thousands separator


def interval(low: float, high: float, digits: int = 4) -> str:
    return f"[{number(low, digits, sign=True)} ; {number(high, digits, sign=True)}]"


def coefficients(model) -> pd.DataFrame | None:
    """Coefficients of a linear model by variable (standardised) and outcome (columns H, D, A); None for a model
    without coefficients, such as a forest."""
    estimator = model[-1]
    if not hasattr(estimator, "coef_"):
        return None
    names = model[:-1].get_feature_names_out()
    return pd.DataFrame(estimator.coef_.T, index=names, columns=estimator.classes_)[["H", "D", "A"]]


@dataclass
class Neutral:
    """Matches on neutral ground of the training period, seen from the team named first."""

    matches: int
    first_wins: float
    second_wins: float
    elo_gap: float
    points: float
    expected: float

    @classmethod
    def of(cls, rows: pd.DataFrame) -> "Neutral":
        neutral = rows[rows["neutral"] == 1]
        wins, draws = (neutral["result"] == "H").mean(), (neutral["result"] == "D").mean()
        return cls(
            matches=len(neutral),
            first_wins=float(wins),
            second_wins=float((neutral["result"] == "A").mean()),
            elo_gap=float(neutral["elo_diff"].mean()),
            points=float(wins + draws / 2),
            expected=float(neutral["elo_expected"].mean()),
        )


def _slice_rows(slices: pd.DataFrame) -> str:
    lines = [
        "| Découpage | Groupe | Matchs | Log loss | Écart avec l'Elo seul | Intervalle à 95 % |",
        "|---|---|---:|---:|---:|---|",
    ]
    for row in slices.itertuples(index=False):
        lines.append(
            f"| {row.slice} | {row.group} | {thousands(row.matches)} | {number(row.log_loss)} | "
            f"{number(row.difference, 4, sign=True)} | {interval(row.difference_low, row.difference_high)} |"
        )
    return "\n".join(lines)


def _test_rows(card: dict) -> str:
    names = [card["model"], "Elo seul", "Fréquences"]
    lines = ["| Modèle | " + " | ".join(METRIC_NAMES.values()) + " |", "|---|" + "---:|" * len(METRIC_NAMES)]
    for name in names:
        scores = card["test"][name]
        cells = [percent(scores[key]) if key == "accuracy" else number(scores[key]) for key in METRIC_NAMES]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _setting(value) -> str:
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return f"`{value}`"
    return str(value) if isinstance(value, int) else number(value, 2)


def _form_limit(weights: pd.DataFrame) -> str:
    """Caveat on the recent form, read from the coefficients of a linear model."""
    home, away = weights.loc["home_win_rate", "H"], weights.loc["away_win_rate", "H"]
    conceded = weights.loc["away_goals_against", "H"]
    return f"""- **Forme récente lue à l'envers.** À Elo égal, une série de victoires fait baisser un peu les chances de
  gagner. Coefficients sur la victoire de l'équipe qui reçoit (variables standardisées) : sa part de victoires
  {number(home, 3, sign=True)}, la part de victoires de l'autre {number(away, 3, sign=True)}. L'explication la plus
  probable est un retour à la moyenne : ces victoires ont déjà fait monter l'Elo. Il ne faut pas lire ces
  coefficients comme des causes. Les buts encaissés, eux, jouent dans le sens attendu : quand l'autre équipe encaisse
  plus, la victoire de l'équipe qui reçoit a un coefficient de {number(conceded, 3, sign=True)}.
"""


def render(
    card: dict,
    version: str,
    slices: pd.DataFrame,
    importance: pd.DataFrame,
    weights: pd.DataFrame | None,
    training: pd.DataFrame,
    test_proba: np.ndarray,
    test_outcomes: pd.Series,
) -> str:
    """The model card in Markdown.

    `training` holds the training rows of the final model, with their outcome; `test_proba` the probabilities of the
    test matches (H, D, A) and `test_outcomes` their outcome.
    """
    model, test = card["model"], card["test"][card["model"]]
    start, end = card["test_period"]
    overall = slices.iloc[0]
    by_group = slices.set_index(["slice", "group"])
    provisional = by_group.loc[("Expérience", "Au moins une équipe provisoire")]
    established = by_group.loc[("Expérience", "Deux équipes établies")]
    worse = slices[(slices["slice"] != "Ensemble") & (slices["difference"] > 0)]
    neutral = Neutral.of(training)
    gate, calibration, versus = card["quality_gate"], card["calibration_check"], card["test_versus_elo"]
    top = importance.index[0]
    figures = "../reports/figures"
    draws_called = int((test_proba.argmax(axis=1) == 1).sum())
    draws_played = float((test_outcomes == "D").mean())
    weak = [
        f"{row.group} ({thousands(row.matches)} matchs, {number(row.difference, 4, sign=True)})"
        for row in worse.itertuples()
    ]
    if not weak:
        worse_text = "Le modèle fait au moins aussi bien que l'Elo seul sur chaque sous-groupe."
    elif (worse["difference_low"] < 0).all():
        worse_text = (
            f"Le modèle fait un peu moins bien que l'Elo seul sur {', '.join(weak)}. Aucun de ces écarts n'est sûr :"
            " tous leurs intervalles contiennent zéro."
        )
    else:
        worse_text = f"Le modèle fait moins bien que l'Elo seul sur {', '.join(weak)} : à surveiller."
    form = "" if weights is None else _form_limit(weights)
    settings = ", ".join(f"`{name}` = {_setting(value)}" for name, value in card["params"].items())
    return f"""# Fiche du modèle

Générée par le pipeline (`python -m football_ml.pipeline`, ou `python -m football_ml.report` sans la recherche
d'hyperparamètres) à partir de `model.json`, du rapport par sous-groupe et du modèle lui-même. Ne pas la modifier à
la main : un test vérifie qu'elle correspond au modèle enregistré. Plan de Mitchell et al. (2019), *Model Cards for
Model Reporting*.

## Détails du modèle

- **Type** : {model.lower()} (scikit-learn {card["versions"]["scikit-learn"]}), réglages : {settings}.
- **Version** : `{version}`, empreinte SHA-256 de `model.skops`. L'API la renvoie dans chaque prédiction et dans
  `GET /model`.
- **Entraînement** : matchs de {card["training_start"]} au {card["trained_until"]} ; forme récente sur les
  {card["window"]} derniers matchs de chaque équipe.
- **Calibration** : non retenue. Sur la validation, elle change la log loss de
  {number(calibration["difference"], 4, sign=True)}, intervalle {interval(calibration["low"], calibration["high"])} :
  un gain qui n'est pas sûr.
- **Données** : *International Football Results* (Mart Jürisoo, CC0), commit `{card["data"]["commit"]}`, empreintes
  vérifiées au chargement (ADR 0001).
- **Choix** : log loss sur une validation chronologique (ADR 0003, ADR 0004). Le choix est expliqué dans le notebook
  `04_machine_learning.ipynb`.

## Usage prévu

- **Usage principal** : les probabilités de victoire à domicile, de nul et de victoire à l'extérieur d'un match
  international masculin à venir, avec l'état des équipes au lendemain du dernier match connu.
- **Utilisateurs** : analystes et curieux, par l'API, le tableau de bord ou le code.
- **Hors champ** :
  - les paris d'argent : le modèle n'a pas été comparé aux cotes des bookmakers ;
  - le football féminin et le football de clubs, absents des données ;
  - un match lointain : l'état des équipes est figé au dernier match connu ;
  - le score exact, ou le vainqueur d'une séance de tirs au but.

## Facteurs

Les facteurs qui peuvent changer la qualité des prédictions, mesurés plus bas :

- **Expérience** : le World Football Elo tient pour provisoire la note d'une équipe de moins de
  {features.PROVISIONAL_MATCHES} matchs ;
- **Confédération**, déduite des compétitions continentales jouées avant le test ;
- **Type de compétition** : tournoi, qualifications ou amical ;
- **Année** : plus on s'éloigne de la fin de l'entraînement, plus les équipes ont changé ;
- **Terrain** : à domicile ou neutre (voir les limites).

## Mesures

- **Log loss**, le critère de choix (ADR 0004) : elle punit une probabilité trop sûre d'elle et tient compte des
  trois issues, match nul compris.
- **RPS** et **Brier**, en contrôle ; **part d'issues trouvées**, pour la lecture.
- **Variation** : intervalle de confiance à 95 % par bootstrap apparié sur les matchs, les deux modèles étant
  évalués sur les mêmes tirages.
- **Barrière de qualité** : le pipeline n'enregistre le modèle que s'il bat l'Elo seul sur la validation, avec une
  borne haute sous zéro. Résultat : {number(gate["difference"], 4, sign=True)},
  intervalle {interval(gate["low"], gate["high"])}.

## Données d'évaluation

Les {thousands(overall["matches"])} matchs joués du {start} au {end}. Ce jeu de test a été mesuré une seule fois,
après tous les choix, et n'a servi à aucun d'eux (ADR 0003).

## Données d'entraînement

Les {thousands(len(training))} matchs de {card["training_start"]} au {card["trained_until"]}. Les variables (Elo,
forme, buts, expérience) sont calculées sur tout l'historique depuis 1872, avec les seuls matchs antérieurs (ADR 0005).

## Analyses quantitatives

Sur le test :

{_test_rows(card)}

Écart de log loss avec l'Elo seul : {number(versus["difference"], 4, sign=True)}, intervalle
{interval(versus["low"], versus["high"])}. Le gain est faible mais sûr. Le groupe de variables le plus utile est
« {top} » (importance par permutation sur la validation).

Par sous-groupe :

{_slice_rows(slices)}

{worse_text}

Figures : [matrice de confusion]({figures}/{FIGURES["confusion"]}),
[calibration]({figures}/{FIGURES["reliability"]}), [sous-groupes]({figures}/{FIGURES["slices"]}),
[variables influentes]({figures}/{FIGURES["importance"]}).

## Considérations éthiques

- Les données sont publiques (CC0) et ne contiennent aucune donnée personnelle sensible : des résultats de matchs et
  les noms des buteurs, publics.
- Les petites sélections sont moins bien servies. Quand une équipe a moins de {features.PROVISIONAL_MATCHES} matchs,
  la log loss vaut {number(provisional["log_loss"])}, contre {number(established["log_loss"])} pour deux équipes
  établies (sur {thousands(provisional["matches"])} matchs seulement). L'API et le tableau de bord le signalent.
- Une probabilité n'est pas une certitude : un usage pour parier engage celui qui parie.

## Limites et recommandations

{form}- **Terrain neutre.** Sur les {thousands(neutral.matches)} matchs neutres de l'entraînement, l'équipe nommée en
  premier gagne {percent(neutral.first_wins)} des matchs, contre {percent(neutral.second_wins)} pour l'autre.
  L'essentiel vient de l'Elo, car elle est en moyenne plus forte de {number(neutral.elo_gap, 0)} points. Mais elle
  obtient {percent(neutral.points)} des points, quand l'Elo en prévoit {percent(neutral.expected)}, et le modèle a
  appris ce surplus. Pour un match à venir, l'ordre saisi est arbitraire : l'API fait la moyenne des deux ordres
  (ADR 0007).
- **Pas de calibration** : voir la [courbe de calibration]({figures}/{FIGURES["reliability"]}) avant d'utiliser une
  probabilité comme une fréquence.
- **Matchs nuls presque jamais annoncés** : le nul est l'issue la plus probable pour {draws_called} matchs du test
  sur {thousands(len(test_outcomes))}, alors que {percent(draws_played)} des matchs finissent nuls. Le modèle donne
  bien une probabilité au nul, mais il ne le désigne presque jamais. D'où un rappel moyen de
  {percent(test["recall_macro"])} sur les trois issues, malgré {percent(test["accuracy"])} d'issues trouvées.
- **Vieillissement** : au-delà de {prediction.STALE_AFTER_DAYS} jours sans nouveaux matchs, `GET /health` signale des
  données anciennes. Il faut alors mettre à jour les données (ADR 0001) et relancer le pipeline.
"""

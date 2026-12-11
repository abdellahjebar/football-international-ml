"""Figures of the analysis, in one shared style. `make_figures` writes them all to reports/figures.

Colours come from a palette checked for colour-vision deficiencies (the first three categorical slots pass on
every pair). Two of them have low contrast on white, so values are written on the marks.
"""

import functools
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure

from football_ml import analysis
from football_ml.cleaning import AWAY_WIN, COMPETITIONS, DRAW, HOME_WIN

FIGURES_DIR = Path(__file__).resolve().parents[2] / "reports" / "figures"

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
RED, NEUTRAL_GREY = "#ec4647", "#efefef"
TEXT, TEXT_SECONDARY, GRID, CONTEXT = "#191919", "#666666", "#e6e6e6", "#b3b3b3"

OUTCOME_COLOURS = {HOME_WIN: BLUE, DRAW: ORANGE, AWAY_WIN: AQUA}
OUTCOME_LABELS = {HOME_WIN: "Victoire à domicile", DRAW: "Match nul", AWAY_WIN: "Victoire à l'extérieur"}
COMPETITION_LABELS = {"friendly": "Amicaux", "qualification": "Qualifications", "tournament": "Tournois"}
VARIABLE_LABELS = {
    "home_score": "Buts de l'équipe qui reçoit",
    "away_score": "Buts de l'équipe qui se déplace",
    "total_goals": "Total de buts",
    "goal_diff": "Écart de buts",
    "year": "Année",
    "neutral": "Terrain neutre",
}
# Pairs linked by construction: total_goals and goal_diff are computed from the two scores.
SCORES = ("home_score", "away_score", "total_goals", "goal_diff")
MECHANICAL = {frozenset(pair) for pair in ((a, b) for a in SCORES for b in SCORES if a != b)} - {
    frozenset(("home_score", "away_score"))
}

STYLE = {
    "figure.dpi": 100,
    "font.size": 10,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.labelcolor": TEXT_SECONDARY,
    "axes.edgecolor": CONTEXT,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.axisbelow": True,
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "xtick.color": TEXT_SECONDARY,
    "ytick.color": TEXT_SECONDARY,
    "text.color": TEXT,
    "legend.frameon": False,
    "lines.linewidth": 2,
}


def percent(value: float) -> str:
    """French percentage, with a space before the sign."""
    return f"{value * 100:.0f} %"


def styled(draw):
    """Draws the figure in the shared style, without changing matplotlib's global settings."""

    @functools.wraps(draw)
    def wrapper(*args, **kwargs):
        with mpl.rc_context(STYLE):
            return draw(*args, **kwargs)

    return wrapper


def _figure(width: float = 9, height: float = 4.5) -> tuple[Figure, plt.Axes]:
    return plt.subplots(figsize=(width, height), layout="constrained")


@styled
def matches_per_year(years: pd.DataFrame, last_complete_year: int) -> Figure:
    """Number of matches per year; the years still in progress are hollow points on a dashed line."""
    figure, axes = _figure()
    complete = years.loc[:last_complete_year, "matches"]
    axes.plot(complete.index, complete, color=BLUE)
    partial = years.loc[last_complete_year:, "matches"]
    axes.plot(partial.index, partial, color=BLUE, linestyle=(0, (2, 2)))
    axes.plot(partial.index[1:], partial.iloc[1:], "o", markersize=8, markerfacecolor="white", color=BLUE)
    events = (
        (1916, "Guerre 1914-1918", (0, 40), "center"),
        (1942, "Guerre 1939-1945", (0, 70), "center"),
        (2020, "Covid-19", (-30, -30), "right"),
    )
    for year, label, offset, align in events:
        axes.annotate(
            label,
            (year, years.loc[year, "matches"]),
            xytext=offset,
            textcoords="offset points",
            ha=align,
            va="center",
            color=TEXT_SECONDARY,
            arrowprops={"arrowstyle": "-", "color": CONTEXT, "shrinkA": 2, "shrinkB": 2},
        )
    axes.text(
        0.01,
        0.97,
        f"Point creux : {years.index.max()}, année en cours",
        transform=axes.transAxes,
        color=TEXT_SECONDARY,
        va="top",
    )
    axes.set_title("Matchs internationaux par année")
    axes.set_ylabel("Matchs")
    axes.grid(axis="x", visible=False)
    axes.set_ylim(bottom=0)
    return figure


@styled
def outcomes_by_venue(results: pd.DataFrame) -> Figure:
    """Share of each outcome at home and on neutral ground, for all matches and for each type of competition."""
    rows = [("Tous les matchs", results)] + [
        (COMPETITION_LABELS[kind], results[results["competition"] == kind]) for kind in COMPETITIONS
    ]
    labels, shares = [], []
    for name, subset in rows:
        venue = analysis.outcome_shares(subset, "neutral")
        for neutral, venue_label in ((False, "à domicile"), (True, "sur terrain neutre")):
            labels.append(f"{name}, {venue_label}")
            shares.append(venue.loc[neutral])
    shares = pd.DataFrame(shares, index=labels)

    figure, axes = _figure(9, 5)
    positions = np.arange(len(shares))[::-1] + np.repeat(np.arange(len(rows))[::-1] * 0.6, 2)
    left = np.zeros(len(shares))
    for outcome, colour in OUTCOME_COLOURS.items():
        widths = shares[outcome].to_numpy()
        axes.barh(
            positions,
            widths,
            left=left,
            height=0.8,
            color=colour,
            edgecolor="white",
            linewidth=2,
            label=OUTCOME_LABELS[outcome],
        )
        for y, x, width in zip(positions, left, widths, strict=True):
            ink = "white" if colour == BLUE else TEXT
            axes.text(x + width / 2, y, percent(width), ha="center", va="center", color=ink, fontweight="bold")
        left += widths
    axes.set_yticks(positions, shares.index)
    axes.set_xlim(0, 1)
    axes.set_xticks([])
    axes.grid(visible=False)
    axes.spines[:].set_visible(False)
    axes.tick_params(left=False)
    axes.set_title("Issue des matchs selon le terrain")
    axes.legend(loc="upper center", bbox_to_anchor=(0.5, 0), ncols=3, handlelength=1)
    return figure


@styled
def top_scoring_teams(records: pd.DataFrame, count: int = 15) -> Figure:
    """The teams that scored the most goals since 1872."""
    top = records.nlargest(count, "goals_for").iloc[::-1]
    figure, axes = _figure(9, 5)
    bars = axes.barh(top.index, top["goals_for"], height=0.7, color=BLUE)
    axes.bar_label(
        bars, labels=[f"{value:,}".replace(",", " ") for value in top["goals_for"]], padding=4, color=TEXT_SECONDARY
    )
    axes.set_title(f"Les {count} équipes qui ont marqué le plus de buts")
    axes.set_xlabel("Buts marqués depuis 1872")
    axes.grid(axis="y", visible=False)
    axes.tick_params(left=False)
    return figure


@styled
def goals_per_year(years: pd.DataFrame) -> Figure:
    """Mean goals per match each year, and its rolling mean over ten years."""
    figure, axes = _figure()
    axes.plot(years.index, years["mean_goals"], color=CONTEXT, linewidth=1, label="Moyenne de l'année")
    axes.plot(years.index, years["rolling_mean_goals"], color=BLUE, label="Moyenne sur 10 ans")
    axes.set_title("Buts par match au fil des années")
    axes.set_ylabel("Buts par match")
    axes.set_ylim(bottom=0)
    axes.grid(axis="x", visible=False)
    axes.legend(loc="upper right")
    return figure


FEATURE_LABELS = {
    "home_elo": "Elo de l'équipe qui reçoit",
    "away_elo": "Elo de l'équipe qui se déplace",
    "elo_diff": "Écart d'Elo",
    "elo_expected": "Résultat attendu selon l'Elo",
    "home_win_rate": "Victoires récentes (reçoit)",
    "away_win_rate": "Victoires récentes (se déplace)",
    "home_goals_for": "Buts marqués récents (reçoit)",
    "home_goals_against": "Buts encaissés récents (reçoit)",
    "away_goals_for": "Buts marqués récents (se déplace)",
    "away_goals_against": "Buts encaissés récents (se déplace)",
    "home_matches": "Matchs joués (reçoit)",
    "away_matches": "Matchs joués (se déplace)",
    "neutral": "Terrain neutre",
    "outcome_points": "Issue du match (1, ½, 0)",
}
# The Elo gap and the expected result are computed from the two ratings (and the venue).
FEATURE_MECHANICAL = {
    frozenset(pair)
    for pair in (
        ("elo_diff", "home_elo"),
        ("elo_diff", "away_elo"),
        ("elo_expected", "elo_diff"),
        ("elo_expected", "home_elo"),
        ("elo_expected", "away_elo"),
        ("elo_expected", "neutral"),
    )
}


def _correlation_heatmap(
    frame: pd.DataFrame, labels: dict[str, str], mechanical: set, title: str, note: str, size: tuple[float, float]
) -> Figure:
    """Lower triangle of Spearman correlations; pairs linked by construction are hatched."""
    variables = list(labels)
    corr = frame[variables].astype(float).corr(method="spearman")
    # Lower triangle without the diagonal: rows from the second variable, columns up to the last but one.
    rows, columns = variables[1:], variables[:-1]
    corr = corr.loc[rows, columns]
    hidden = np.array([[i < j for j in range(len(columns))] for i in range(len(rows))])
    linked = np.array([[frozenset((a, b)) in mechanical for b in columns] for a in rows])
    colours = LinearSegmentedColormap.from_list("diverging", [BLUE, NEUTRAL_GREY, RED])
    fontsize = 10 if len(variables) <= 8 else 8

    figure, axes = _figure(*size)
    image = axes.imshow(np.ma.masked_where(hidden | linked, corr), cmap=colours, vmin=-1, vmax=1)
    for i, j in zip(*np.nonzero(~hidden), strict=True):
        value = f"{corr.iloc[i, j]:.2f}".replace(".", ",")
        if linked[i, j]:
            axes.add_patch(
                plt.Rectangle((j - 0.5, i - 0.5), 1, 1, facecolor="white", edgecolor=CONTEXT, hatch="///", linewidth=0)
            )
            axes.text(
                j,
                i,
                value,
                ha="center",
                va="center",
                color=TEXT_SECONDARY,
                fontsize=fontsize,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 2},
            )
        else:
            axes.text(j, i, value, ha="center", va="center", color=TEXT, fontsize=fontsize)
    axes.set_xticks(range(len(columns)), [labels[column] for column in columns], rotation=35, ha="right")
    axes.set_yticks(range(len(rows)), [labels[row] for row in rows])
    axes.grid(visible=False)
    axes.spines[:].set_visible(False)
    axes.tick_params(left=False, bottom=False)
    figure.colorbar(image, ax=axes, shrink=0.7, label="Corrélation de Spearman")
    axes.set_title(title)
    figure.text(0.01, 0, note, color=TEXT_SECONDARY, fontsize=9, va="top")
    return figure


@styled
def correlation_matrix(results: pd.DataFrame) -> Figure:
    """Spearman correlations between match variables; pairs linked by construction are hatched."""
    return _correlation_heatmap(
        results,
        VARIABLE_LABELS,
        MECHANICAL,
        "Corrélations entre les variables d'un match",
        "Cases hachurées : variables liées par construction (le total et l'écart sont calculés à partir des scores).",
        (8, 6),
    )


@styled
def feature_correlation(data: pd.DataFrame) -> Figure:
    """Spearman correlations between the pre-match variables and with the outcome of the match."""
    frame = data.assign(outcome_points=data["result"].map({HOME_WIN: 1.0, DRAW: 0.5, AWAY_WIN: 0.0}))
    return _correlation_heatmap(
        frame,
        FEATURE_LABELS,
        FEATURE_MECHANICAL,
        "Corrélations entre les variables du modèle et avec l'issue",
        "Cases hachurées : variables calculées à partir des deux Elo. Dernière ligne : lien avec l'issue du match.",
        (11, 9),
    )


@styled
def outcomes_by_elo(data: pd.DataFrame, bins: int = 10) -> Figure:
    """Share of each outcome by decile of the result expected from the Elo."""
    deciles = pd.qcut(data["elo_expected"], bins)
    shares = analysis.outcome_shares(data.assign(decile=deciles), "decile")
    centres = data.groupby(deciles, observed=True)["elo_expected"].mean()
    figure, axes = _figure()
    for outcome, colour in OUTCOME_COLOURS.items():
        axes.plot(centres, shares[outcome], color=colour, marker="o", markersize=8, label=OUTCOME_LABELS[outcome])
        axes.annotate(
            percent(shares[outcome].iloc[-1]),
            (centres.iloc[-1], shares[outcome].iloc[-1]),
            xytext=(8, 0),
            textcoords="offset points",
            va="center",
            color=TEXT_SECONDARY,
        )
    axes.set_xlim(0, 1)
    axes.set_ylim(0, 1)
    axes.xaxis.set_major_formatter(lambda value, _: percent(value))
    axes.yaxis.set_major_formatter(lambda value, _: percent(value))
    axes.set_xlabel("Résultat attendu de l'équipe qui reçoit selon l'Elo (par décile)")
    axes.set_ylabel("Part des matchs")
    axes.set_title("Issue des matchs selon l'Elo")
    axes.legend(loc="upper center", ncols=3)
    return figure


@styled
def confusion_matrices(confusions: dict[str, pd.DataFrame]) -> Figure:
    """Confusion matrices side by side, coloured by the share of each real outcome (the recall)."""
    figure, all_axes = plt.subplots(1, len(confusions), figsize=(4 * len(confusions), 4), layout="constrained")
    blues = LinearSegmentedColormap.from_list("sequential", ["#ffffff", BLUE])
    labels = [OUTCOME_LABELS[outcome].replace(" à ", "\nà ") for outcome in confusions[next(iter(confusions))].index]
    for axes, (name, matrix) in zip(np.atleast_1d(all_axes), confusions.items(), strict=True):
        shares = matrix.div(matrix.sum(axis=1), axis=0)
        axes.imshow(shares, cmap=blues, vmin=0, vmax=1)
        for i, j in np.ndindex(matrix.shape):
            ink = "white" if shares.iloc[i, j] > 0.75 else TEXT
            axes.text(j, i, f"{matrix.iloc[i, j]}\n{percent(shares.iloc[i, j])}", ha="center", va="center", color=ink)
        axes.set_xticks(range(len(labels)), labels, fontsize=8)
        axes.set_yticks(range(len(labels)), labels, fontsize=8)
        axes.set_xlabel("Prédit")
        axes.set_ylabel("Réel")
        axes.grid(visible=False)
        axes.spines[:].set_visible(False)
        axes.tick_params(left=False, bottom=False)
        axes.set_title(name, fontsize=11)
    return figure


@styled
def reliability(y_true, proba: np.ndarray, bins: int = 10) -> Figure:
    """Calibration curve of each outcome: observed frequency against predicted probability, by decile."""
    figure, axes = _figure(6.5, 6)
    axes.plot([0, 1], [0, 1], color=CONTEXT, linewidth=1, linestyle=(0, (4, 3)), label="Calibration parfaite")
    for column, (outcome, colour) in enumerate(OUTCOME_COLOURS.items()):
        frame = pd.DataFrame({"proba": proba[:, column], "observed": np.asarray(y_true) == outcome})
        groups = frame.groupby(pd.qcut(frame["proba"], bins, duplicates="drop"), observed=True).mean()
        axes.plot(
            groups["proba"], groups["observed"], color=colour, marker="o", markersize=8, label=OUTCOME_LABELS[outcome]
        )
    axes.set_xlim(0, 1)
    axes.set_ylim(0, 1)
    axes.set_aspect("equal")
    axes.xaxis.set_major_formatter(lambda value, _: percent(value))
    axes.yaxis.set_major_formatter(lambda value, _: percent(value))
    axes.set_xlabel("Probabilité prédite (par décile)")
    axes.set_ylabel("Fréquence observée")
    axes.set_title("Calibration des probabilités")
    axes.legend(loc="upper left")
    return figure


def _decimal(value: float, digits: int = 3, sign: bool = False) -> str:
    return f"{value:{'+' if sign else ''}.{digits}f}".replace(".", ",").replace("-", chr(0x2212))  # true minus sign


@styled
def slices(table: pd.DataFrame) -> Figure:
    """Log loss of the model by slice of the test set (left) and difference with the Elo alone (right), with their
    95 % intervals. Below zero on the right, the model does better than the Elo alone on that slice."""
    rows = table.iloc[::-1].reset_index(drop=True)
    labels = [f"{group}  ({count})" for group, count in zip(rows["group"], rows["matches"], strict=True)]
    positions = np.arange(len(rows))
    figure, (left, right) = plt.subplots(
        1, 2, figsize=(11, 0.42 * len(rows) + 1.6), sharey=True, layout="constrained", width_ratios=(1, 1.15)
    )
    panels = (
        (left, "log_loss", "Log loss du modèle (plus bas = meilleur)", False),
        (right, "difference", "Écart avec l'Elo seul (sous 0 = le modèle fait mieux)", True),
    )
    for axes, column, title, signed in panels:
        low, high = rows[f"{column}_low"], rows[f"{column}_high"]
        axes.hlines(positions, low, high, color=BLUE, linewidth=2)
        axes.plot(rows[column], positions, "o", color=BLUE, markersize=8, markeredgecolor="white", markeredgewidth=2)
        for position, value, top in zip(positions, rows[column], high, strict=True):
            axes.annotate(
                _decimal(value, sign=signed),
                (top, position),
                xytext=(6, 0),
                textcoords="offset points",
                va="center",
                fontsize=8,
                color=TEXT_SECONDARY,
            )
        axes.set_title(title, fontsize=10)
        axes.grid(axis="y", visible=False)
        axes.xaxis.set_major_formatter(lambda value, _, s=signed: _decimal(value, 2, s))
        axes.margins(x=0.15)
    right.axvline(0, color=TEXT_SECONDARY, linewidth=1)
    # A thin rule and a heading above each slice, from the bottom (the table is drawn upside down).
    for name, block in rows.groupby("slice", sort=False):
        top = block.index.max()
        left.annotate(
            name.upper(),
            (0, top + 0.5),
            xycoords=("axes fraction", "data"),
            xytext=(-6, 0),
            textcoords="offset points",
            ha="right",
            va="center",
            fontsize=8,
            fontweight="bold",
            color=TEXT_SECONDARY,
            annotation_clip=False,
        )
        if top < len(rows) - 1:
            for axes in (left, right):
                axes.axhline(top + 0.5, color=GRID, linewidth=0.8)
    left.set_yticks(positions, labels)
    left.set_ylim(-0.6, len(rows) - 0.4 + 0.5)
    figure.suptitle("Qualité du modèle sur le test (2025-2026), par sous-groupe", x=0.01, ha="left", fontweight="bold")
    return figure


@styled
def importance(table: pd.DataFrame) -> Figure:
    """Increase of the log loss when a group of variables is shuffled, with its spread over the repetitions."""
    rows = table.iloc[::-1]
    figure, axes = _figure(8, 0.5 * len(rows) + 1.2)
    axes.barh(rows.index, rows["importance"], color=BLUE, height=0.6, xerr=rows["std"], ecolor=TEXT_SECONDARY)
    for position, (value, spread) in enumerate(zip(rows["importance"], rows["std"], strict=True)):
        axes.annotate(
            _decimal(value, 4),
            (max(value, 0) + spread, position),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            fontsize=9,
            color=TEXT,
        )
    # Linear scale on purpose: the bars compare magnitudes, and the labels give the small values.
    axes.grid(axis="y", visible=False)
    axes.margins(x=0.12)
    axes.xaxis.set_major_formatter(lambda value, _: _decimal(value, 1))
    axes.set_xlabel("Hausse de la log loss quand le groupe de variables est mélangé")
    axes.set_title("Variables les plus influentes (validation 2023-2024)")
    return figure


def make_figures(results: pd.DataFrame, output_dir: Path = FIGURES_DIR) -> list[Path]:
    """Draws every figure of the analysis and saves it as PNG in `output_dir`."""
    output_dir.mkdir(parents=True, exist_ok=True)
    years = analysis.goals_per_year(results)
    last = results["date"].max()
    last_complete_year = last.year if (last.month, last.day) == (12, 31) else last.year - 1
    figures = {
        "matchs_par_annee": matches_per_year(years, last_complete_year),
        "issues_selon_le_terrain": outcomes_by_venue(results),
        "equipes_qui_marquent_le_plus": top_scoring_teams(analysis.team_records(results)),
        "buts_par_match": goals_per_year(years),
        "matrice_de_correlation": correlation_matrix(results),
    }
    paths = []
    for name, figure in figures.items():
        path = output_dir / f"{name}.png"
        figure.savefig(path, dpi=150, bbox_inches="tight")
        plt.close(figure)
        paths.append(path)
    return paths


if __name__ == "__main__":
    from football_ml import cleaning

    for path in make_figures(cleaning.load_clean_results()):
        print(path)

"""Descriptive statistics of the results (step 3 of the brief).

Rankings use the lower bound of a confidence interval rather than a minimum number of matches: a team with few
matches gets a wide interval, so a lucky record does not top the ranking, and no threshold is chosen by hand.
"""

from statistics import NormalDist

import numpy as np
import pandas as pd
from scipy import stats

from football_ml.cleaning import AWAY_WIN, HOME_WIN, RESULTS


def wilson_interval(successes, trials, confidence: float = 0.95) -> tuple[np.ndarray, np.ndarray]:
    """Wilson score interval of a proportion, reliable even for small samples and rates near 0 or 1."""
    successes, trials = np.asarray(successes, dtype=float), np.asarray(trials, dtype=float)
    z = NormalDist().inv_cdf(0.5 + confidence / 2)
    rate = successes / trials
    centre = (rate + z**2 / (2 * trials)) / (1 + z**2 / trials)
    margin = z / (1 + z**2 / trials) * np.sqrt(rate * (1 - rate) / trials + z**2 / (4 * trials**2))
    return centre - margin, centre + margin


def team_records(results: pd.DataFrame, confidence: float = 0.95) -> pd.DataFrame:
    """One row per team: matches, wins, draws, losses, goals, and win rate with its confidence interval."""
    home = pd.DataFrame(
        {
            "team": results["home_team"],
            "win": results["result"] == HOME_WIN,
            "loss": results["result"] == AWAY_WIN,
            "goals_for": results["home_score"],
            "goals_against": results["away_score"],
        }
    )
    away = pd.DataFrame(
        {
            "team": results["away_team"],
            "win": results["result"] == AWAY_WIN,
            "loss": results["result"] == HOME_WIN,
            "goals_for": results["away_score"],
            "goals_against": results["home_score"],
        }
    )
    appearances = pd.concat([home, away], ignore_index=True)
    appearances["draw"] = ~(appearances["win"] | appearances["loss"])
    records = appearances.groupby("team").agg(
        matches=("win", "size"),
        wins=("win", "sum"),
        draws=("draw", "sum"),
        losses=("loss", "sum"),
        goals_for=("goals_for", "sum"),
        goals_against=("goals_against", "sum"),
    )
    records["win_rate"] = records["wins"] / records["matches"]
    records["win_rate_low"], records["win_rate_high"] = wilson_interval(records["wins"], records["matches"], confidence)
    return records


def outcome_shares(results: pd.DataFrame, by: str | list[str]) -> pd.DataFrame:
    """Share of home wins, draws and away wins for each group, in the order H, D, A."""
    shares = pd.crosstab([results[column] for column in np.atleast_1d(by)], results["result"], normalize="index")
    return shares.reindex(columns=list(RESULTS), fill_value=0.0)


def association(results: pd.DataFrame, column: str) -> dict[str, float]:
    """Chi-squared test of independence between `column` and the outcome, with Cramér's V as effect size.

    With tens of thousands of matches, a tiny difference is already significant: Cramér's V says whether it
    is large (0 means no association, 1 a perfect one).
    """
    table = pd.crosstab(results[column], results["result"])
    # Without the continuity correction (applied by default to 2x2 tables): Cramér's V is defined on the raw statistic.
    chi2, p_value, dof, _ = stats.chi2_contingency(table, correction=False)
    cramers_v = float(np.sqrt(chi2 / (table.to_numpy().sum() * (min(table.shape) - 1))))
    return {"chi2": float(chi2), "p_value": float(p_value), "dof": int(dof), "cramers_v": cramers_v}


def mean_goals_by(results: pd.DataFrame, column: str, confidence: float = 0.95) -> pd.DataFrame:
    """Mean goals per match for each group, with a t confidence interval, sorted by its lower bound.

    Groups with a single match have no interval and are left out.
    """
    groups = results.groupby(column)["total_goals"].agg(matches="size", mean="mean", std="std")
    groups = groups[groups["matches"] >= 2]
    margin = stats.t.ppf(0.5 + confidence / 2, groups["matches"] - 1) * groups["std"] / np.sqrt(groups["matches"])
    # A number of goals cannot be negative: the lower bound of tiny groups is clipped at zero.
    groups["low"], groups["high"] = (groups["mean"] - margin).clip(lower=0), groups["mean"] + margin
    return groups.drop(columns="std").sort_values("low", ascending=False)


def goals_per_year(results: pd.DataFrame, window: int = 10) -> pd.DataFrame:
    """Matches and mean goals per year, with a centred rolling mean over `window` years weighted by matches."""
    years = results.groupby("year")["total_goals"].agg(matches="size", goals="sum")
    years = years.reindex(range(years.index.min(), years.index.max() + 1), fill_value=0)
    years["mean_goals"] = years["goals"] / years["matches"].replace(0, np.nan)
    rolling = years[["goals", "matches"]].rolling(window, center=True, min_periods=1).sum()
    years["rolling_mean_goals"] = rolling["goals"] / rolling["matches"]
    return years.drop(columns="goals")

"""Pre-match variables of each match, computed from earlier dates only (ADR 0005).

The matches are read in date order. For each date, the variables of every match are computed from the state of the
teams before that date, then the state is updated with the results of the day. A match therefore never sees its own
score, nor a match played the same day or later.

Elo follows the public formula of the World Football Elo Ratings: the weight of a match depends on its competition,
the goal difference raises it, the team playing at home gets 100 points, and a match decided on penalties counts as
a draw (the results record the score before the shootout).
"""

from collections import defaultdict, deque
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

INITIAL_RATING = 1500.0
HOME_ADVANTAGE = 100.0
DEFAULT_WINDOW = 10
# Below this many matches, the World Football Elo Ratings call a rating provisional.
PROVISIONAL_MATCHES = 30

# Competition levels and their Elo weight.
WORLD_CUP, CONTINENTAL, QUALIFIER, TOURNAMENT, FRIENDLY = (
    "world_cup",
    "continental",
    "qualifier",
    "tournament",
    "friendly",
)
LEVEL_WEIGHTS = {WORLD_CUP: 60, CONTINENTAL: 50, QUALIFIER: 40, TOURNAMENT: 30, FRIENDLY: 20}
WORLD_CUP_TOURNAMENTS = {"FIFA World Cup", "Olympic Games"}
CONTINENTAL_TOURNAMENTS = {
    "UEFA Euro",
    "Copa América",
    "African Cup of Nations",
    "AFC Asian Cup",
    "Gold Cup",
    "CONCACAF Championship",
    "Oceania Nations Cup",
    "Confederations Cup",
}
# The source does not rank the Nations Leagues: they are official matches, weighted like qualifiers (ADR 0005).
QUALIFIER_TOURNAMENTS = {"UEFA Nations League", "CONCACAF Nations League"}

TEAM_VARIABLES = ("elo", "matches", "win_rate", "draw_rate", "loss_rate", "goals_for", "goals_against")


def competition_level(tournament: str) -> str:
    """Level of a competition, which sets the weight of its matches in the Elo."""
    if tournament in WORLD_CUP_TOURNAMENTS:
        return WORLD_CUP
    if tournament in CONTINENTAL_TOURNAMENTS:
        return CONTINENTAL
    if tournament in QUALIFIER_TOURNAMENTS or tournament.endswith("qualification"):
        return QUALIFIER
    if tournament == "Friendly":
        return FRIENDLY
    return TOURNAMENT


def expected_score(rating_difference: float) -> float:
    """Expected result (1 win, 0.5 draw, 0 loss) of a team rated `rating_difference` points above its opponent."""
    return 1 / (10 ** (-rating_difference / 400) + 1)


def goal_multiplier(goal_difference: int) -> float:
    """The weight grows with the margin: x1 up to one goal, x1.5 for two, (11 + N) / 8 for three or more."""
    margin = abs(goal_difference)
    if margin <= 1:
        return 1.0
    if margin == 2:
        return 1.5
    return (11 + margin) / 8


def elo_change(home_rating: float, away_rating: float, home_score: int, away_score: int, weight: int, neutral: bool):
    """Points won by the home team (the away team loses as many)."""
    difference = home_rating - away_rating + (0 if neutral else HOME_ADVANTAGE)
    result = 1.0 if home_score > away_score else 0.5 if home_score == away_score else 0.0
    return weight * goal_multiplier(home_score - away_score) * (result - expected_score(difference))


@dataclass
class TeamState:
    """What is known of a team before its next match."""

    elo: float = INITIAL_RATING
    matches: int = 0
    recent: deque = field(default_factory=deque)  # (points as 1/0.5/0, goals for, goals against), newest last

    def variables(self) -> dict[str, float]:
        if not self.recent:
            form = dict.fromkeys(("win_rate", "draw_rate", "loss_rate", "goals_for", "goals_against"), np.nan)
        else:
            outcomes, goals_for, goals_against = zip(*self.recent, strict=True)
            count = len(outcomes)
            form = {
                "win_rate": outcomes.count(1.0) / count,
                "draw_rate": outcomes.count(0.5) / count,
                "loss_rate": outcomes.count(0.0) / count,
                "goals_for": sum(goals_for) / count,
                "goals_against": sum(goals_against) / count,
            }
        return {"elo": self.elo, "matches": self.matches, **form}


class FeatureBuilder:
    """Keeps the state of every team and turns each day of matches into pre-match variables."""

    def __init__(self, window: int = DEFAULT_WINDOW, initial_rating: float = INITIAL_RATING):
        self.window = window
        self.teams: dict[str, TeamState] = defaultdict(
            lambda: TeamState(elo=initial_rating, recent=deque(maxlen=window))
        )

    def variables(self, home_team: str, away_team: str, neutral: bool, tournament: str) -> dict:
        """Variables of a match to come, from the current state of both teams."""
        home, away = self.teams[home_team].variables(), self.teams[away_team].variables()
        level = competition_level(tournament)
        difference = home["elo"] - away["elo"]
        return {
            **{f"home_{name}": home[name] for name in TEAM_VARIABLES},
            **{f"away_{name}": away[name] for name in TEAM_VARIABLES},
            "elo_diff": difference,
            "elo_expected": expected_score(difference + (0 if neutral else HOME_ADVANTAGE)),
            "neutral": neutral,
            "level": level,
        }

    def play(self, day) -> None:
        """Updates the teams with the matches of one day (rows with the columns of the results).

        Ratings change only after the whole day: two matches of a team on the same day use the same rating.
        """
        changes = []
        for match in day:
            home, away = self.teams[match.home_team], self.teams[match.away_team]
            weight = LEVEL_WEIGHTS[competition_level(match.tournament)]
            changes.append(
                (match, elo_change(home.elo, away.elo, match.home_score, match.away_score, weight, match.neutral))
            )
        for match, points in changes:
            home, away = self.teams[match.home_team], self.teams[match.away_team]
            home.elo += points
            away.elo -= points
            result = (
                1.0 if match.home_score > match.away_score else 0.5 if match.home_score == match.away_score else 0.0
            )
            for team, outcome, scored, conceded in (
                (home, result, match.home_score, match.away_score),
                (away, 1.0 - result, match.away_score, match.home_score),
            ):
                team.matches += 1
                team.recent.append((outcome, scored, conceded))

    def snapshot(self) -> pd.DataFrame:
        """Current state of every team, for a match to come (used by the prediction API)."""
        return pd.DataFrame({team: state.variables() for team, state in self.teams.items()}).T.sort_values(
            "elo", ascending=False
        )


def build_features(
    results: pd.DataFrame, window: int = DEFAULT_WINDOW, initial_rating: float = INITIAL_RATING
) -> tuple[pd.DataFrame, FeatureBuilder]:
    """Pre-match variables of every match, aligned on the index of `results`, and the final state of the teams.

    `results` must be sorted by date, as `cleaning.clean_results` returns it.
    """
    if not results["date"].is_monotonic_increasing:
        raise ValueError("Les matchs doivent être triés par date.")
    builder = FeatureBuilder(window, initial_rating)
    columns = ["date", "home_team", "away_team", "home_score", "away_score", "tournament", "neutral"]
    rows, day = [], []
    for match in results[columns].itertuples(index=False):
        if day and match.date != day[0].date:
            builder.play(day)
            day = []
        rows.append(builder.variables(match.home_team, match.away_team, match.neutral, match.tournament))
        day.append(match)
    builder.play(day)
    return pd.DataFrame(rows, index=results.index), builder

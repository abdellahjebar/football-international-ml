"""Expected shape of the raw files. Loading stops on the first rule a file breaks."""

from typing import ClassVar

import pandas as pd
import pandera.pandas as pa
from pandera.typing import Series

# The first official international match, Scotland v England.
FIRST_MATCH = pd.Timestamp("1872-11-30")


def _not_in_the_future(dates: Series[pd.Timestamp]) -> Series[bool]:
    return dates <= pd.Timestamp.now().normalize()


class Results(pa.DataFrameModel):
    """results.csv: one row per match."""

    date: Series[pd.Timestamp] = pa.Field(ge=FIRST_MATCH)
    home_team: Series[str] = pa.Field(str_length={"min_value": 1})
    away_team: Series[str] = pa.Field(str_length={"min_value": 1})
    home_score: Series[int] = pa.Field(ge=0)
    away_score: Series[int] = pa.Field(ge=0)
    tournament: Series[str] = pa.Field(str_length={"min_value": 1})
    city: Series[str]
    country: Series[str]
    neutral: Series[bool]

    @pa.check("date", name="pas_de_match_futur")
    def no_future_match(cls, dates: Series[pd.Timestamp]) -> Series[bool]:
        return _not_in_the_future(dates)

    @pa.dataframe_check(name="deux_equipes_differentes")
    def two_different_teams(cls, df: pd.DataFrame) -> Series[bool]:
        return df["home_team"] != df["away_team"]

    class Config:
        strict = True
        coerce = False
        # The same two teams can meet twice on one day, with different scores: only identical rows are refused.
        unique: ClassVar[list[str]] = [
            "date",
            "home_team",
            "away_team",
            "home_score",
            "away_score",
            "tournament",
            "city",
            "country",
        ]


class Goalscorers(pa.DataFrameModel):
    """goalscorers.csv: one row per goal. Scorer, minute and assist can be unknown."""

    date: Series[pd.Timestamp] = pa.Field(ge=FIRST_MATCH)
    home_team: Series[str]
    away_team: Series[str]
    team: Series[str]
    scorer: Series[str] = pa.Field(nullable=True)
    minute: Series[float] = pa.Field(nullable=True, ge=0)
    own_goal: Series[bool]
    penalty: Series[bool]
    assist: Series[str] = pa.Field(nullable=True)

    @pa.dataframe_check(name="buteur_d_une_des_deux_equipes")
    def scorer_team_plays(cls, df: pd.DataFrame) -> Series[bool]:
        return (df["team"] == df["home_team"]) | (df["team"] == df["away_team"])

    class Config:
        strict = True


class Shootouts(pa.DataFrameModel):
    """shootouts.csv: one row per penalty shootout. The first shooter is often unknown."""

    date: Series[pd.Timestamp] = pa.Field(ge=FIRST_MATCH)
    home_team: Series[str]
    away_team: Series[str]
    winner: Series[str]
    first_shooter: Series[str] = pa.Field(nullable=True)

    @pa.dataframe_check(name="vainqueur_d_une_des_deux_equipes")
    def winner_plays(cls, df: pd.DataFrame) -> Series[bool]:
        return (df["winner"] == df["home_team"]) | (df["winner"] == df["away_team"])

    class Config:
        strict = True


class FormerNames(pa.DataFrameModel):
    """former_names.csv: names a team used over a period."""

    current: Series[str]
    former: Series[str]
    start_date: Series[pd.Timestamp]
    end_date: Series[pd.Timestamp]

    @pa.dataframe_check(name="periode_dans_l_ordre")
    def period_in_order(cls, df: pd.DataFrame) -> Series[bool]:
        return df["start_date"] <= df["end_date"]

    class Config:
        strict = True

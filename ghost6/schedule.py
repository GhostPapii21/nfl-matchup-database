"""Game catalog with UTC kickoffs, slot classes, week/season boundaries and playoff support.

nflverse ``gametime`` is US Eastern wall-clock time. It is converted with the
real America/New_York rules (EDT before the first Sunday of November, EST
after), so a 1:00 PM kickoff on 2026-12-20 is 18:00Z, not 17:00Z.

A game's result is treated as knowable no earlier than kickoff + RESULT_LAG
(4 hours) unless a recorded final-status time is supplied. Point-in-time
queries use these two instants as hard boundaries.
"""
from __future__ import annotations

import csv
import os
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from ghost6.core import ROOT, iso, parse_ts

ET = ZoneInfo("America/New_York")
RESULT_LAG = timedelta(hours=4)
PLAYOFF_TYPES = {"WC": "wild_card", "DIV": "divisional", "CON": "conference", "SB": "super_bowl"}
INTERNATIONAL_HINTS = ("london", "tottenham", "wembley", "munich", "frankfurt", "berlin", "madrid",
                       "mexico", "azteca", "sao paulo", "são paulo", "dublin", "croke", "melbourne",
                       "allianz", "bernabeu", "corinthians", "deutsche bank", "neo química")


@dataclass(frozen=True)
class Game:
    game_id: str
    season: int
    week: int
    game_type: str
    away: str
    home: str
    kickoff_utc: str | None
    weekday: str
    location: str
    stadium: str
    away_score: float | None
    home_score: float | None

    @property
    def teams(self):
        return (self.away, self.home)

    @property
    def is_playoff(self) -> bool:
        return self.game_type in PLAYOFF_TYPES

    @property
    def slot(self) -> str:
        return classify_slot(self)

    @property
    def result_available_at(self) -> str | None:
        if not self.kickoff_utc:
            return None
        return iso(parse_ts(self.kickoff_utc) + RESULT_LAG)

    def to_dict(self):
        d = asdict(self)
        d.update(slot=self.slot, is_playoff=self.is_playoff, result_available_at=self.result_available_at,
                 is_final=self.home_score is not None and self.away_score is not None)
        return d


def kickoff_utc(gameday: str, gametime: str | None) -> str | None:
    if not gameday:
        return None
    hh, mm = (13, 0)
    if gametime and ":" in gametime:
        hh, mm = (int(x) for x in gametime.split(":")[:2])
    local = datetime(*(int(x) for x in gameday.split("-")), hh, mm, tzinfo=ET)
    return iso(local.astimezone(timezone.utc))


def _thanksgiving(year: int) -> date:
    d = date(year, 11, 1)
    first_thu = d + timedelta(days=(3 - d.weekday()) % 7)
    return first_thu + timedelta(weeks=3)


def holiday_name(day: date) -> str | None:
    tg = _thanksgiving(day.year)
    if day == tg:
        return "thanksgiving"
    if day == tg + timedelta(days=1):
        return "black_friday"
    if (day.month, day.day) in ((12, 24), (12, 25)):
        return "christmas"
    if (day.month, day.day) in ((12, 31), (1, 1)):
        return "new_year"
    return None


def classify_slot(g: Game) -> str:
    """One protected-path class per game: playoff > international > holiday > night/day slot."""
    if g.is_playoff:
        return f"playoff_{PLAYOFF_TYPES[g.game_type]}"
    if g.location == "Neutral" and any(h in (g.stadium or "").lower() for h in INTERNATIONAL_HINTS):
        return "international"
    if g.kickoff_utc:
        local = parse_ts(g.kickoff_utc).astimezone(ET)
        if holiday_name(local.date()):
            return f"holiday_{holiday_name(local.date())}"
        wd = local.strftime("%A")
        if wd == "Thursday":
            return "thursday_night"
        if wd == "Monday":
            return "monday_night"
        if wd == "Saturday":
            return "saturday"
        if wd == "Sunday":
            return "sunday_night" if local.hour >= 19 else "sunday_day"
        return f"other_{wd.lower()}"
    return "unscheduled"


def _num(v):
    try:
        return float(v) if v not in ("", None, "NA") else None
    except ValueError:
        return None


def _sources() -> list[Path]:
    nv = ROOT / "data" / "historical" / "nflverse"
    pulled = sorted(nv.glob("games_*_pulled_*.csv"))
    extra = [Path(p) for p in os.environ.get("GHOST6_SCHEDULE_EXTRA", "").split(os.pathsep) if p]
    return [nv / "games.csv", *pulled, *extra]  # later files override earlier rows (fresher scores)


@lru_cache(maxsize=2)
def _load(paths: tuple[str, ...]) -> dict[str, Game]:
    games: dict[str, Game] = {}
    for p in paths:
        if not Path(p).exists():
            continue
        with open(p, newline="") as fh:
            for r in csv.DictReader(fh):
                gid = r.get("game_id")
                if not gid:
                    continue
                games[gid] = Game(
                    game_id=gid, season=int(r["season"]), week=int(r["week"]), game_type=r.get("game_type") or "REG",
                    away=r["away_team"], home=r["home_team"], kickoff_utc=kickoff_utc(r.get("gameday"), r.get("gametime")),
                    weekday=r.get("weekday") or "", location=r.get("location") or "", stadium=r.get("stadium") or "",
                    away_score=_num(r.get("away_score")), home_score=_num(r.get("home_score")),
                )
    return games


def catalog(paths: list[Path] | None = None) -> dict[str, Game]:
    return _load(tuple(str(p) for p in (paths or _sources())))


def game(game_id: str, paths=None) -> Game | None:
    return catalog(paths).get(game_id)


def season_games(season: int, week: int | None = None, paths=None) -> list[Game]:
    return sorted((g for g in catalog(paths).values() if g.season == season and (week is None or g.week == week)),
                  key=lambda g: (g.kickoff_utc or "", g.game_id))


def next_game_for_team(team: str, after: str, paths=None) -> Game | None:
    cut = parse_ts(after)
    upcoming = [g for g in catalog(paths).values() if team in g.teams and g.kickoff_utc and parse_ts(g.kickoff_utc) > cut]
    return min(upcoming, key=lambda g: g.kickoff_utc) if upcoming else None


def week_window(season: int, week: int, paths=None) -> tuple[str, str] | None:
    """[first kickoff, last result_available_at] of a week. A week is defined by its games, never by
    calendar Tuesday-Monday, so Wednesday/Saturday/international games are inside their own week."""
    gs = [g for g in season_games(season, week, paths) if g.kickoff_utc]
    if not gs:
        return None
    return gs[0].kickoff_utc, max(g.result_available_at for g in gs)


def parse_game_id(game_id: str) -> dict:
    parts = str(game_id).split("_")
    if len(parts) != 4 or not parts[0].isdigit() or not parts[1].isdigit():
        raise ValueError(f"not an nflverse game id: {game_id!r}")
    return {"season": int(parts[0]), "week": int(parts[1]), "away": parts[2], "home": parts[3]}

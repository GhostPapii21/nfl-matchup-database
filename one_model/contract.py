"""What every part of the run receives and must hand back, so the next part can read it.

A part is a module with `build(ctx) -> dict`. It reads files saved before `ctx.as_of` and the parts that ran before it
(`ctx.prior[name]`). It never changes a projection: only `engines.intelligence.brain` makes numbers.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "one_model/1"

# The order is the point: each part may read the ones above it, never one below. Slips are last.
ORDER = ("lineup", "memory", "conditions", "air_leak", "ground_leak", "opportunity", "pressure", "randomness", "projection", "edges", "slips")
TITLE = {"lineup": "Who is playing", "memory": "What past games taught us", "conditions": "Weather and conditions", "air_leak": "Leak Finder: air",
         "ground_leak": "Leak Finder: ground", "opportunity": "Opportunity", "pressure": "Pressure, coverage and sustaining drives",
         "randomness": "Game randomness", "projection": "Projections", "edges": "Edges and breakout candidates", "slips": "Slips"}
STATUS = ("OK", "PARTIAL", "MISSING")
SAYS = ("up", "down", "note")


@dataclass
class Ctx:
    game_id: str
    kickoff_utc: datetime
    as_of: datetime
    root: Path = ROOT
    prior: dict = field(default_factory=dict)

    @property
    def season(self): return int(self.game_id.split("_")[0])

    @property
    def week(self): return int(self.game_id.split("_")[1])

    @property
    def away(self): return self.game_id.split("_")[2]

    @property
    def home(self): return self.game_id.split("_")[3]

    def other(self, team): return self.home if team == self.away else self.away


def utc(v) -> datetime:
    d = v if isinstance(v, datetime) else datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d.astimezone(timezone.utc)


def who(team: str, name: str) -> str:
    """The key every part uses for a player: 'CIN|jamarr chase'."""
    n = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", re.sub(r"[.'’]", "", str(name).lower()).replace("-", " ").strip())
    return f"{team}|{re.sub(r' +', ' ', n)}"


def result(stage, status="OK", summary=(), players=None, teams=None, data=None, sources=(), missing=()):
    """`players`: {who(team, name): [{says, text, strength 0..1, kind, markets?}]}. `sources`: [{path, made_at}]. `summary`: plain sentences."""
    return {"schema": SCHEMA, "stage": stage, "status": status, "summary": list(summary), "players": players or {}, "teams": teams or {},
            "data": data or {}, "sources": list(sources), "missing": list(missing)}


def check(r, stage, ctx):
    """Problems with a part's answer. A source made after `as_of` is future data and fails the run."""
    bad = []
    if r.get("stage") != stage or r.get("schema") != SCHEMA:
        bad.append(f"{stage}: wrong name or schema")
    if r.get("status") not in STATUS:
        bad.append(f"{stage}: status {r.get('status')!r}")
    if r.get("status") != "OK" and not r.get("missing"):
        bad.append(f"{stage}: {r.get('status')} without saying what is missing")
    for k, v in r.get("players", {}).items():
        if k.split("|")[0] not in (ctx.away, ctx.home):
            bad.append(f"{stage}: {k} is not on either team")
        for e in v:
            if e.get("says") not in SAYS or not e.get("text") or not 0 <= e.get("strength", -1) <= 1:
                bad.append(f"{stage}: bad evidence for {k}")
    for s in r.get("sources", []):
        if s.get("made_at") and utc(s["made_at"]) > ctx.as_of:
            bad.append(f"{stage}: {s['path']} was made after {ctx.as_of:%Y-%m-%d %H:%MZ}")
    return bad

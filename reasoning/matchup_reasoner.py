"""Causal matchup reasoner: clash of styles, breakout / limiter triggers, self-critique.

Each rule turns blueprint facts into a ``CausalEdge``: cause -> mechanism ->
measurable effect, with the sample it rests on, its out-of-sample reliability
from the learning loop, and the confounders that could fake it. The edge's
``weight`` is what the simulator is allowed to act on:

    weight = edge_strength * sample_factor * reliability_factor * confounder_factor

- sample_factor = n / (n + n0) on the thinnest input.
- reliability_factor = max(0, 2 * (p_hit - 0.5)) where p_hit is the Beta
  posterior hit rate of this edge type on games graded BEFORE as_of (dev
  backtest + live post-game grades). An edge type that has not beaten a coin
  flip out of sample gets weight 0: it is still reported, flagged NOT_PROVEN,
  and the simulator ignores it.
- confounder_factor drops for garbage-time-heavy samples and backup-QB samples.

    from reasoning.matchup_reasoner import reason_game
    edges = reason_game(bp, game_ctx)
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field

import pandas as pd

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RELIABILITY_FILE = os.path.join(REPO, "reasoning", "edge_reliability.json")
LEDGER_FILE = os.path.join(REPO, "data", "historical", "blueprint_ledger", "mechanism_grades.jsonl")

TAGS = ("BREAKOUT_SPOT", "CHECKDOWN_VOLUME", "SCRIPT_LIMITED", "WEATHER_CAPPED", "PRESSURE_LIMITED",
        "BLITZ_BEATER", "SPATIAL_FADE")
EDGE_TYPES = {
    "blitz_beater": ("qb", "epa_db", +1, "BLITZ_BEATER"),
    "blitz_struggler": ("qb", "epa_db", -1, "PRESSURE_LIMITED"),
    "four_man_vs_slow_qb": ("qb", "sacks", +1, "PRESSURE_LIMITED"),
    "checkdown_volume": ("receiver", "receptions", +1, "CHECKDOWN_VOLUME"),
    "spatial_breakout": ("receiver", "rec_yds", +1, "BREAKOUT_SPOT"),
    "spatial_fade": ("receiver", "rec_yds", -1, "SPATIAL_FADE"),
    "wind_cap": ("qb", "pass_yds", -1, "WEATHER_CAPPED"),
    "script_limited_rb": ("rusher", "rush_yds", -1, "SCRIPT_LIMITED"),
    "script_boost_rb": ("rusher", "rush_yds", +1, "BREAKOUT_SPOT"),
    "drive_sustain": ("team", "plays", +1, None),
}
NOT_MEASURABLE = {
    "wr1_shadow_bracket": "no coverage-assignment data; a shadow/bracket funnel cannot be detected or graded",
    "sim_pressure": "simulated pressure is not visible in FTN 2026 charting",
}


@dataclass
class CausalEdge:
    kind: str
    game_id: str
    subject: str            # gsis id or team
    subject_name: str
    team: str
    cause: str
    mechanism: str
    effect_stat: str
    direction: int          # +1 / -1 on effect_stat vs the subject's trailing mean
    strength: float         # 0..1, how far past the trigger threshold
    n: int                  # thinnest sample behind the edge
    p_hit: float | None = None
    rel_n: int = 0
    held_out: str = "untested"
    confounders: list = field(default_factory=list)
    weight: float = 0.0
    tag: str | None = None
    status: str = "NOT_PROVEN"
    baseline: float | None = None   # subject's trailing mean of effect_stat at thesis time (for grading)

    def to_dict(self):
        return asdict(self)


# --------------------------------------------------------------------------- reliability

def load_reliability(as_of=None, path: str = RELIABILITY_FILE, ledger: str = LEDGER_FILE) -> dict:
    """Per edge type: hits/misses from the dev backtest plus live grades made before as_of."""
    rel = {}
    if os.path.exists(path):
        j = json.load(open(path))
        for k, v in j.get("edge_types", {}).items():
            rel[k] = {"hits": v.get("dev_hits", 0), "n": v.get("dev_n", 0),
                      "held_out": v.get("held_out_verdict", "untested"),
                      "held_out_hit_rate": v.get("held_out_hit_rate"), "held_out_n": v.get("held_out_n", 0)}
    if as_of is not None and os.path.exists(ledger):
        cut = pd.Timestamp(as_of)
        cut = cut.tz_localize("UTC") if cut.tzinfo is None else cut
        for line in open(ledger):
            g = json.loads(line)
            if g.get("source") != "live" or pd.Timestamp(g["graded_at"]) >= cut:
                continue
            r = rel.setdefault(g["kind"], {"hits": 0, "n": 0, "held_out": "untested"})
            if g.get("hit") is not None:
                r["hits"] += int(bool(g["hit"]))
                r["n"] += 1
    return rel


def _apply_reliability(e: CausalEdge, rel: dict, n0: float = 120.0) -> CausalEdge:
    r = rel.get(e.kind, {"hits": 0, "n": 0, "held_out": "untested"})
    a, b = 1 + r["hits"], 1 + r["n"] - r["hits"]
    e.p_hit = round(a / (a + b), 3)
    e.rel_n = int(r["n"])
    e.held_out = r.get("held_out", "untested")
    rel_f = max(0.0, 2 * (e.p_hit - 0.5)) * (r["n"] / (r["n"] + 50))
    if e.held_out not in ("holds",):
        rel_f = 0.0
    samp = e.n / (e.n + n0)
    conf = 1.0
    for c in e.confounders:
        conf *= 0.7 if c.startswith("garbage") else 0.8 if c.startswith("backup") else 0.9
    e.weight = round(e.strength * samp * rel_f * conf, 3)
    e.status = "ACTIVE" if e.weight > 0 else "NOT_PROVEN"
    return e


# --------------------------------------------------------------------------- rules

def _clip01(x):
    return max(0.0, min(1.0, float(x)))


def _qb_edges(bp, ctx, off, de, qb_id, out):
    q = bp.recall("qb", qb_id)
    d = bp.recall("defense", de)
    if not q or not d:
        return
    lg_rate = bp.layers["defense"]["league"]["rate_5plus"] or 0.3
    conf = []
    if (q.get("garbage_share_5plus") or 0) > 0.2:
        conf.append(f"garbage_time: {q['garbage_share_5plus']:.0%} of QB's 5+ rush dropbacks in garbage time")
    if q["dropbacks"] < 150:
        conf.append(f"backup_or_small_sample: {q['dropbacks']} dropbacks")
    blitz = d["rate_5plus_shrunk"] or lg_rate
    delta = q.get("blitz_epa_delta_shrunk")
    n5 = q["vs_5plus"]["dropbacks"] if q.get("vs_5plus") else 0
    if delta is not None and blitz >= lg_rate + 0.04:
        if delta >= 0.05:
            out.append(CausalEdge(
                "blitz_beater", ctx["game_id"], qb_id, q["name"], off,
                f"{de} sends 5+ on {blitz:.0%} of dropbacks (league {lg_rate:.0%})",
                f"{q['name']} is +{delta:.2f} EPA/dropback better vs 5+ than vs 4 (shrunk, n={n5})",
                "epa_db", +1, _clip01((delta - 0.05) / 0.15 + 0.3), min(n5, d["dropbacks_charted"]),
                confounders=conf, tag="BLITZ_BEATER"))
        elif delta <= -0.05:
            out.append(CausalEdge(
                "blitz_struggler", ctx["game_id"], qb_id, q["name"], off,
                f"{de} sends 5+ on {blitz:.0%} of dropbacks (league {lg_rate:.0%})",
                f"{q['name']} drops {delta:.2f} EPA/dropback vs 5+ (shrunk, n={n5})",
                "epa_db", -1, _clip01((-delta - 0.05) / 0.15 + 0.3), min(n5, d["dropbacks_charted"]),
                confounders=conf, tag="PRESSURE_LIMITED"))
    p4 = (d.get("vs_4man") or {}).get("pressure_rate")
    lg4 = bp.layers["defense"]["league"]["vs_4man"]["pressure_rate"] or 0.15
    ttt = q.get("avg_time_to_throw")
    if p4 is not None and ttt is not None and p4 >= lg4 + 0.03 and ttt >= 2.85:
        out.append(CausalEdge(
            "four_man_vs_slow_qb", ctx["game_id"], qb_id, q["name"], off,
            f"{de} gets home with 4 ({p4:.0%} sack/hit rate vs league {lg4:.0%})",
            f"{q['name']} holds the ball {ttt:.2f}s on average; a 4-man rush plus 7 in coverage should raise sacks",
            "sacks", +1, _clip01((p4 - lg4) / 0.08), d["vs_4man"]["dropbacks"], confounders=conf,
            tag="PRESSURE_LIMITED"))
    # checkdown volume: QB's stress tree x how often this defense creates stress
    stress = max(blitz, 0) + (d.get("vs_4man") or {}).get("pressure_rate", 0) * (1 - blitz)
    lg_stress = lg_rate + lg4 * (1 - lg_rate)
    tree = (q.get("checkdown_tree") or {}).get("receivers", [])
    if stress >= lg_stress + 0.03:
        for r in tree[:2]:
            share = (r.get("checkdown_share") or 0)
            if share >= 0.15 and r["stress_targets"] >= 10:
                out.append(CausalEdge(
                    "checkdown_volume", ctx["game_id"], r["gsis"], r["name"], off,
                    f"{de} creates stress (5+ rush or 4-man sack/hit) on {stress:.0%} of dropbacks "
                    f"vs league {lg_stress:.0%}",
                    f"{r['name']} ({r.get('pos')}) takes {share:.0%} of {q['name']}'s checkdowns under stress",
                    "receptions", +1, _clip01((share - 0.15) / 0.2 + 0.3), r["stress_targets"], tag="CHECKDOWN_VOLUME"))
    # wind cap
    wind = ctx.get("wind_mph")
    if wind is not None and wind >= 15 and not ctx.get("indoor"):
        wc = bp.recall("weather").get("curves", {}).get("wind_20_plus" if wind >= 20 else "wind_15_plus", {})
        ypa = wc.get("ypa", {})
        out.append(CausalEdge(
            "wind_cap", ctx["game_id"], qb_id, q["name"], off, f"forecast wind {wind:.0f} mph",
            f"historical team-games in this wind: yards/attempt x{ypa.get('ratio')}, deep share "
            f"x{wc.get('deep_share', {}).get('ratio')} (n={ypa.get('n')})",
            "pass_yds", -1, _clip01((wind - 12) / 10), ypa.get("n") or 0, tag="WEATHER_CAPPED"))


def _receiver_edges(bp, ctx, off, de, qb_id, out):
    sp = bp.layers["spatial"]
    for rid, r in sp["receivers"].items():
        if r["team"] != off or (r.get("target_share_of_team_att") or 0) < 0.12:
            continue
        if ctx.get("absent") and rid in ctx["absent"]:
            continue
        x = bp.recall("spatial", (qb_id, rid, de))
        s = x.get("score")
        if s is None:
            continue
        conf = []
        if (r.get("garbage_target_share") or 0) > 0.2:
            conf.append(f"garbage_time: {r['garbage_target_share']:.0%} of targets in garbage time")
        z = ", ".join(f"{t['zone']} (vuln x{t['vuln']})" for t in x["zones"][:2])
        if s >= 1.12:
            out.append(CausalEdge(
                "spatial_breakout", ctx["game_id"], rid, r["name"], off,
                f"{de} leaks in {z}", f"{r['name']}'s observed target locations and the QB's throws both lean into those zones "
                f"(overlap score {s:.2f}, 1.00 = league-neutral)", "rec_yds", +1, _clip01((s - 1.12) / 0.25 + 0.3),
                r["targets"], confounders=conf, tag="BREAKOUT_SPOT"))
        elif s <= 0.9:
            out.append(CausalEdge(
                "spatial_fade", ctx["game_id"], rid, r["name"], off,
                f"{de} is tight in {z}", f"overlap score {s:.2f}: his historical target locations are where this defense is strongest",
                "rec_yds", -1, _clip01((0.9 - s) / 0.2 + 0.3), r["targets"], confounders=conf, tag="SPATIAL_FADE"))


def _script_edges(bp, ctx, off, out):
    spread = ctx.get("spread_for", {}).get(off)       # negative = favourite
    if spread is None:
        return
    rbs = [(g, p) for g, p in bp.layers["players"].items()
           if p["team"] == off and p.get("pos") == "RB" and (p["last4"]["carries"] or 0) >= 8]
    for gid, p in rbs:
        if ctx.get("absent") and gid in ctx["absent"]:
            continue
        if spread >= 7:
            out.append(CausalEdge(
                "script_limited_rb", ctx["game_id"], gid, p["name"], off, f"{off} is a {spread:+.1f} underdog",
                "trailing scripts cut early-down rushing; carries move to passes", "rush_yds", -1,
                _clip01((spread - 7) / 7 + 0.3), p["games"], tag="SCRIPT_LIMITED"))
        elif spread <= -7:
            out.append(CausalEdge(
                "script_boost_rb", ctx["game_id"], gid, p["name"], off, f"{off} is a {spread:+.1f} favourite",
                "leading scripts add 4th-quarter clock-killing carries", "rush_yds", +1,
                _clip01((-spread - 7) / 7 + 0.3), p["games"], tag="BREAKOUT_SPOT"))


def _drive_edges(bp, ctx, off, de, out):
    t = bp.recall("team", off)
    dd = bp.recall("team", de)
    if not t or not dd or not t.get("all") or not dd.get("defense_allowed"):
        return
    fdd = t["all"]["first_downs_per_drive"]
    allowed = dd["defense_allowed"]["first_downs_per_drive"]
    lg = pd.Series([v["all"]["first_downs_per_drive"] for v in bp.layers["team_drive"].values()
                    if v.get("all")]).mean()
    edge = (fdd - lg) + (allowed - lg)
    if edge >= 0.4:
        out.append(CausalEdge(
            "drive_sustain", ctx["game_id"], off, off, off,
            f"{off} moves the chains {fdd:.2f} first downs/drive; {de} allows {allowed:.2f} (league {lg:.2f})",
            "longer drives = more offensive plays for every skill player", "plays", +1, _clip01(edge / 1.0),
            t["all"]["drives"]))


def reason_game(bp, ctx: dict, rel: dict | None = None) -> list[CausalEdge]:
    """ctx: game_id, home, away, qb_ids{team: gsis}, spread_for{team: line}, wind_mph, indoor, absent(set)."""
    rel = load_reliability(bp.as_of) if rel is None else rel
    edges: list[CausalEdge] = []
    for off, de in ((ctx["home"], ctx["away"]), (ctx["away"], ctx["home"])):
        qb_id = ctx.get("qb_ids", {}).get(off) or bp.team_qb(off)
        if qb_id:
            _qb_edges(bp, ctx, off, de, qb_id, edges)
            _receiver_edges(bp, ctx, off, de, qb_id, edges)
        _script_edges(bp, ctx, off, edges)
        _drive_edges(bp, ctx, off, de, edges)
    return [_apply_reliability(e, rel) for e in edges]


def clash_of_styles(bp, off: str, de: str, qb_id: str | None) -> str:
    """One plain-English sentence on how this offense's QB meets this defense's rush plan."""
    q = bp.recall("qb", qb_id) if qb_id else None
    d = bp.recall("defense", de)
    if not q or not d:
        return f"{off} vs {de}: not enough charted dropbacks to describe the matchup."
    lg = bp.layers["defense"]["league"]["rate_5plus"] or 0.3
    rush = "blitz-heavy" if d["rate_5plus_shrunk"] >= lg + 0.04 else "4-man" if d["rate_5plus_shrunk"] <= lg - 0.04 \
        else "balanced"
    p4 = (d["vs_4man"] or {}).get("pressure_rate")
    cov = d.get("coverage_2026_snapshot") or {}
    delta = q.get("blitz_epa_delta_shrunk")
    vs = ("shreds the blitz" if delta is not None and delta >= 0.05 else "stalls vs the blitz"
          if delta is not None and delta <= -0.05 else "is about the same vs 4 or 5+")
    cov_s = f", {cov.get('zone_pct')}% zone / {cov.get('mofo_pct')}% two-high (Sharp snapshot)" if cov else ""
    return (f"{de} is a {rush} front (5+ rushers {d['rate_5plus']:.0%}, 4-man sack/hit {p4:.0%}{cov_s}); "
            f"{q['name']} ({q['archetype'].replace('_', ', ')}, {q.get('avg_time_to_throw') or '?'}s to throw) {vs}.")

"""Sunday full-slate breakdown: blueprint -> causal reasoner -> play-by-play sim -> report + stored thesis.

    from sim.sunday_slate_engine import generate_sunday_breakdown
    rep = generate_sunday_breakdown(14, "2026-12-13")

    python -m sim.sunday_slate_engine --week 14 --date 2026-12-13 \
        --weather runs/sunday_w14_blueprint/weather_w14.json --n 2000 --out runs/sunday_w14_blueprint

Point-in-time: one blueprint is built as of min(now, first kickoff - 1 min);
``Blueprint.check_before`` is asserted for every game; the roster/status pull
and the weather file must also be stamped before kickoff or they are dropped.
Each game's thesis (projections, edges, mechanism predictions) is written to
data/historical/blueprint_ledger/theses/ with created_at < kickoff, so the
post-game grader (sim.grade_theses) can score it later.

Nothing here is a pick. Tags marked "(unproven)" come from causal edges that
have not held out of sample; they explain, they do not move numbers.
"""
from __future__ import annotations

import argparse
import json
import os
import random
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from analytics import pit_data as D
from analytics.learning_blueprint import Blueprint, roster_status
from reasoning.matchup_reasoner import NOT_MEASURABLE, clash_of_styles, reason_game
from reasoning.edge_backtest import _baseline, game_ctx
from sim.pbp_sim import GameSim, Pools

REPO = D.REPO
THESES = os.path.join(REPO, "data", "historical", "blueprint_ledger", "theses")
STATS = ("pass_yds", "pass_td", "int", "sacks", "carries", "rush_yds", "rush_td", "targets", "receptions",
         "rec_yds", "rec_td")
MECH = ("blitz_rate", "pressure_rate", "short_share_under_stress", "third_down_conv", "three_and_out_rate",
        "plays", "points", "sacks")
OUT_STATUSES = {"RES", "INA", "CUT", "DEV", "RET", "EXE", "TRD", "TRT", "TRC"}


def _pct(a, q):
    return float(np.percentile(a, q)) if len(a) else 0.0


def _weather_for(weather: dict | None, game_id: str, kickoff: pd.Timestamp):
    if not weather:
        return None, None, "no forecast file supplied"
    stamp = pd.Timestamp(weather.get("retrieved_utc"))
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize("UTC")
    if not stamp < kickoff:
        return None, None, "forecast retrieved after kickoff: dropped (point-in-time)"
    rec = (weather.get("games") or {}).get(game_id)
    if not rec:
        return None, None, "game not in forecast file"
    f = rec.get("forecast") or {}
    if f.get("status") == "INDOOR":
        return 0.0, f, "indoor"
    if f.get("status") != "OK":
        return None, f, f.get("status")
    return float(f["during_game"]["wind_mph_max"]), f, "NWS forecast"




def _weather_evidence(weather: dict | None, game_id: str, forecast: dict | None, note: str,
                      blueprint_weather: dict | None = None, kickoff=None) -> dict:
    """Return timestamped weather evidence without activating unvalidated effects."""
    retrieved = (weather or {}).get("retrieved_utc")
    valid_ts = False
    if retrieved and kickoff is not None:
        stamp = pd.Timestamp(retrieved)
        ko = pd.Timestamp(kickoff)
        stamp = stamp.tz_localize("UTC") if stamp.tzinfo is None else stamp
        ko = ko.tz_localize("UTC") if ko.tzinfo is None else ko
        valid_ts = bool(stamp < ko)
    # A late or unstamped file cannot contribute any condition, including roof or
    # gridpoint values. Keep only the refusal note for auditability.
    record = (((weather or {}).get("games") or {}).get(game_id) or {}) if valid_ts else {}
    forecast = (forecast or {}) if valid_ts else {}
    at = forecast.get("at_kickoff") or {}
    during = forecast.get("during_game") or {}
    grid = record.get("gridpoint") or {}
    indoor = note == "indoor" and valid_ts
    wind = 0.0 if indoor else during.get("wind_mph_max")
    if wind is None and not indoor:
        wind = at.get("wind_mph")
    precip_pct = during.get("precip_chance_pct_max")
    if precip_pct is None:
        precip_pct = at.get("precip_chance_pct")
    wind_bucket = "wind_20_plus" if wind is not None and wind >= 20 else (
        "wind_15_plus" if wind is not None and wind >= 15 else None)
    curves = (blueprint_weather or {}).get("curves") or {}
    empirical = curves.get(wind_bucket, {}) if wind_bucket else {}
    return {
        "retrieved_at": retrieved,
        "source": record.get("source") or forecast.get("source") or "weather_file",
        "source_url": record.get("source_url") or forecast.get("source_url"),
        "forecast_status": forecast.get("status"),
        "point_in_time_validated": valid_ts,
        "indoor": bool(indoor),
        "roof_status": record.get("roof_status") or forecast.get("roof_status"),
        "surface": record.get("surface") or forecast.get("surface"),
        "wind_mph_max": float(wind) if wind is not None else None,
        "gust_mph_max": grid.get("gust_mph_max"),
        "grid_sustained_wind_mph_max": grid.get("sustained_wind_mph_max"),
        "temperature_f_min": during.get("temp_f_min"),
        "precipitation_chance_pct_max": precip_pct,
        "qpf_mm_total": grid.get("qpf_mm_total"),
        "humidity_pct_max": grid.get("humidity_pct_max"),
        "empirical_wind_bucket": wind_bucket,
        "empirical_wind_curves": empirical,
        "production_adjustment": (
            "existing_validated_wind_rule" if not indoor and wind is not None and wind >= 15
            else "none"
        ),
        "context_only_fields": ["precipitation", "temperature", "gusts", "surface", "roof"],
        "note": note,
    }


def _simulate(bp, ctx, edges, pools, n, seed, features=(), efficiency=None):
    gs = GameSim(bp, ctx, [e for e in edges if e.weight > 0], pools, efficiency=efficiency, features=features)
    rng = random.Random(seed)
    box = defaultdict(lambda: defaultdict(list))
    team = {t: defaultdict(list) for t in (ctx["home"], ctx["away"])}
    for i in range(n):
        score, st, tm = gs.play_game(rng)
        seen = set()
        for pid, s in st.items():
            seen.add(pid)
            for k in STATS:
                box[pid][k].append(s.get(k, 0.0))
        for pid in box:
            if pid not in seen:
                for k in STATS:
                    box[pid][k].append(0.0)
        for t, T in tm.items():
            team[t]["points"].append(score[t])
            team[t]["plays"].append(T["plays"])
            team[t]["sacks"].append(T["sacks"])
            db = max(T["dropbacks"], 1)
            team[t]["blitz_rate_faced"].append(T["blitz"] / db)
            team[t]["pressure_rate"].append(T["pressure"] / db)
            team[t]["short_share_under_stress"].append(T["checkdowns_stress"] / max(T["stress_att"], 1))
            team[t]["third_down_conv"].append(T["third_conv"] / max(T["third_att"], 1))
            team[t]["three_and_out_rate"].append(T["three_and_out"] / max(T["drives"], 1))
            for z in [k for k in T if k.startswith("zone_")]:
                team[t][z].append(T[z] / max(T["targets"], 1))
    for pid in box:                      # pad players first seen late
        for k in STATS:
            v = box[pid][k]
            if len(v) < n:
                box[pid][k] = [0.0] * (n - len(v)) + v
    return gs, box, team


def _qtile(v):
    a = np.asarray(v, dtype=float)
    return {"p25": round(_pct(a, 25), 1), "p50": round(_pct(a, 50), 1), "p75": round(_pct(a, 75), 1),
            "mean": round(float(a.mean()), 2)}


def _player_rows(bp, gs, box, ctx, edges):
    rows = []
    tags = defaultdict(list)
    why = defaultdict(list)
    for e in edges:
        label = e.tag if e.status == "ACTIVE" else f"{e.tag} (unproven)" if e.tag else None
        if label and e.subject in box:
            tags[e.subject].append(label)
            why[e.subject].append(f"{e.cause}; {e.mechanism}.")
        if e.kind == "wind_cap":
            for pid, nm in gs.sides[e.team].rec_names.items():
                if (bp.layers["players"].get(pid) or {}).get("pos") not in ("WR", "TE"):
                    continue
                tags[pid].append("WEATHER_CAPPED" if e.status == "ACTIVE" else "WEATHER_CAPPED (unproven)")
    for side in gs.sides.values():
        names = {**side.rec_names, **side.carrier_names}
        if side.qb:
            names[side.qb] = side.name_qb
        for pid, nm in names.items():
            if pid not in box:
                continue
            b = box[pid]
            pos = (bp.layers["players"].get(pid) or {}).get("pos") or ("QB" if pid == side.qb else None)
            r = {"gsis": pid, "name": nm, "team": side.off, "pos": pos,
                 "tags": sorted(set(tags.get(pid, []))), "why": why.get(pid, [])}
            if pid == side.qb:
                r["pass_yds"] = _qtile(b["pass_yds"])
                r["pass_td"] = _qtile(b["pass_td"])
                r["int"] = _qtile(b["int"])
                r["sacks"] = _qtile(b["sacks"])
            r["rush_yds"] = _qtile(b["rush_yds"])
            r["carries"] = _qtile(b["carries"])
            r["targets"] = _qtile(b["targets"])
            r["receptions"] = _qtile(b["receptions"])
            r["rec_yds"] = _qtile(b["rec_yds"])
            r["td_any"] = round(float(np.mean((np.asarray(b["rec_td"]) + np.asarray(b["rush_td"])) > 0)), 3)
            vol = r["targets"]["mean"] + r["carries"]["mean"]
            if pid == side.qb or vol >= 2.5:
                rows.append(r)
            base = (bp.layers["players"].get(pid) or {}).get("mean") or {}
            r["season_mean"] = {k: base.get(k) for k in ("targets", "receptions", "rec_yds", "carries", "rush_yds",
                                                          "pass_yds") if base.get(k) is not None}
    return rows


def _game_report(bp, row, ctx, edges, gs, box, team, wx_note, weather_evidence=None):
    h, a = ctx["home"], ctx["away"]
    spread = ctx["spread_for"]
    total = ctx.get("total")
    imp = {}
    if total is not None and not pd.isna(total) and spread:
        for t in (h, a):
            imp[t] = round(total / 2 - spread[t] / 2, 1)
    players = _player_rows(bp, gs, box, ctx, edges)
    teams = {}
    for t in (h, a):
        T = team[t]
        teams[t] = {"points": _qtile(T["points"]), "plays": _qtile(T["plays"]),
                    "implied_total_market": imp.get(t),
                    "mechanisms": {k: _qtile(T[k]) for k in ("blitz_rate_faced", "pressure_rate", "sacks",
                                                             "short_share_under_stress", "third_down_conv",
                                                             "three_and_out_rate")},
                    "top_zones": sorted(((z[5:], round(float(np.mean(v)), 3)) for z, v in T.items()
                                         if z.startswith("zone_")), key=lambda x: -x[1])[:4]}
    return {"game_id": ctx["game_id"], "home": h, "away": a, "kickoff_ts": str(ctx["kickoff_ts"]),
            "spread_for": spread, "total": total, "wind_mph": ctx.get("wind_mph"), "weather_note": wx_note,
            "weather": weather_evidence or {}, "indoor": ctx.get("indoor"), "absent": sorted(ctx.get("absent") or []),
            "qbs": {t: gs.sides[t].name_qb for t in (h, a)},
            "clash": {t: clash_of_styles(bp, t, a if t == h else h, ctx["qb_ids"].get(t)) for t in (h, a)},
            "wind_effect": {t: gs.sides[t].wind_note for t in (h, a)},
            "teams": teams, "players": players, "edges": [e.to_dict() for e in edges]}


# --------------------------------------------------------------------------- markdown

def _fmt_q(q):
    return f"{q['p25']:.0f} / {q['p50']:.0f} / {q['p75']:.0f}"


def render_markdown(rep: dict) -> str:
    L = [f"# Week {rep['week']} Sunday slate breakdown ({rep['slate_date']})", "",
         f"Built {rep['created_at']} from data through {rep['max_data_ts']} (every source stamped before the "
         f"first kickoff). {rep['n_sims']} play-by-play sims per game. Floor / median / ceiling = 25th / 50th / "
         f"75th percentile.", "",
         "**How to read the tags.** A tag without \"(unproven)\" comes from a causal edge that beat a control group "
         "out of sample and is allowed to move the sim. \"(unproven)\" means the mechanism is real in the data we "
         "have but has not held up held-out yet, so it explains the matchup and does not change the numbers.", "",
         "**Edge reliability right now:** " + rep["reliability_line"], "",
         "**Book blend.** Where a FanDuel main line is saved, `blend` = 20% sim median + 80% line for receiving "
         "yards (15% / 25% for rushing / passing). Fit on weeks 6-9, scored once on weeks 10-13: receiving-yard MAE "
         "22.00 vs the line's 22.16 (gain 0.17 yd, 90% CI 0.01-0.31). Rushing gain is not significant. Passing has "
         "only n=24. The sim on its own does not beat the line.", ""]
    for g in rep["games"]:
        h, a = g["home"], g["away"]
        L += [f"## {a} @ {h}", ""]
        wx = g.get("weather") or {}
        if wx:
            L.append(f"**Weather:** {wx.get('note')}; wind {wx.get('wind_mph_max')} mph, gust {wx.get('gust_mph_max')} mph, "
                     f"temperature low {wx.get('temperature_f_min')} F, precipitation chance {wx.get('precipitation_chance_pct_max')}%. "
                     f"Adjustment eligibility: {wx.get('production_adjustment')}; point-in-time check: "
                     f"{wx.get('point_in_time_validated')}. Other weather fields are context only.")
            L.append("")
        sp = g["spread_for"]
        line = f"{h} {sp.get(h, 0):+.1f}, total {g['total']}" if sp else "no market line stored"
        L += ["### Game script and drive sustainability", ""]
        L.append(f"- Market: {line}. Wind: {g['wind_mph'] if g['wind_mph'] is not None else 'n/a'} mph "
                 f"({g['weather_note']}).")
        for t in (a, h):
            T = g["teams"][t]
            m = T["mechanisms"]
            L.append(f"- {t}: sim points {_fmt_q(T['points'])} (market implied {T['implied_total_market']}), "
                     f"plays {_fmt_q(T['plays'])}, 3rd-down conv {m['third_down_conv']['mean']:.0%}, "
                     f"three-and-out rate {m['three_and_out_rate']['mean']:.0%}.")
            if g["wind_effect"].get(t):
                L.append(f"  - Wind effect applied to {t} passing: {g['wind_effect'][t]}.")
        L += ["", "### Trench, blitz and QB pressure battle", ""]
        for t in (a, h):
            m = g["teams"][t]["mechanisms"]
            L.append(f"- {t} offense ({g['qbs'][t]}): {g['clash'][t]} Sim: faces 5+ on "
                     f"{m['blitz_rate_faced']['mean']:.0%} of dropbacks, sack/hit {m['pressure_rate']['mean']:.0%}, "
                     f"sacks {_fmt_q(m['sacks'])}.")
        L += ["", "### Spatial and route matchup edges", ""]
        for t in (a, h):
            z = ", ".join(f"{k} {v:.0%}" for k, v in g["teams"][t]["top_zones"])
            m = g["teams"][t]["mechanisms"]
            L.append(f"- {t} target zones in sim: {z}. Short/behind-LOS share of throws under stress "
                     f"{m['short_share_under_stress']['mean']:.0%}.")
        sp_edges = [e for e in g["edges"] if e["kind"] in ("spatial_breakout", "spatial_fade", "checkdown_volume")]
        for e in sp_edges:
            L.append(f"  - {e['subject_name']} ({e['team']}): {e['cause']}; {e['mechanism']}. "
                     f"[{e['status']}, n={e['n']}, held-out: {e['held_out']}]")
        L += ["", "### Player projections and takeaways", "",
              "| Player | Pos | Line (P25 / P50 / P75) | Season avg | FanDuel line -> blend | Tags | Why |",
              "|---|---|---|---|---|---|---|"]
        for p in sorted(g["players"], key=lambda r: (r["team"], -(r.get("pass_yds", {}).get("mean", 0) * 10
                                                                 + r["rec_yds"]["mean"] + r["rush_yds"]["mean"]))):
            if "pass_yds" in p:
                proj = f"pass {_fmt_q(p['pass_yds'])}; rush {_fmt_q(p['rush_yds'])}"
                avg = p["season_mean"].get("pass_yds")
            elif p["pos"] == "RB" or p["carries"]["mean"] > p["targets"]["mean"]:
                proj = f"rush {_fmt_q(p['rush_yds'])}; rec {_fmt_q(p['rec_yds'])}"
                avg = p["season_mean"].get("rush_yds")
            else:
                proj = f"rec yds {_fmt_q(p['rec_yds'])}; catches {_fmt_q(p['receptions'])}"
                avg = p["season_mean"].get("rec_yds")
            if p["rec_yds"]["mean"] + p["rush_yds"]["mean"] + p.get("pass_yds", {}).get("mean", 0) < 8:
                continue
            why = " ".join(p["why"])[:300] or "Usage-driven: no matchup edge fired."
            fdl = "; ".join(f"{k.split('_')[0]} {v['line']} -> {v['book_blend']}" for k, v in (p.get("fanduel") or {}).items())
            L.append(f"| {p['name']} ({p['team']}) | {p['pos'] or ''} | {proj} | "
                     f"{avg if avg is not None else ''} | {fdl} | {', '.join(p['tags'])} | {why} |")
        L.append("")
    L += ["## What this system cannot see", ""]
    for k, v in rep["unobservable"].items():
        L.append(f"- {k}: {v}")
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------- entry point

def _reliability_line(rel_json: dict) -> str:
    if not rel_json:
        return "no backtest file; every edge is unproven."
    parts = []
    for k, v in rel_json.get("edge_types", {}).items():
        h = v["held_out"]
        parts.append(f"{k} {v['held_out_verdict']} (held-out n={h.get('n')}, lift {h.get('lift')})")
    return "; ".join(parts) + "."


def generate_sunday_breakdown(week: int, slate_date: str, *, n_sims: int = 2000, as_of=None,
                              weather_path: str | None = None, out_dir: str | None = None, store: bool = True,
                              seed: int = 14, game_ids: list | None = None) -> dict:
    g = D.games()
    games = g[(g.season == 2026) & (g.week == week) & (g.gameday == slate_date)]
    if game_ids:
        games = games[games.game_id.isin(game_ids)]
    if games.empty:
        raise ValueError(f"no games on {slate_date} in week {week}")
    now = pd.Timestamp(datetime.now(timezone.utc))
    if as_of is None:
        games = games[games.kickoff_ts > now + pd.Timedelta(minutes=1)]   # live run: only games not started yet
        if games.empty:
            raise ValueError(f"every game on {slate_date} has already kicked off")
    first = games.kickoff_ts.min()
    as_of = pd.Timestamp(as_of) if as_of is not None else min(now, first - pd.Timedelta(minutes=1))
    as_of = as_of.tz_localize("UTC") if as_of.tzinfo is None else as_of
    if not as_of < first:
        raise ValueError(f"as_of {as_of} is not before the first kickoff {first}")
    # Enforce recall inside the callable itself, so direct Python callers cannot bypass the CLI gate.
    from ghost6.recall import allowed as recall_allowed, guard as recall_guard
    recall_receipts = recall_guard("sim.sunday_slate_engine", list(games.game_id), as_of, out_dir=out_dir)
    eligible_ids = recall_allowed(recall_receipts, mode="research_only")  # audit mode never admits blocked games here
    games = games[games.game_id.isin(eligible_ids)]
    blocked_ids = [r["game_id"] for r in recall_receipts if r["state"] == "BLOCKED"]
    if games.empty:
        raise ValueError(f"mandatory pregame recall blocked every selected game: {blocked_ids}")
    first = games.kickoff_ts.min()
    if not as_of < first:
        raise ValueError(f"as_of {as_of} is not before the first eligible kickoff {first}")
    bp = Blueprint.build(as_of)
    pools = Pools(bp.as_of)
    weather = json.load(open(weather_path)) if weather_path else None
    roster = roster_status(as_of, week)
    status = dict(zip(roster.gsis_id, roster.status))
    rteam = dict(zip(roster.gsis_id, roster.team))
    rel_path = os.path.join(REPO, "reasoning", "edge_reliability.json")
    rel_json = json.load(open(rel_path)) if os.path.exists(rel_path) else {}
    try:
        from sim.backtest import fanduel_lines
        fd = fanduel_lines()
        fd = fd[fd.game_id.isin(games.game_id)]
        fdmap = {(r.game_id, r.gsis_id, r.market): float(r.line) for r in fd.itertuples()}
    except Exception:  # no saved props: blend column is left empty
        fdmap = {}
    bw = json.load(open(os.path.join(REPO, "sim", "blend_weights.json")))["weights"]
    mk = {"pass_yds": "player_passing_yards", "rush_yds": "player_rushing_yards", "rec_yds": "player_receiving_yards"}
    reports = []
    created = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for i, row in enumerate(games.sort_values(["kickoff_ts", "game_id"]).to_dict("records")):
        bp.check_before(row["kickoff_ts"])
        ctx = game_ctx(row, bp)
        wind, f, note = _weather_for(weather, row["game_id"], row["kickoff_ts"])
        weather_evidence = _weather_evidence(weather, row["game_id"], f, note, bp.recall("weather"),
                                             kickoff=row["kickoff_ts"])
        if wind is not None:
            ctx["wind_mph"], ctx["indoor"] = wind, note == "indoor"
        else:
            ctx["wind_mph"] = None
        teams = {ctx["home"], ctx["away"]}
        ctx["absent"] = {pid for pid, p in bp.layers["players"].items()
                         if p["team"] in teams and status.get(pid) in OUT_STATUSES}
        ctx["moved_out"] = {pid for pid, p in bp.layers["players"].items()
                            if p["team"] in teams and pid in rteam and rteam[pid] != p["team"]}
        edges = reason_game(bp, ctx)
        for e in edges:
            e.baseline = _baseline(bp, e.subject, e.effect_stat)
        gs, box, team = _simulate(bp, ctx, edges, pools, n_sims, seed + i)
        rep = _game_report(bp, row, ctx, edges, gs, box, team, note, weather_evidence)
        for p in rep["players"]:
            for stat in ("pass_yds", "rush_yds", "rec_yds"):
                line = fdmap.get((row["game_id"], p["gsis"], mk[stat]))
                if line is not None and stat in p:
                    p.setdefault("fanduel", {})[stat] = {"line": line, "book_blend": round(
                        bw[stat] * p[stat]["p50"] + (1 - bw[stat]) * line, 1)}
        reports.append(rep)
    out = {"schema": "sunday-breakdown/1", "week": week, "slate_date": slate_date, "created_at": created,
           "as_of": bp.as_of, "max_data_ts": bp.max_data_ts, "n_sims": n_sims,
           "execution_class": "research_only", "projection_ready": False,
           "learning_recall": {"receipts": [{"game_id": r["game_id"], "receipt_id": r.get("receipt_id"),
                                                "state": r["state"], "blockers": r.get("blockers", [])}
                                               for r in recall_receipts],
                                "blocked_games": blocked_ids,
                                "all_selected_games_eligible": not blocked_ids},
           "roster_pull": roster["pulled"].iloc[0] if len(roster) else None,
           "weather_retrieved_utc": (weather or {}).get("retrieved_utc"),
           "blueprint_sources": bp.sources, "reliability_line": _reliability_line(rel_json),
           "unobservable": {**bp.layers["unobservable"], **NOT_MEASURABLE}, "games": reports}
    if store:
        store_theses(out)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        json.dump(out, open(os.path.join(out_dir, f"breakdown_wk{week}.json"), "w"), indent=1, default=str)
        open(os.path.join(out_dir, f"BREAKDOWN_WK{week}.md"), "w").write(render_markdown(out))
        stamp = out["created_at"].replace(":", "").replace("+0000", "Z")
        open(os.path.join(out_dir, f"BREAKDOWN_WK{week}_{stamp}.md"), "w").write(render_markdown(out))
    return out


def store_theses(rep: dict, root: str = THESES) -> list[str]:
    """Write one thesis per game; refuses any game whose kickoff is not after created_at and max_data_ts."""
    paths = []
    created = pd.Timestamp(rep["created_at"])
    for g in rep["games"]:
        k = pd.Timestamp(g["kickoff_ts"])
        if not (pd.Timestamp(rep["max_data_ts"]) < k and created < k):
            continue                                   # retro runs are never stored as pre-game theses
        wx = g.get("weather") or {}
        if wx.get("retrieved_at") and not (pd.Timestamp(wx["retrieved_at"]) < k):
            continue                                   # do not preserve a post-kickoff forecast as pregame evidence
        d = os.path.join(root, f"2026_wk{rep['week']:02d}")
        os.makedirs(d, exist_ok=True)
        thesis = {"schema": "blueprint-thesis/1", "game_id": g["game_id"], "kickoff_ts": g["kickoff_ts"],
                  "created_at": rep["created_at"], "as_of": rep["as_of"], "max_data_ts": rep["max_data_ts"],
                  "teams": g["teams"], "edges": g["edges"], "clash": g["clash"],
                  "weather": g.get("weather", {}),
                  "players": [{k: p[k] for k in ("gsis", "name", "team", "pos", "tags", "pass_yds", "rush_yds",
                                                 "rec_yds", "receptions", "targets") if k in p}
                              for p in g["players"]]}
        path = os.path.join(d, f"{g['game_id']}.{rep['created_at'].replace(':', '')}.json")
        json.dump(thesis, open(path, "w"), indent=1, default=str)
        paths.append(path)
    return paths


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--date", required=True)
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--weather")
    ap.add_argument("--as-of")
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-store", action="store_true")
    a = ap.parse_args(argv)
    rep = generate_sunday_breakdown(a.week, a.date, n_sims=a.n, as_of=a.as_of, weather_path=a.weather,
                                    out_dir=a.out, store=not a.no_store)
    print(f"{len(rep['games'])} games -> {a.out}/BREAKDOWN_WK{a.week}.md")


if __name__ == "__main__":
    raise SystemExit(main())

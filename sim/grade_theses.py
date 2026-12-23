"""Post-game grader for blueprint theses + the Domain Intelligence Grader.

For every stored pre-game thesis whose game has play-by-play now, this checks
whether the predicted MECHANISMS happened, not just the box score:

- trench / blitz: 5+ rush rate faced, sack-or-hit rate, sacks
- checkdown: short (behind LOS or 0-9 air yards) share of throws under stress
- drive sustainability: 3rd-down conversion, three-and-out rate, offensive plays
- scoring: team points
- player lines: did the stat land inside the P25-P75 band
- causal edges: did the subject move the predicted way vs his trailing mean

A mechanism "occurred as predicted" when the observed value is inside the
sim's P25-P75 band (expected ~50% if the sim's spread is honest). Each grade
is appended once to data/historical/blueprint_ledger/mechanism_grades.jsonl
(append-only; raw data is never rewritten). Live edge grades feed straight
back into the reasoner's reliability (reasoning.matchup_reasoner.load_reliability),
and domain_grades.json summarises how good each domain is so far.

    python -m sim.grade_theses --week 14
"""
from __future__ import annotations

import argparse
import glob
import json
import os
from collections import defaultdict
from datetime import datetime, timezone

import pandas as pd

from analytics import pit_data as D
from reasoning.matchup_reasoner import LEDGER_FILE

THESES = os.path.join(D.REPO, "data", "historical", "blueprint_ledger", "theses")
DOMAIN_FILE = os.path.join(D.REPO, "data", "historical", "blueprint_ledger", "domain_grades.json")
MECH_DOMAIN = {"blitz_rate_faced": "trench_blitz", "pressure_rate": "trench_blitz", "sacks": "trench_blitz",
               "short_share_under_stress": "checkdown", "third_down_conv": "drive_sustainability",
               "three_and_out_rate": "drive_sustainability", "plays": "drive_sustainability", "points": "scoring"}
EDGE_DOMAIN = {"blitz_beater": "trench_blitz", "blitz_struggler": "trench_blitz",
               "four_man_vs_slow_qb": "trench_blitz", "checkdown_volume": "checkdown",
               "spatial_breakout": "spatial", "spatial_fade": "spatial", "wind_cap": "weather",
               "script_limited_rb": "script", "script_boost_rb": "script", "drive_sustain": "drive_sustainability"}


def observed_mechanisms(plays_g: pd.DataFrame, team: str, points: float | None) -> dict:
    o = plays_g[(plays_g.posteam == team) & plays_g.play_type.isin(["pass", "run"])]
    db = o[o.is_db]
    ch = db[db.charted]
    stress = o[o.is_att & (o.pressure | o.blitz5.fillna(False))]
    third = o[o.down.isin([3, 4])]
    drives = o.groupby("fixed_drive").agg(fd=("first_down", "sum"), res=("fixed_drive_result", "last"))
    return {"blitz_rate_faced": float(ch.blitz5.mean()) if len(ch) else None,
            "pressure_rate": float(db.pressure.mean()) if len(db) else None,
            "sacks": float(db.sack.fillna(0).sum()),
            "short_share_under_stress": float((stress.air_yards <= 9).mean()) if len(stress) else None,
            "third_down_conv": float(third.first_down.fillna(0).mean()) if len(third) else None,
            "three_and_out_rate": float(((drives.fd == 0) & (drives.res == "Punt")).mean()) if len(drives) else None,
            "plays": float(len(o)), "points": points}


def _grade_weather_observation(weather_evidence: dict, observed: dict, kickoff=None) -> list[dict]:
    rows = []
    retrieved = weather_evidence.get("retrieved_at")
    if not weather_evidence.get("point_in_time_validated") or not retrieved or kickoff is None:
        return rows
    retrieved_ts, kickoff_ts = pd.Timestamp(retrieved), pd.Timestamp(kickoff)
    retrieved_ts = retrieved_ts.tz_localize("UTC") if retrieved_ts.tzinfo is None else retrieved_ts
    kickoff_ts = kickoff_ts.tz_localize("UTC") if kickoff_ts.tzinfo is None else kickoff_ts
    if not retrieved_ts < kickoff_ts:
        return rows
    if weather_evidence.get("indoor") is False:
        predicted, actual = weather_evidence.get("wind_mph_max"), observed.get("wind_mph")
        if predicted is not None and actual is not None:
            p_hi, o_hi = float(predicted) >= 15, float(actual) >= 15
            rows.append({"metric": "wind_15_mph_threshold", "predicted": p_hi, "observed": o_hi,
                         "hit": p_hi == o_hi, "error": abs(float(predicted) - float(actual))})
    chance, precip = weather_evidence.get("precipitation_chance_pct_max"), observed.get("precipitation")
    if chance is not None and precip is not None:
        probability = max(0.0, min(1.0, float(chance) / 100.0))
        outcome = bool(precip)
        rows.append({"metric": "precipitation_brier", "predicted_probability": probability,
                     "observed": outcome, "brier_score": (probability - float(outcome)) ** 2})
    return rows


def observed_weather(plays_g: pd.DataFrame) -> dict:
    """Return available game-level observed weather; never replace missing values with zero."""
    out = {}
    for col, key in (("wx_wind", "wind_mph"), ("wx_temp", "temperature_f"), ("wx_precip", "precipitation")):
        if col not in plays_g:
            continue
        values = plays_g[col].dropna()
        if len(values):
            value = values.iloc[0]
            out[key] = bool(value) if key == "precipitation" else float(value)
    if "indoor" in plays_g and plays_g.indoor.notna().any():
        out["indoor"] = bool(plays_g.indoor.dropna().iloc[0])
    return out


def _graded_keys(ledger: str) -> set:
    if not os.path.exists(ledger):
        return set()
    return {json.loads(l)["key"] for l in open(ledger) if l.strip()}


def grade_week(week: int, *, root: str = THESES, ledger: str = LEDGER_FILE, now=None) -> list[dict]:
    now = pd.Timestamp(now or datetime.now(timezone.utc))
    now = now.tz_localize("UTC") if now.tzinfo is None else now
    plays = D.plays_2026()
    games = D.games().set_index("game_id")
    from analytics.learning_blueprint import player_games
    done = _graded_keys(ledger)
    new = []
    files = sorted(glob.glob(os.path.join(root, f"2026_wk{week:02d}", "*.json")))
    newest = {}
    for f in files:                      # grade only the newest pre-kickoff thesis per game (e.g. post-inactives)
        newest[os.path.basename(f).split(".")[0]] = f
    for f in sorted(newest.values()):
        th = json.load(open(f))
        gid = th["game_id"]
        pg = plays[plays.game_id == gid]
        if pg.empty or not (pd.Timestamp(th["created_at"]) < pd.Timestamp(th["kickoff_ts"])):
            continue
        if not (pg.avail_ts.max() <= now):
            continue                       # game not final yet
        g = games.loc[gid]
        score = {D.TEAM_ALIAS.get(g.home_team, g.home_team): g.home_score,
                 D.TEAM_ALIAS.get(g.away_team, g.away_team): g.away_score}
        base = {"thesis": os.path.basename(f), "game_id": gid, "graded_at": now.isoformat(), "source": "live",
                "thesis_created_at": th["created_at"], "kickoff_ts": th["kickoff_ts"]}
        weather_forecast = th.get("weather") or {}
        actual_weather = observed_weather(pg)
        for wx in _grade_weather_observation(weather_forecast, actual_weather, th["kickoff_ts"]):
            key = f"{base['thesis']}|weather|{wx['metric']}"
            if key in done:
                continue
            row = {**base, "key": key, "kind": f"weather:{wx['metric']}", "domain": "weather",
                   "subject": gid, **wx, "forecast_retrieved_at": weather_forecast.get("retrieved_at"),
                   "forecast_source": weather_forecast.get("source"),
                   "forecast_source_url": weather_forecast.get("source_url"),
                   "actual_weather_source": "nflverse PBP weather fields",
                   "actual_data_available_at": str(pg.avail_ts.max()), "source": "live"}
            new.append(row)
        for team, T in th["teams"].items():
            obs = observed_mechanisms(pg, team, None if pd.isna(score.get(team)) else float(score[team]))
            for mech, val in obs.items():
                pred = T["points"] if mech == "points" else T["plays"] if mech == "plays" else \
                    T["mechanisms"].get(mech)
                if pred is None or val is None:
                    continue
                key = f"{base['thesis']}|{team}|{mech}"
                if key in done:
                    continue
                row = {**base, "key": key, "kind": f"mech:{mech}", "domain": MECH_DOMAIN[mech], "subject": team,
                       "predicted": pred, "observed": round(val, 4),
                       "in_band": bool(pred["p25"] <= val <= pred["p75"]), "hit": None}
                new.append(row)
        box = player_games(pg)
        for p in th["players"]:
            stat = "pass_yds" if "pass_yds" in p else ("rush_yds" if p.get("pos") == "RB" else "rec_yds")
            r = box[box.gsis == p["gsis"]]
            if not len(r) or stat not in p:
                continue
            key = f"{base['thesis']}|{p['gsis']}|{stat}"
            if key in done:
                continue
            val = float(r[stat].iloc[0])
            new.append({**base, "key": key, "kind": f"player:{stat}", "domain": "player_lines",
                        "subject": p["gsis"], "name": p["name"], "predicted": p[stat], "observed": val,
                        "in_band": bool(p[stat]["p25"] <= val <= p[stat]["p75"]), "hit": None, "tags": p.get("tags")})
        for e in th["edges"]:
            stat, b = e["effect_stat"], e.get("baseline")
            if b is None:
                continue
            if stat == "plays":
                act = float(len(pg[(pg.posteam == e["subject"]) & pg.play_type.isin(["pass", "run"])]))
            else:
                r = box[box.gsis == e["subject"]]
                if not len(r):
                    continue
                act = float(r[stat].iloc[0])
            key = f"{base['thesis']}|edge|{e['kind']}|{e['subject']}"
            if key in done or act == b:
                continue
            new.append({**base, "key": key, "kind": e["kind"], "domain": EDGE_DOMAIN.get(e["kind"], "other"),
                        "subject": e["subject"], "name": e["subject_name"], "predicted": {"direction": e["direction"],
                        "baseline": b}, "observed": act, "hit": bool((act - b) * e["direction"] > 0),
                        "status_at_thesis": e["status"], "weight_at_thesis": e["weight"]})
    if new:
        os.makedirs(os.path.dirname(ledger), exist_ok=True)
        with open(ledger, "a") as fh:
            for r in new:
                fh.write(json.dumps(r, default=str) + "\n")
    return new


def domain_grades(ledger: str = LEDGER_FILE, out: str = DOMAIN_FILE) -> dict:
    rows = [json.loads(l) for l in open(ledger)] if os.path.exists(ledger) else []
    agg = defaultdict(lambda: {"band_n": 0, "band_hits": 0, "edge_n": 0, "edge_hits": 0,
                               "weather_brier_n": 0, "weather_brier_sum": 0.0,
                               "weather_threshold_n": 0, "weather_threshold_hits": 0})
    for r in rows:
        if r.get("source") != "live":
            continue
        a = agg[r["domain"]]
        if r.get("in_band") is not None:
            a["band_n"] += 1
            a["band_hits"] += int(r["in_band"])
        if r.get("hit") is not None:
            a["edge_n"] += 1
            a["edge_hits"] += int(r["hit"])
        if r.get("brier_score") is not None:
            a["weather_brier_n"] += 1
            a["weather_brier_sum"] += float(r["brier_score"])
        if r.get("metric") == "wind_15_mph_threshold" and r.get("hit") is not None:
            a["weather_threshold_n"] += 1
            a["weather_threshold_hits"] += int(bool(r["hit"]))
    res = {"schema": "domain-intelligence/1", "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "note": "band rate should sit near 0.50 (P25-P75); edge rate must beat its backtest control to count",
           "domains": {}}
    for d, a in sorted(agg.items()):
        res["domains"][d] = {**a, "weather_brier": round(a["weather_brier_sum"] / a["weather_brier_n"], 4)
                             if a["weather_brier_n"] else None,
                             "weather_threshold_accuracy": round(a["weather_threshold_hits"] / a["weather_threshold_n"], 3)
                             if a["weather_threshold_n"] else None,
                             "band_rate": round(a["band_hits"] / a["band_n"], 3) if a["band_n"] else None,
                             "edge_rate": round(a["edge_hits"] / a["edge_n"], 3) if a["edge_n"] else None,
                             "verdict": ("too_small" if a["band_n"] + a["edge_n"] < 30 else
                                         "bands_too_narrow" if a["band_n"] and a["band_hits"] / a["band_n"] < 0.4 else
                                         "bands_too_wide" if a["band_n"] and a["band_hits"] / a["band_n"] > 0.6 else
                                         "calibrated")}
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(res, open(out, "w"), indent=1)
    return res


def thesis_weeks(root: str = THESES) -> list[int]:
    return sorted(int(os.path.basename(d).split("_wk")[1]) for d in glob.glob(os.path.join(root, "2026_wk*")) if os.path.isdir(d))


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--week", type=int)
    g.add_argument("--all-weeks", action="store_true",
                   help="every week that has theses; already-graded keys are skipped, so a late final is never stranded "
                        "when the next week's theses appear")
    a = ap.parse_args(argv)
    new = [r for wk in (thesis_weeks() if a.all_weeks else [a.week]) for r in grade_week(wk)]
    res = domain_grades()
    print(f"{len(new)} new grades")
    print(json.dumps(res["domains"], indent=1))


if __name__ == "__main__":
    main()

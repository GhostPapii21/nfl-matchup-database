"""Everything after the pre-projection gate: the frozen analyst forecast, the reading of the three simulations,
reconciliation and certification, resilience, pricing, exposure, the decision score, eligibility and the slip step.

A probability here is an estimate that has not beaten the sportsbooks in testing. It is labelled UNVALIDATED until the
calibration record says otherwise, and nothing UNVALIDATED can become an eligible pick.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import numpy as np

from engines.intelligence import model as M
from engines.intelligence.contract import After as A, digest
from engines.intelligence.facts import _r
from engines.intelligence.stages import APPROVED, POOL, _be, _nm, _utc, main_line, price_rows, quant
from rico_slips import eligibility as E, exposure as X

SIM = {"targets": "targets", "receptions": "receptions", "rec_yds": "rec_yds", "carries": "rush_att", "rush_yds": "rush_yds", "rush_rec_yds": "rush_rec_yds", "pass_att": "pass_att", "pass_yds": "pass_yds"}
SCRIPTS = {"competitive": lambda m: np.abs(m) <= 7, "leading": lambda m: m >= 8, "trailing": lambda m: m <= -8, "blowout_leading": lambda m: m >= 14, "blowout_trailing": lambda m: m <= -14}
GRID = (.05, .1, .15, .2, .25, .5, .75, .8, .85, .9, .95)
DIMENSIONS = ("game_script_compatibility", "coaching_compatibility", "opportunity_sufficiency", "opportunity_stability", "matchup_efficiency", "production_requirement_realism", "historical_supporting_evidence", "historical_counterevidence",
              "simulation_agreement", "scenario_resilience", "probability_calibration", "price_quality", "data_completeness", "portfolio_exposure", "shared_failure_mechanisms")
CONSUMED = {"historical_recall": "read; no lesson is authorized to change a number unless listed", "team_personnel": "active players, starting quarterback and recent team volume", "environment": "read; weather effect not proven to improve the forecast",
            "positional_defense": "read; matchup effect not proven", "tactical_v5": "read; explains who works in weak zones", "rushing_v4": "read; explains lane fit", "situational_football": "read; possession and red-zone context", "breakout_environment": "hypotheses tested against the simulations later",
            "game_script": "read; used for stress tests only", "coaching_decisions": "read; tendencies not proven to predict", "opportunity": "player volume distributions: the forecast is drawn from these", "game_randomness_intelligence": "width of the plausible range",
            "production_requirements": "thresholds and prices to evaluate", "historical_counterevidence": "challenges carried to the decision stage"}


def analyst(c, up):
    """The forecast, written before any simulation is read. It is never edited afterwards."""
    rows = []
    for t in c.teams:
        for pid, p in c.live["teams"][t]["players"].items():
            for m, arr in M.markets_of(p).items():
                if m in ("targets", "receptions", "rec_yds") and p["pos"] == "QB":
                    continue
                rows.append({"player_id": pid, "player": _nm(c, pid), "team": t, "position": p["pos"], "market": m, **quant(arr), "pmf_tail": {str(q): _r(np.quantile(arr, q), 1) for q in GRID}})
    val = c.valid
    return {"model": M.VERSION, "draws": len(c.live["margin_home"]), "components_that_change_numbers": val["applied"], "component_verdicts": val["components"], "validation_sha256": val.get("sha256"),
            "consumed": {k: {"how": v, "output_hash": digest(up[k])} for k, v in CONSUMED.items()}, "authorized_lessons": up["historical_recall"]["authorized"], "projections": rows, "frozen_before_simulations": True, "projection_ready": False}


# --- reading the simulations ------------------------------------------------------------------------------------

def _load(d, name):
    for p in (Path(d) / name, Path(d) / (name + ".gz")):
        if p.is_file():
            return json.loads(gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes())
    return None


def curve(rec, keys):
    """Quantile points of one record, rising, for interpolation."""
    pts = sorted({(q, float(rec[k])) for q, k in keys if rec.get(k) is not None})
    return pts if len(pts) >= 5 else None


def p_above(rec, line, exact=()):
    """Chance of finishing above `line`: the engine's own number when it published one, else read between quantiles."""
    for th, p in exact:
        if abs(th - line) < 1e-9:
            return float(p), "published"
    keys = [(int(k[1:]) / 100, k) for k in rec if k[0] == "p" and k[1:].isdigit()] + [(.5, "median")] * ("median" in rec)
    pts = curve(rec, keys)
    if not pts:
        return None, "none"
    q, v = np.array(pts).T
    v = np.maximum.accumulate(v) + np.arange(len(v)) * 1e-6
    at = float(np.interp(line, v, q, left=q[0] * .5, right=1 - (1 - q[-1]) * .5))
    return 1 - at, "read between quantiles"


def read_sims(game_id, folder, result):
    """{(player_id, market): {method: {"dist":…, "scenarios": {name: dist}}}} plus which methods truly ran."""
    out, ran = {}, {m: bool(r.get("met_trials")) for m, r in ((result or {}).get("independent_methods") or {}).items()}
    v7, sp = _load(folder, f"{game_id}.sim_v7.json"), _load(folder, f"{game_id}.sp.json")
    back = {v: k for k, v in SIM.items()}
    for r in (v7 or {}).get("unconditional_records", []):
        if r.get("execution_status") == "OK" and r["method"] in ("mc", "gr") and r.get("player_id") and r["market"] in back:
            ex = [(x["threshold"], x["probability"]) for x in r.get("audit_threshold_probabilities") or [] if isinstance(x, dict) and x.get("probability") is not None]
            out.setdefault((r["player_id"], back[r["market"]]), {}).setdefault(r["method"], {}).update(dist=r["distribution"], exact=ex)
    for r in (v7 or {}).get("records", []):
        if r.get("execution_status") == "OK" and r["method"] == "gr" and r.get("player_id") and r["market"] in back:
            out.setdefault((r["player_id"], back[r["market"]]), {}).setdefault("gr", {}).setdefault("scenarios", {})[r["scenario"]] = r["distribution"]
    for r in (sp or {}).get("records", []):
        if r["mode"] == "matchup" and r.get("player_id") and r["market"] in back:
            e = out.setdefault((r["player_id"], back[r["market"]]), {}).setdefault("sp", {})
            if r["scenario"] == "unconditional":
                e.update(dist=r["distribution"], exact=[])
            else:
                e.setdefault("scenarios", {})[r["scenario"]] = r["distribution"]
    return out, ran


def simulations(c, up, result, folder):
    c.sims, c.ran = read_sims(c.game_id, folder, result)
    v7 = _load(folder, f"{c.game_id}.sim_v7.json") or {}
    rec = _load(folder, f"{c.game_id}.sp_receipt.json") or {}
    meta = v7.get("meta") or {}
    m = {}
    for k in ("mc", "gr", "sp"):
        r = ((result or {}).get("independent_methods") or {}).get(k) or {}
        m[k] = {"status": "COMPLETE" if r.get("met_trials") else "INCOMPLETE", "engine": r.get("engine"), "iterations": r.get("trials") or r.get("accepted_trials_by_scenario"), "scenarios": sorted(r.get("accepted_trials_by_scenario") or next(iter((r.get("script_frequency") or {}).values()), {})),
                "refusals": r.get("engine_status") or {}, "seed": rec.get("seed") if k == "sp" else next((x["seed"] for x in v7.get("records", []) if x["method"] == k and x.get("seed") is not None), None), "players_markets": sum(k in v for v in c.sims.values())}
    miss = [f"{k} did not complete 100,000 games" for k, v in m.items() if v["status"] != "COMPLETE"]
    data = {"methods": m, "failures": (result or {}).get("failures") or ([] if result else ["simulations were not run"]), "intelligence_binding": meta.get("intelligence_chain") or {"status": "NOT_RECORDED"},
            "inputs_read_by_the_engines": ["board market line", "coverage and defense tables", "weather", "roster and quarterback evidence", "play-by-play through the pinned week"],
            "not_read_by_the_engines": "The engines keep their own validated opportunity models. The stage outputs above gate them and are compared with them; they do not overwrite engine inputs, because no such change has been validated.",
            "probabilities_calibrated": False}
    return data, miss


def reconcile(c, up):
    """Four forecasts side by side, and the certification verdict for every player and market."""
    rows, req = [], {(r["player_id"], r["market"]): r for r in up["production_requirements"]["players"]}
    blocked = [f"{k}: {'; '.join(v)}" for k, v in c.stage_blockers.items()]
    critical = [f"{k}: {v}" for k, v in c.critical.items()]
    opp = {p["player_id"]: p for t in c.teams for p in up["opportunity"]["teams"][t]["players"]}
    for a in up[A.ANALYST.value]["projections"]:
        k = (a["player_id"], a["market"])
        s = c.sims.get(k, {})
        med = {"analyst": a["median"], **{m: _r(s[m]["dist"].get("median", s[m]["dist"].get("p50")), 1) for m in ("mc", "gr", "sp") if (s.get(m) or {}).get("dist")}}
        mean = {"analyst": a["mean"], **{m: _r(s[m]["dist"].get("mean"), 1) for m in ("mc", "gr", "sp") if (s.get(m) or {}).get("dist")}}
        three = [v for m, v in mean.items() if m != "analyst" and v is not None]
        center = float(np.mean(three)) if three else None
        width = max((a["p90"] - a["p10"]), 1e-9)
        spread = (max([*three, a["mean"]]) - min([*three, a["mean"]])) / width if three else None
        why = []
        if center is not None and spread > .35:
            o = opp.get(a["player_id"]) or {}
            vol = {"targets": "targets", "receptions": "targets", "rec_yds": "targets", "carries": "carries", "rush_yds": "carries", "rush_rec_yds": "carries"}.get(a["market"])
            eng = [(s2.get(m) or {}).get("dist", {}).get("mean") for s2 in [c.sims.get((a["player_id"], vol), {})] for m in ("mc", "gr", "sp")] if vol else []
            eng = [x for x in eng if x is not None]
            mine = (o.get(vol) or {}).get("mean") if vol else None
            if eng and mine is not None and abs(np.mean(eng) - mine) > .2 * max(mine, 1):
                why.append(f"opportunity: engines expect {np.mean(eng):.1f} {vol}, the analyst model {mine:.1f}")
            else:
                why.append("efficiency: volumes are close, yards per chance are not")
            if len(three) == 3 and max(three) - min(three) > .35 * width:
                why.append("the three simulations disagree with each other")
        done = [m for m in ("mc", "gr", "sp") if m in med and c.ran.get(m)]
        checks = {"player_and_game_identity": bool(a["player_id"]), "roster_and_availability": not any("team_personnel" in x for x in critical), "game_script_distribution": "game" in up["game_script"], "coaching_intelligence": bool(up["coaching_decisions"].get("teams")),
                  "conserved_opportunity": up["opportunity"]["teams"][a["team"]]["reconciliation"]["holds_in_every_draw"], "efficiency_inputs": k in req, "lesson_recall": not any("historical_recall" in x for x in critical),
                  "three_simulations": len(done) == 3, "valid_distribution": a["p10"] <= a["median"] <= a["p90"], "provenance": True, "no_unproven_adjustment": set(up[A.ANALYST.value]["components_that_change_numbers"]) <= {x for x, v in c.valid["components"].items() if v == "VALIDATED"},
                  "uncertainty_stated": True, "complete_evidence": not blocked, "calibrated_probabilities": False}
        if critical:
            status = "BLOCKED"
        elif not checks["three_simulations"]:
            status = "RESEARCH_ONLY"
        elif all(checks.values()):
            status = "CERTIFIED"
        else:
            status = "PROVISIONAL" if all(v for n, v in checks.items() if n not in ("complete_evidence", "calibrated_probabilities")) else "RESEARCH_ONLY"
        rows.append({"player_id": a["player_id"], "player": a["player"], "team": a["team"], "position": a["position"], "market": a["market"], "median": med, "mean": mean, "simulation_average": _r(center, 1), "analyst_p10_p90": [a["p10"], a["p90"]],
                     "disagreement": _r(spread, 2), "agree": bool(spread is not None and spread <= .35), "explanation": why, "methods_complete": done, "certification": status, "checks": checks, "failed_checks": [n for n, v in checks.items() if not v]})
    count = {s: sum(r["certification"] == s for r in rows) for s in ("CERTIFIED", "PROVISIONAL", "RESEARCH_ONLY", "BLOCKED")}
    brk = []
    for b in up["breakout_environment"]["candidates"]:
        s = c.sims.get((b["player_id"], b["market"]), {})
        p = {m: _r(p_above(s[m]["dist"], b["threshold"] - .5, s[m].get("exact", ()))[0]) for m in ("mc", "gr", "sp") if (s.get(m) or {}).get("dist")}
        if p and b["mechanisms"]:
            brk.append({"player": b["player"], "player_id": b["player_id"], "market": b["market"], "threshold": b["threshold"], "simulated_chance": p, "similar_games": b["comparables"]["hit_rate"], "status": "UNCALIBRATED"})
    return {"rows": rows, "certification_counts": count, "stage_blockers": blocked, "critical_blockers": critical, "validated_ensemble": None, "breakouts_after_simulation": brk, "gate": "Certified needs complete evidence, three finished simulations and calibrated probabilities. No forecast has calibrated probabilities today."}


# --- candidates ---------------------------------------------------------------------------------------------------

def candidates(c, up):
    """Every priced player line at an approved book, with the paired draws that go with it."""
    rows, _ = price_rows(c)
    fc = {(r["player_id"], r["market"]): r for r in up[A.RECONCILIATION.value]["rows"]}
    team = {pid: t for t in c.teams for pid in c.live["teams"][t]["players"]}
    out, mains = [], {}
    for (pid, m, line, side), books in sorted(rows.items(), key=lambda kv: tuple(map(str, kv[0]))):
        if (pid, m) not in fc:
            continue
        if (pid, m) not in mains:
            mains[pid, m] = main_line(rows, pid, m)
        t = team[pid]
        live, stress = c.live["teams"][t]["players"][pid][m], c.stress["teams"][t]["players"][pid][m]
        hit = (lambda a: a > line) if side == "over" else (lambda a: a < line)
        other = rows.get((pid, m, line, "under" if side == "over" else "over")) or {}
        fair = [_be(books[b]) / (_be(books[b]) + _be(other[b])) for b in books if b in other]
        best = min(books, key=lambda b: _be(books[b]))
        out.append({"pick_id": f"{c.game_id}:{pid}:{m}:{side}:{line:g}", "game_id": c.game_id, "player_id": pid, "player": fc[pid, m]["player"], "team": t, "position": fc[pid, m]["position"], "market": m, "line": line, "side": side, "is_main": line == mains[pid, m],
                    "book": best, "american": books[best], "books": books, "break_even": _r(_be(books[best]), 4), "no_vig": _r(np.mean(fair), 4) if fair else None, "quarterback": c.qb[t]["name"], "_hits": hit(stress), "_live": hit(live), "_margin": c.stress["teams"][t]["margin"]})
    return out


def resilience(c, up, cands):
    out = {}
    for p in cands:
        h, m, line, over = p["_hits"], p["_margin"], p["line"], p["side"] == "over"
        x, t = c.stress["teams"][p["team"]]["players"][p["player_id"]], p["team"]
        by = {k: {"chance": _r(h[f(m)].mean()), "share_of_games": _r(f(m).mean())} for k, f in SCRIPTS.items() if f(m).sum() >= 100}
        v = x[p["market"]]
        hit = (lambda a: float((a > line).mean())) if over else (lambda a: float((a < line).mean()))
        base = float(h.mean())
        cut = {"workload_down_20pct": _r(hit(v * .8)), "efficiency_down_10pct": _r(hit(v * .9)) if p["market"] not in ("targets", "carries", "pass_att") else None}
        eng = {}
        for k in ("gr", "sp"):
            for s, d in ((c.sims.get((p["player_id"], p["market"])) or {}).get(k, {}).get("scenarios") or {}).items():
                q, _ = p_above(d, line)
                eng[f"{k}:{s}"] = _r(q if over else 1 - q) if q is not None else None
        vals = [by[k]["chance"] for k in ("competitive", "leading", "trailing") if k in by]
        swing = max(vals) - min(vals) if vals else 0
        be = p["break_even"]
        holds = sum(x >= be for x in vals)
        lead, trail = (by.get("leading") or {}).get("chance", base), (by.get("trailing") or {}).get("chance", base)
        needs = None
        if swing > .12:
            opp = c.opp[t]
            needs = f"{t} leading" if lead > trail else f"{opp} leading"
        o = next(q for q in up["opportunity"]["teams"][t]["players"] if q["player_id"] == p["player_id"])
        long = p["market"] in ("rec_yds", "rush_yds", "rush_rec_yds") and (o["touch_chances"]["mean"] < 6)
        kind = "game-script dependent" if swing > .12 else "needs explosive plays" if long and over else "high ceiling, fragile workload" if (o["volatility"] or 0) > .6 else "strong workload, volatile efficiency" if p["market"] in ("rec_yds", "rush_yds", "rush_rec_yds", "pass_yds") else "stable opportunity"
        out[p["pick_id"]] = {"overall_stress_chance": _r(base), "by_script": by, "engine_scenarios": eng, "sensitivity": cut, "pressure_conditioned": None, "script_swing": _r(swing), "scripts_at_or_above_break_even": f"{holds} of {len(vals)}",
                             "fragile": bool(len(vals) >= 2 and holds < 2) if len(vals) >= 2 else True, "type": kind, "needs": needs, "conditions": ([f"{needs} by 8 or more"] if needs else []) + ([] if not over else [f"at least {line:g} {p['market'].replace('_', ' ')}"])}
    # personnel: what the main pass catcher or runner sitting out does to his teammates
    moved = {}
    for t in c.teams:
        ps = c.live["teams"][t]["players"]
        top = max((i for i in ps if ps[i]["pos"] != "QB"), key=lambda i: ps[i]["targets"].mean() + ps[i]["carries"].mean())
        d = c.draw(c.valid["applied"], n=4000, tag="absence", actives={**c.active, t: [i for i in c.active[t] if i != top]})
        moved[t] = {"without": _nm(c, top), "teammates": {_nm(c, i): {"targets": _r(d["teams"][t]["players"][i]["targets"].mean() - ps[i]["targets"].mean(), 1), "carries": _r(d["teams"][t]["players"][i]["carries"].mean() - ps[i]["carries"].mean(), 1)} for i in d["teams"][t]["players"] if i in ps}}
    return {"picks": out, "if_the_busiest_player_sits": moved, "note": "Chances here come from the stress model with the game script switched on. They test fragility; they are not the forecast. Pressure-conditioned chances are not estimated: no validated input exists."}


def pricing(c, up, cands):
    out, at = {}, (c.prices or {}).get("retrieved_utc")
    age = _r((_utc(c.cutoff) - _utc(at)).total_seconds() / 3600, 2) if at else None
    for p in cands:
        s, est, how = c.sims.get((p["player_id"], p["market"]), {}), {"analyst": float(p["_live"].mean())}, {}
        for m in ("mc", "gr", "sp"):
            if (s.get(m) or {}).get("dist"):
                q, how[m] = p_above(s[m]["dist"], p["line"], s[m].get("exact", ()))
                if q is not None:
                    est[m] = q if p["side"] == "over" else 1 - q
        sims = [v for k, v in est.items() if k != "analyst"]
        e = float(np.mean(sims)) if sims else None
        out[p["pick_id"]] = {"book": p["book"], "american": p["american"], "all_books": p["books"], "retrieved_utc": at, "age_hours": age, "break_even": p["break_even"], "no_vig": p["no_vig"], "estimates": {k: _r(v) for k, v in est.items()}, "read_method": how, "estimated_chance": _r(e),
                             "range_across_methods": [_r(min(est.values())), _r(max(est.values()))], "calibration_status": "UNVALIDATED", "estimate_minus_break_even": _r(e - p["break_even"], 4) if e is not None else None,
                             "estimated_return_per_dollar": _r(e / p["break_even"] - 1) if e is not None else None}
    return {"picks": out, "approved_books": list(APPROVED), "calibration": "The model's own chances scored worse than the books' prices in 2026 testing (see validation.json), so a gap from the price is not evidence of value.", "unavailable": ["same-game parlay prices", "touchdown calibration"]}


def shortlist(cands, res, price, keep=24):
    """The picks a slip would consider: one per player and market, by estimate over price. Used for exposure, not approval."""
    k = lambda p: (price[p["pick_id"]]["estimate_minus_break_even"] if price[p["pick_id"]]["estimate_minus_break_even"] is not None else -9)
    seen, out = set(), []
    for p in sorted(cands, key=k, reverse=True):
        if (p["player_id"], p["market"]) in seen or k(p) <= 0 or p["break_even"] > .85:
            continue
        seen.add((p["player_id"], p["market"]))
        out.append(p)
        if len(out) == keep:
            break
    return out


def link(c, up, p, res):
    """Add the football assumptions a pick needs, taken from the earlier stages."""
    r = next((r for r in up["production_requirements"]["players"] if (r["player_id"], r["market"]) == (p["player_id"], p["market"])), None)
    th = next((x for x in (r or {}).get("thresholds", []) if x["line"] == p["line"]), None)
    d = c.opp[p["team"]]
    weak = [f"{d} weak at {z['zone']}" for z in up["tactical_v5"]["defenses"][d]["weak_zones"] if p["market"] in ("receptions", "rec_yds") and any(x["player_id"] == p["player_id"] for x in z["players_who_work_there"])]
    if p["market"] in ("rush_yds", "carries", "rush_rec_yds"):
        weak += [f"{d} weak at {l}" for l in up["rushing_v4"]["offenses"][p["team"]]["weak_lanes"]]
    return p | {"needs_script": res[p["pick_id"]]["needs"], "efficiency_vs_usual": (th or {}).get("efficiency_vs_usual"), "defense_assumptions": weak[:3] if p["side"] == "over" else [], "_th": th, "_req": r}


def evidence(c, up, p, res, price, codes, assessed):
    cert = next(r for r in up[A.RECONCILIATION.value]["rows"] if (r["player_id"], r["market"]) == (p["player_id"], p["market"]))
    o = next(q for q in up["opportunity"]["teams"][p["team"]]["players"] if q["player_id"] == p["player_id"])
    th, r = p["_th"] or {}, p["_req"] or {}
    ce = next((x for x in up["historical_counterevidence"]["players"] if (x["player_id"], x["market"]) == (p["player_id"], p["market"])), {})
    comp = (ce.get("comparables") or {}).get("hit_rate")
    over = p["side"] == "over"
    need, vol = th.get("volume_needed"), (r.get("projected_volume") or {}).get("mean")
    st = up["game_script"]["game"]
    lean = up["coaching_decisions"]["teams"][p["team"]]["pass_rate_vs_league"].get("neutral_early_down") or 0
    clash = over and ((r.get("opportunity_pool") in ("targets", "pass_att") and lean < -.05) or (r.get("opportunity_pool") == "carries" and lean > .05))
    est = price[p["pick_id"]]["estimates"]
    side = [v > .5 for k, v in est.items()]
    return {"side": p["side"], "certification": {"status": cert["certification"], "critical": bool(c.critical), "available": o["injury_status"] not in ("Out", "Doubtful", "Injured Reserve"), "failed_checks": cert["failed_checks"]},
            "opportunity": {"needed": need, "projected": vol, "chance_of_needed_volume": th.get("chance_of_that_volume"), "sufficient": (th.get("chance_of_that_volume") or 0) >= .35 if over else True, "volatility": o["volatility"], "status": "OK"},
            "requirement": {"realistic": th.get("realistic", True) if over else True, "efficiency_needed": th.get("efficiency_needed"), "efficiency_vs_usual": th.get("efficiency_vs_usual"), "status": "OK"} if r else None,
            "resilience": res[p["pick_id"]] | {"status": "OK"}, "pricing": price[p["pick_id"]], "exposure": {"reason_codes": codes.get(p["pick_id"], []), "status": "OK"} if p["pick_id"] in assessed else None,
            "simulations": {"independent_methods": len(cert["methods_complete"]), "agree": len(set(side)) == 1, "estimates": est}, "coaching": {"conflict": bool(clash), "pass_rate_vs_league": lean, "status": "OK"},
            "history": {"comparable_hit_rate_over": comp, "contradicts": bool(comp is not None and p["is_main"] and ((over and comp < .4) or (not over and comp > .6))), "challenges": ce.get("challenges") or [], "status": "OK"},
            "script": {"needs": res[p["pick_id"]]["needs"], "chance": st.get(f"{res[p['pick_id']]['needs'].split()[0]}_by_8_plus") if res[p["pick_id"]]["needs"] else None}}


def score(e, complete):
    """Fifteen 0 to 1 readings and their plain average. A research baseline with equal weights, not a hit probability."""
    clip = lambda v: None if v is None else round(float(min(1, max(0, v))), 3)
    r, o, q, p, h, s, m = e["resilience"], e["opportunity"], e["requirement"] or {}, e["pricing"], e["history"], e["script"], e["simulations"]
    codes = None if e["exposure"] is None else set(e["exposure"]["reason_codes"])
    over = e["side"] == "over"
    comp = h["comparable_hit_rate_over"]
    est = list(m["estimates"].values())
    v = {"game_script_compatibility": 1 - (r["script_swing"] or 0) * 2 if not s["needs"] else s["chance"], "coaching_compatibility": 0 if e["coaching"]["conflict"] else 1, "opportunity_sufficiency": o["chance_of_needed_volume"] if over else None if o["chance_of_needed_volume"] is None else 1 - o["chance_of_needed_volume"],
         "opportunity_stability": 1 - (o["volatility"] or 0), "matchup_efficiency": None, "production_requirement_realism": None if not q.get("efficiency_vs_usual") else (1.5 - q["efficiency_vs_usual"]) if over else q["efficiency_vs_usual"] - .5,
         "historical_supporting_evidence": None if comp is None else comp if over else 1 - comp, "historical_counterevidence": 1 - min(len(h["challenges"]), 4) / 4, "simulation_agreement": 1 - (max(est) - min(est)) * 2, "scenario_resilience": int(r["scripts_at_or_above_break_even"][0]) / 3,
         "probability_calibration": 0, "price_quality": None if p["estimate_minus_break_even"] is None else .5 + p["estimate_minus_break_even"] * 2, "data_completeness": complete, "portfolio_exposure": None if codes is None else 0 if codes & {"REPEATED_PLAYER_EXPOSURE", "SHARED_OPPORTUNITY_EXPOSURE"} else 1,
         "shared_failure_mechanisms": None if codes is None else 0 if "CORRELATED_FAILURE_RISK" in codes else 1}
    v = {k: clip(v[k]) for k in DIMENSIONS}
    have = [x for x in v.values() if x is not None]
    return v, round(float(np.mean(have)), 3)


def substitute(c, up, bad, pool, ev, dec, sc):
    """The closest alternative, judged by exactly the same evidence and gate, and whether it removes the old risk."""
    others = [p for p in pool if p["player_id"] != bad["player_id"]]
    if not others:
        return None
    rank = lambda p: (dec[p["pick_id"]]["status"] != "ELIGIBLE", len(dec[p["pick_id"]]["reason_codes"]), len(X.same_failure(bad, p)), -sc[p["pick_id"]][1])
    alt = min(others, key=rank)
    a, b = ev[bad["pick_id"]], ev[alt["pick_id"]]
    left = X.same_failure(bad, alt)
    d = dec[alt["pick_id"]]
    width = lambda e: _r(e["pricing"]["range_across_methods"][1] - e["pricing"]["range_across_methods"][0])
    return {"original": bad["pick_id"], "original_status": dec[bad["pick_id"]]["status"], "failed_gates": dec[bad["pick_id"]]["reason_codes"], "required_opportunity": a["opportunity"]["needed"], "projected_opportunity": a["opportunity"]["projected"],
            "contradictory_evidence": a["history"]["challenges"], "alternative": alt["pick_id"], "alternative_player": alt["player"], "alternative_status": d["status"], "alternative_failed_gates": d["reason_codes"], "alternative_ran_every_stage": True,
            "removes_shared_failure": not left, "still_shared": left, "difference": {"chance_of_needed_volume": [a["opportunity"]["chance_of_needed_volume"], b["opportunity"]["chance_of_needed_volume"]], "scripts_held": [a["resilience"]["scripts_at_or_above_break_even"], b["resilience"]["scripts_at_or_above_break_even"]],
            "range_across_methods": [width(a), width(b)], "failed_checks": [len(a["certification"]["failed_checks"]), len(b["certification"]["failed_checks"])]},
            "decision": "ACCEPT_ALTERNATIVE" if d["status"] == "ELIGIBLE" and not left else "ABSTAIN", "why": "the alternative passes every gate and removes the shared risk" if d["status"] == "ELIGIBLE" and not left else f"the alternative is {d['status']}" + (" and still depends on " + left[0] if left else "")}


def after(c, rec, result, folder):
    """Stages 16 to 23, in order, each recorded."""
    up, T = rec.out, c.timestamps()
    base = c.inputs()
    ins = lambda extra=None: {"frozen": base, "upstream": [r.output_hash for r in rec.receipts], "extra": extra}
    sim_files = {p.name: digest(p.read_bytes()) for p in sorted(Path(folder).glob(f"{c.game_id}.s*")) if p.is_file()} if folder and Path(folder).is_dir() else {}
    data, miss = simulations(c, up, result, folder or ".")
    rec.record(A.SIMULATIONS, data, inputs=ins(sim_files), missing=miss, sources=T, status="EXECUTED")
    rec.record(A.RECONCILIATION, reconcile(c, up), inputs=ins(), sources=T, missing=miss, model=M.VERSION)
    cands = candidates(c, up)
    res = resilience(c, up, cands)
    rec.record(A.RESILIENCE, res, inputs=ins(), sources=T, unavailable=["pressure-conditioned chances"])
    pr = pricing(c, up, cands)
    pt = {"prices": (c.prices or {}).get("retrieved_utc")} if (c.prices or {}).get("retrieved_utc") else {}
    rec.record(A.PRICING, pr, inputs=ins(), sources=T | pt, missing=[] if cands else ["no approved-book player prices"], unavailable=pr["unavailable"])
    cands = [link(c, up, p, res["picks"]) for p in cands]
    top = shortlist(cands, res["picks"], pr["picks"])
    owner = c.owner_tickets or {}
    held = {i for legs in (owner.get("tickets") or {}).values() for i in legs}
    top = [p for p in cands if p["pick_id"] in held] + [p for p in top if p["pick_id"] not in held]
    alone = {p["pick_id"]: set(E.evaluate(evidence(c, up, p, res["picks"], pr["picks"], {}, ()))["reason_codes"]) for p in top}
    ex = X.analyze(top, owner.get("tickets"), peers=held | {i for i, k in alone.items() if not k & E.REJECT})      # a pick rejected on its own cannot crowd out another
    rec.record(A.EXPOSURE, ex | {"shortlist": [p["pick_id"] for p in top], "owner_tickets_supplied": bool(owner), "owner_picks_without_a_price_row": sorted(held - {p["pick_id"] for p in cands})}, inputs=ins(owner), sources=T | pt)
    ev = {p["pick_id"]: evidence(c, up, p, res["picks"], pr["picks"], ex["reason_codes"], {q["pick_id"] for q in top}) for p in cands}
    whole = round(1 - len(c.stage_blockers) / 14, 3)
    sc = {i: score(e, whole) for i, e in ev.items()}
    w = json.loads((c.root / "research/intelligence_pipeline/validation.json").read_text()).get("decision_weights") if c.valid.get("sha256") else None
    rec.record(A.DECISION, {"dimensions": list(DIMENSIONS), "weights": "equal", "weights_status": "RESEARCH_BASELINE", "fitted_weights": w, "picks": {i: {"score": s, "readings": v} for i, (v, s) in sc.items()},
                            "note": "The score orders research candidates. It is not a hit probability and no gate reads it."}, inputs=ins(), sources=T)
    dec = {i: E.evaluate(e) for i, e in ev.items()}
    pub = lambda p: {k: p[k] for k in ("pick_id", "game_id", "player_id", "player", "team", "position", "market", "line", "side", "is_main", "book", "american", "break_even")}
    rows = [pub(p) | dec[p["pick_id"]] | {"certification": ev[p["pick_id"]]["certification"]["status"], "score": sc[p["pick_id"]][1], "estimated_chance": pr["picks"][p["pick_id"]]["estimated_chance"], "estimate_minus_break_even": pr["picks"][p["pick_id"]]["estimate_minus_break_even"],
                       "assumptions": sorted(f"{k}: {v}" for k, v in X.assumptions(p) if k != "player"), "evidence": {k: ev[p["pick_id"]][k] for k in ("opportunity", "requirement", "coaching", "history", "script")}} for p in cands]
    subs = [s for p in top[:12] if dec[p["pick_id"]]["status"] != "ELIGIBLE" for s in [substitute(c, up, p, top, ev, dec, sc)] if s]
    reasons = {}
    for r in rows:
        for k in r["reason_codes"]:
            reasons[k] = reasons.get(k, 0) + 1
    elig = {"version": E.VERSION, "decisions": rows, "status_counts": {s: sum(r["status"] == s for r in rows) for s in E.STATUSES}, "reason_counts": reasons, "substitutions": subs, "rejected_are_kept": True}
    rec.record(A.ELIGIBILITY, elig, inputs=ins(), sources=T | pt, players=sorted({r["player_id"] for r in rows}), markets=sorted({r["market"] for r in rows}))
    slip = E.generate(rows)
    rec.record(A.SLIPS, slip | {"considered": len(rows), "eligible": elig["status_counts"]["ELIGIBLE"]}, inputs=ins(), sources=T | pt, status="ABSTAINED" if slip["result"] == "ABSTAINED" else "EXECUTED")
    return rec

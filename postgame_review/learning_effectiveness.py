"""Is the learning working? Measured on forecasts made after each lesson existed, never on the games that taught it.

    python -m postgame_review.learning_effectiveness [--write]

Four inventories are reported side by side and never added together:
  ORIGINAL                published pregame packets, graded against official results (grading/results)
  RETROSPECTIVE           re-run after the game from pregame-only inputs
  PROXY                   the learning ledger's own test forecasts (trailing-mean questions, not market forecasts)
  DIAGNOSTIC_COUNTERFACTUAL  postgame what-if scenarios
The ledger's baseline probability is a flat 0.5 for every question. If a question is really true a third of the time, any
nudge below 0.5 lowers the Brier score without knowing anything. So the verdict compares the lesson with the base rate
known at the time (earlier weeks only): does nudging the base rate by the lesson's own shift beat the base rate alone?
Only PROXY forecasts carry a with-lesson and a without-lesson number, so the lesson effect is measured there. Published
packets were not adjusted by lessons; for them this reports accuracy over time, which says nothing about lessons.
Research only: this writes a report and changes no weight.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

from .learning_gates import load_ledger

ROOT = Path(__file__).resolve().parents[1]
MIN_GAMES = 30      # below this a lesson's result is reported as too small to judge
MIN_FORECASTS = 100


def clustered(rows):
    """Mean and 95% interval with games as the independent unit. rows: [(game_id, value)]."""
    by = defaultdict(list)
    for g, v in rows:
        by[g].append(v)
    n, k = len(rows), len(by)
    if not n:
        return {"n": 0, "games": 0, "mean": None, "ci95": None}
    mean = sum(v for _, v in rows) / n
    if k < 2:
        return {"n": n, "games": k, "mean": round(mean, 6), "ci95": None}
    var = k / (k - 1) * sum((sum(v) - mean * len(v)) ** 2 for v in by.values()) / n ** 2
    half = 1.96 * math.sqrt(var)
    return {"n": n, "games": k, "mean": round(mean, 6), "ci95": [round(mean - half, 6), round(mean + half, 6)]}


def verdict(s):
    if s["n"] < MIN_FORECASTS or s["games"] < MIN_GAMES or not s["ci95"]:
        return "TOO_SMALL_TO_JUDGE"
    lo, hi = s["ci95"]
    return "HELPS" if hi < 0 else "HURTS" if lo > 0 else "NO_CLEAR_EFFECT"


def against_base_rate(doc, applied):
    """[(grade, brier(base rate + shift) - brier(base rate))], base rate from the same question in earlier weeks only."""
    asked = {r["recall_id"]: r.get("situation") for r in doc.get("recalls", [])}
    seen = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for g in doc.get("grades", []):
        c = seen[asked.get(g.get("recall_id"))][g["game_id"][:7]]
        c[0] += 1
        c[1] += g["outcome"]
    out = []
    for g in applied:
        prior = [c for wk, c in seen[asked.get(g.get("recall_id"))].items() if wk < g["game_id"][:7]]
        n = sum(c[0] for c in prior)
        if n < MIN_FORECASTS:
            continue
        base = sum(c[1] for c in prior) / n
        moved = min(max(base + float(g["shift"]), 0.001), 0.999)
        out.append((g, (moved - g["outcome"]) ** 2 - (base - g["outcome"]) ** 2))
    return out


def proxy_effect(doc):
    signal = {x["lesson_id"]: (x["signal_id"], x["subject_role"]) for x in doc.get("lessons", [])}
    applied = [g for g in doc.get("grades", []) if g.get("lesson_ids_applied") and abs(float(g.get("shift") or 0)) > 0]
    # grades without lesson_ids_applied are the lesson's own validation holdout, so they are not counted as later evidence
    groups = {"overall": defaultdict(list), "by_role": defaultdict(list), "by_lesson": defaultdict(list), "by_week": defaultdict(list)}
    for g, delta in against_base_rate(doc, applied):
        v = (g["game_id"], delta)
        groups["overall"]["all"].append(v)
        groups["by_week"][g["game_id"][:7]].append(v)
        groups["by_role"][g["engine"]].append(v)
        for sig in {signal[i][0] for i in g["lesson_ids_applied"] if i in signal}:
            groups["by_lesson"][sig].append(v)
    res = {}
    for name, d in groups.items():
        res[name] = {}
        for k, rows in sorted(d.items()):
            s = clustered(rows)
            res[name][k] = {**s, **({} if name == "by_week" else {"verdict": verdict(s)})}
    p = [(float(g["p"]), float(g["baseline_p"]), g["outcome"]) for g in applied]
    cal = {}
    if p:
        cal = {"with_lesson": {"mean_probability": round(sum(x[0] for x in p) / len(p), 4), "hit_rate": round(sum(x[2] for x in p) / len(p), 4)},
               "without_lesson_mean_probability": round(sum(x[1] for x in p) / len(p), 4)}
    naive = clustered([(g["game_id"], float(g["brier_delta"])) for g in applied])
    flat = sum(float(g["baseline_p"]) == 0.5 for g in doc.get("grades", []))
    return {"metric": "Brier score of (base rate + lesson shift) minus base rate alone; negative means the lesson helped",
            "ledger_metric_vs_flat_half": {**naive, "flat_half_baselines": flat,
                                           "warning": "not evidence of learning: the ledger compares with a flat 0.5, not with the base rate"},
            "applied_forecasts": len(applied), "graded_forecasts": len(doc.get("grades", [])), "calibration": cal, **res}


def original_accuracy(root=None, season=2026):
    """MAE and bias of published player and team projections, by week and by statistic."""
    err, week = defaultdict(list), defaultdict(list)
    team_games, brier = set(), []
    for f in sorted((Path(root or ROOT) / "grading/results").glob(f"{season}_*.jsonl")):
        if f.name.endswith(".research.jsonl"):
            continue
        for ln in f.open():
            r = json.loads(ln)
            e = r.get("error_actual_minus_projection")
            if r["kind"] in ("player_projection", "team_projection") and isinstance(e, (int, float)):
                scope = "player" if r["kind"] == "player_projection" else "team"
                err[f"{scope}:{r['market_type']}"].append((r["game_id"], float(e)))
                week[f"{r['game_id'][:7]}:{scope}:{r['market_type']}"].append(float(e))
                team_games.add(r["game_id"])
            elif r["kind"] == "team_market" and r["market_type"] == "moneyline":
                p, res = (r.get("model_prob") or {}).get("value"), (r.get("result") or {})
                res = res.get("value") if isinstance(res, dict) else res
                if isinstance(p, (int, float)) and res in ("win", "loss"):
                    brier.append((r["game_id"], (p - (res == "win")) ** 2))
    stats = {}
    for k, rows in sorted(err.items()):
        b, m = clustered(rows), clustered([(g, abs(e)) for g, e in rows])
        stats[k] = {"n": b["n"], "games": b["games"], "mae": round(m["mean"], 3), "bias_actual_minus_projection": round(b["mean"], 3),
                    "bias_ci95": b["ci95"] and [round(x, 3) for x in b["ci95"]]}
    weekly = defaultdict(dict)
    for k, v in sorted(week.items()):
        wk, name = k.split(":", 1)
        weekly[name][wk] = {"n": len(v), "mae": round(sum(map(abs, v)) / len(v), 3), "bias": round(sum(v) / len(v), 3)}
    return {"games": len(team_games), "by_statistic": stats, "by_week": dict(weekly), "moneyline_brier": clustered(brier),
            "note": "accuracy only; published packets were not adjusted by lessons"}


def snapshot_scores(root=None, season=2026, inventory=None):
    """Locked 100,000-draw simulations that were provably published before kickoff."""
    rows = []
    for gid, rec in ((inventory or {}).get("games") or {}).items():
        locks = [o for o in rec["originals"] if o["class"] == "ORIGINAL_LOCKED_SNAPSHOT"]
        if locks:
            f = Path(root or ROOT) / Path(locks[-1]["path"]).parent / "SCORE.json"
            if f.exists():
                rows.append((gid, json.loads(f.read_text())))
    return rows


def inventories(doc, original_games, inventory):
    retro = sum(len(g["retrospective"]) for g in ((inventory or {}).get("games") or {}).values())
    return {"ORIGINAL": {"games_graded": original_games, "durable_week14_records": len(doc.get("original_forecast_grades", []))},
            "RETROSPECTIVE": {"files_not_published_before_kickoff": retro},
            "PROXY": {"ledger_grades": len(doc.get("grades", []))},
            "DIAGNOSTIC_COUNTERFACTUAL": {"stored": 0, "note": "none are stored; if any are, they are listed here only"}}


def build(root=None, season=2026):
    from .original_forecasts import load_inventory
    doc = load_ledger(root)
    inv = load_inventory(season)
    orig = original_accuracy(root, season)
    return {"schema": "learning-effectiveness/1", "season": season, "ledger_available": bool(doc),
            "inventories": inventories(doc, orig["games"], inv), "lesson_effect_on_proxy_forecasts": proxy_effect(doc),
            "original_forecast_accuracy": orig, "promotion": "NONE: a report never changes a weight", "projection_ready": False}


def markdown(d):
    e, o = d["lesson_effect_on_proxy_forecasts"], d["original_forecast_accuracy"]
    a = e["overall"].get("all")
    out = [f"# Learning effectiveness, {d['season']}", "",
           "Generated by `python -m postgame_review.learning_effectiveness --write`. Research only.", "", "## Do applied lessons help?", ""]
    if a:
        out += [f"A lesson moved {e['applied_forecasts']} of {e['graded_forecasts']} test forecasts. Compared with the base rate known at the time, the mean Brier change is {a['mean']:+.5f} "
                f"(95% interval {a['ci95'][0]:+.5f} to {a['ci95'][1]:+.5f}, {a['games']} games): **{a['verdict']}**. Negative is better.", "",
                f"The ledger itself reports {e['ledger_metric_vs_flat_half']['mean']:+.5f}, but against a flat 0.5 baseline "
                f"({e['ledger_metric_vs_flat_half']['flat_half_baselines']} of {e['graded_forecasts']} forecasts use one). "
                "That number mostly measures how far 0.5 is from the true rate, so it is not used as evidence.", "",
                "| Lesson | Forecasts | Games | Mean Brier change | 95% interval | Verdict |", "|---|---|---|---|---|---|"]
        out += [f"| {k} | {v['n']} | {v['games']} | {v['mean']:+.5f} | {v['ci95']} | {v['verdict']} |" for k, v in e["by_lesson"].items()]
    else:
        out.append("The durable ledger was not available, so the lesson effect was not measured.")
    out += ["", f"## Published pregame projections ({o['games']} games)", "", "Bias is actual minus projection. These numbers do not test lessons.", "",
            "| Projection | Rows | Games | MAE | Bias | 95% interval |", "|---|---|---|---|---|---|"]
    out += [f"| {k} | {v['n']} | {v['games']} | {v['mae']} | {v['bias_actual_minus_projection']:+} | {v['bias_ci95']} |" for k, v in o["by_statistic"].items()]
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    d = build(season=a.season)
    out = ROOT / "research" / "learning_effectiveness"
    if a.write and d["ledger_available"]:
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{a.season}.json").write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")
        (out / "README.md").write_text(markdown(d))
    elif a.write:
        print("EFFECTIVENESS_NOT_WRITTEN: restore the durable ledger first (tools/persist_learning_state.sh restore)")
    print(json.dumps({"overall": d["lesson_effect_on_proxy_forecasts"]["overall"], "inventories": d["inventories"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

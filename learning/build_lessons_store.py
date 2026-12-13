"""Build the persistent shadow lesson store (refs NFL-98, NFL-105).

Shadow only. Reads lesson sources, writes ONE store file. Never touches model
weights, formulas, calibration, protocol files or projection_ready.
Status is capped at "shadow_eligible": only the source's own pre-registered
gate can make a lesson shadow_eligible; nothing here sets "approved".

Run (box):  python3 -m learning.build_lessons_store
Run (next month, e.g. Jan 2027 refit): refresh the sources, then
            python3 -m learning.build_lessons_store --as-of 2027-01-15
Writes both  learning/lessons_store/lessons_shadow.json (repo)
and          /workspace/nfl-learning/lessons_store/lessons_shadow.json (box, durable)
Prior stores are merged: a lesson missing from a refreshed source is RETAINED
(flag retained=true), never silently dropped. Each build is also snapshotted to
lessons_store/history/lessons_shadow_<as_of>.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
SRC = HERE / "sources"
REPO_STORE = HERE / "lessons_store" / "lessons_shadow.json"
BOX_STORE = Path(os.environ.get("NFL_LESSONS_BOX_STORE", "/workspace/nfl-learning/lessons_store/lessons_shadow.json"))
SCHEMA = "nfl-lessons-shadow/1"
STATUSES = ("quarantined", "shadow_eligible", "approved")
LANES = ("projection", "slip_construction")
ET = timezone(timedelta(hours=-5))
MARKET = {"rec_yds": "receiving_yards", "rush_yds": "rushing_yards", "pass_yds": "passing_yards",
          "receptions": "receptions", "anytime_td": "anytime_td", "receiving_yards": "receiving_yards",
          "rushing_yards": "rushing_yards", "passing_yards": "passing_yards"}

SOURCES = {
    "ledger": ROOT / "research" / "learning_memory" / "ledger.json",
    "film": ROOT / "research" / "film_mechanisms" / "film_lessons_wk1_12.json",
    "box_registry": SRC / "LESSON_REGISTRY_v3_1.json",
    "candidates": SRC / "CANDIDATES_REGISTRY.json",
    "sgp_pairs": SRC / "empirical_pairs.json",
    "sgp_rules": SRC / "generator_rules.json",
    "slip_auditor": SRC / "slip_construction_lessons.json",
    # walk-forward series (one lesson set per settled date, each from strictly earlier slips), refs NFL-105
    "slip_auditor_series": SRC / "slip_construction_lessons_series.json",
    "dec6": SRC / "fd_20261206_loss_diagnosis.md",
}


def now_et() -> str:
    return datetime.now(ET).strftime("%Y-%m-%d %H:%M ET")


def sha(path: Path) -> str | None:
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def cap_status(status: str) -> str:
    """Builder never emits "approved" (Rico-only). Anything unknown is quarantined."""
    return "shadow_eligible" if status in ("shadow_eligible", "approved") else "quarantined"


def lesson(*, id, lane, topic, scope, condition, effect, evidence, status, source, created_at, **extra):
    assert lane in LANES
    row = dict(id=id, lane=lane, topic=topic, scope=scope, condition=condition, effect=effect,
               evidence=evidence, status=cap_status(status), source=source, created_at=created_at,
               projection_ready=False)
    row.update(extra)
    if lane == "slip_construction":
        row["touches_projection_weights"] = False
    return row


def _date(s: str | None) -> str | None:
    if not s:
        return None
    return str(s)[:10]


def from_ledger(path, created):
    from engines.learning_memory import current_lessons, MAX_SHIFT
    doc = json.loads(Path(path).read_text())
    out = []
    for x in current_lessons(doc):
        topic = "weather" if "weather" in x["signal_id"] else x["engine"]
        weather = topic == "weather"
        out.append(lesson(
            id="ledger:" + x["lesson_id"][:16], lane="projection", topic=topic,
            scope={"engine": x["engine"], "market": MARKET.get(x["engine"], x["engine"]),
                   "subject_role": x["subject_role"], "subject_id": x["subject_id"]},
            condition={"signal_id": x["signal_id"], "claim": x.get("claim"), "situation": x.get("situation"),
                       "needs_features": ["prior_n", "prior_rate", "league_rate"]},
            effect={"direction": "flag" if weather else int(x["direction"]),
                    "magnitude": 0.0 if weather else MAX_SHIFT,
                    "unit": "flag_only" if weather else "probability_shift_cap (engines.learning_memory.authorized_shift, shrink n/(n+k))"},
            evidence={"n": int(x["support_n"]) + int(x["oppose_n"]), "support_n": x["support_n"], "oppose_n": x["oppose_n"],
                      "ci": "unknown", "holdout_n": x["holdout_n"],
                      "holdout_brier": [x["holdout_brier_baseline"], x["holdout_brier_candidate"]],
                      "holdout_improved": x["holdout_improved"], "weeks": x["week_span"], "as_of_week": "unknown",
                      "as_of_date": _date(x["evidence_as_of"])},
            status="shadow_eligible" if x["status"] == "active" else "quarantined",
            gate="engines.learning_memory sample+holdout gate (MIN_SUPPORT=8, MIN_WEEKS=3, holdout_improved)",
            source=f"research/learning_memory/ledger.json#{x['lesson_id']}", created_at=created,
            source_kind="ledger", shrink_k=x["shrink_k"]))
    return out


def from_box_registry(path, created):
    doc = json.loads(Path(path).read_text())
    as_of = datetime.strptime(doc["updated_at"].replace(" ET", ""), "%Y-%m-%d %I:%M %p").date().isoformat()
    out = []
    for lid, x in doc["lessons"].items():
        est = x.get("last_est")
        topic = "weather" if "weather" in x["lesson"] else x["lesson"]
        out.append(lesson(
            id="boxreg:" + lid, lane="projection", topic=topic,
            scope={"market": MARKET.get(x["market"], x["market"]), "subject_role": "any", "subject_id": "LEAGUE"},
            condition={"lesson": x["lesson"], "applies": "shadow_applier.py learner column for this market"},
            effect={"direction": "flag" if topic == "weather" else (0 if est is None else (1 if est > 0 else -1)),
                    "magnitude": None if est is None else round(float(est), 6),
                    "unit": "flag_only" if topic == "weather" else "abs_error_reduction_vs_production (shadow_applier.registry; >0 = shadow better). Per-player shift needs the shadow_applier learner fit: unknown at overlay level"},
            evidence={"n": "unknown", "ci": x.get("last_ci"), "weeks": x.get("weeks_tested"),
                      "weeks_qualified": x.get("weeks_qualified"), "qualified_streak": x.get("qualified_streak"),
                      "as_of_week": f"ord {doc.get('as_of_ord')}", "as_of_date": as_of},
            status="shadow_eligible" if x["status"] == "eligible-for-approval" else "quarantined",
            gate="SHADOW_PREREG v3.1: 4-week QUALIFIED streak and bootstrap CI lower bound > 0",
            source_status=x["status"], source=f"rcv-layer/closed_loop/LESSON_REGISTRY_v3_1.json#{lid}",
            created_at=created, source_kind="box_registry"))
    return out


def from_candidates(path, created):
    doc = json.loads(Path(path).read_text())
    out = []
    for cid, x in doc["candidates"].items():
        d = datetime.strptime(x["registered_at"].replace(" ET", ""), "%Y-%m-%d %I:%M %p").date().isoformat()
        out.append(lesson(
            id="cand:" + cid, lane="projection", topic=x["tag"].lower(),
            scope={"market": MARKET.get(x["market"], x["market"]), "subject_role": x.get("posg"), "subject_id": "LEAGUE"},
            condition={"feature": x.get("feature"), "base": x.get("base"), "rule": x.get("rule")},
            effect={"direction": 0, "magnitude": None, "unit": "untested candidate: unknown"},
            evidence={"n": x.get("n"), "ci": "unknown", "weeks": 0, "as_of_week": f"first test ord {x.get('first_test_ord')}",
                      "as_of_date": d},
            status="quarantined", source_status=x["status"],
            source=f"rcv-layer/closed_loop/CANDIDATES_REGISTRY.json#{cid}", created_at=created, source_kind="candidate"))
    return out


def from_film(path, created):
    doc = json.loads(Path(path).read_text())
    out = []
    for x in doc["lessons"]:
        pulled = (x.get("evidence") or [{}])[0].get("pulled")
        gid = (x.get("film_evidence") or [{}])[0].get("game_id", "")
        wk = gid.split("_")[1] if gid.count("_") >= 3 else "unknown"
        out.append(lesson(
            id="film:" + x["lesson_id"], lane="projection", topic=x["topic"],
            scope={"team": x.get("scope"), "subject_role": "team", "subject_id": x.get("scope")},
            condition={"mechanism": x.get("mechanism"), "game_id": gid},
            effect={"direction": "flag", "magnitude": 0.0, "unit": "flag_only (film mechanism, governance: shadow only)"},
            evidence={"n": len(x.get("film_evidence") or []), "ci": "unknown", "weeks": 1,
                      "as_of_week": f"2026-W{wk}", "as_of_date": _date(pulled)},
            status="quarantined", source=f"research/film_mechanisms/film_lessons_wk1_12.json#{x['lesson_id']}",
            created_at=created, source_kind="film"))
    return out


def from_sgp(pairs_path, rules_path, created):
    doc = json.loads(Path(pairs_path).read_text())
    meta = doc["meta"]
    as_of = "2026-12-08"  # pbp_2026_w1_13 pulled 2026-12-08 18:27 ET (meta.pbp_files)
    out = []
    for p in doc["pairs"]:
        lo, hi = p["lift_ci95"]
        same_player = "same player" in p["name"]
        banned = "pass yds" in p["name"]
        if lo > 1:
            direction, mag, rule = 1, lo, "credit lower CI bound only"
        elif hi < 1:
            direction, mag, rule = -1, hi, "hard exclusion (lift CI below 1)"
        else:
            direction, mag, rule = 0, 1.0, "no correlation credit"
        if same_player:
            rule = "same-player stack = one bet priced twice: never stack"
        if banned:
            rule += "; passing yards banned on slips"
        out.append(lesson(
            id="sgp:" + p["a"] + "|" + p["b"] + "#" + hashlib.sha256(p["name"].encode()).hexdigest()[:8], lane="slip_construction", topic="sgp_correlation",
            scope={"group": p.get("group"), "legs": [p["a"], p["b"]]},
            condition={"pair": p["name"], "generator_rule": rule, "min_team_games": 300,
                       "line_reach_note": "correlation grows toward alt-line tails; floor lines carry little"},
            effect={"direction": direction, "magnitude": round(mag, 4), "unit": "joint_hit_lift_vs_independent (lower CI95 if >1, upper CI95 if <1)"},
            evidence={"n": p["n"], "ci": [lo, hi], "lift": p["lift"], "seasons_lift_gt1": p.get("seasons_lift_gt1"),
                      "weeks": meta.get("pbp_seasons"), "as_of_week": "2026-W13", "as_of_date": as_of,
                      "pooled_not_walk_forward": True},
            status="quarantined", gate="proposed generator rules (NFL-106), not adopted: needs Rico's OK",
            source=f"research/sgp-correlation-20261211@c15f8c2e:research/sgp_correlation/data/empirical_pairs.json#{p['name']}",
            created_at=created, source_kind="sgp_pair"))
    rules = json.loads(Path(rules_path).read_text())
    for k, v in rules.items():
        if k.startswith("_"):
            continue
        out.append(lesson(
            id="sgp_rule:" + k, lane="slip_construction", topic="slip_generator_rule", scope={"slip": "all"},
            condition={"rule": k, "value": v, "copula": "never multiply pair lifts; joint odds from copula (pair product overstated 1.67 vs 1.59 observed)"},
            effect={"direction": "constraint", "magnitude": None, "unit": "slip-builder rule"},
            evidence={"n": 3059, "ci": "see empirical_pairs.json", "weeks": meta.get("pbp_seasons"), "as_of_week": "2026-W13", "as_of_date": as_of},
            status="quarantined", gate="proposed (NFL-106), not adopted",
            source=f"research/sgp-correlation-20261211@c15f8c2e:research/sgp_correlation/generator_rules.json#{k}",
            created_at=created, source_kind="sgp_rule"))
    return out


def from_slip_auditor(path, created):
    doc = json.loads(Path(path).read_text())
    out = []
    for x in doc["lessons"]:
        out.append(lesson(
            id="slipaudit:" + x["lesson_id"], lane="slip_construction", topic=x["key"].split(":")[0],
            scope={"slip": "all"}, condition={"key": x["key"], "claim": x.get("claim"), "metric": x.get("metric")},
            effect={"direction": "observed", "magnitude": x.get("rate"), "unit": x.get("metric")},
            evidence={"n": x.get("n"), "hit": x.get("hit"), "ci": x.get("wilson95"), "weeks": "unknown",
                      "as_of_week": "unknown", "as_of_date": _date(x.get("evidence_as_of"))},
            status="quarantined", gate=json.dumps(x.get("promotion_rule"))[:300],
            source=(f"research/slip-auditor-20261211@74c01bab:slip_construction/lessons/slip_construction_lessons.json#{x['lesson_id']}"
                    if not doc.get("walk_forward_series") else
                    f"slip_construction/lessons/slip_construction_lessons_series.json#{x['lesson_id']} (as_of {x.get('as_of')})"),
            as_of_slate=x.get("as_of"), walk_forward_series=bool(doc.get("walk_forward_series")),
            applies_to="slip_builder_rules_only",
            created_at=created, source_kind="slip_auditor"))
    return out


DEC6 = [  # each verified against fd_20261206_loss_diagnosis.md (line refs), file mtime 2026-12-11 14:04 ET
    ("td_specials", "No first-TD, 1H-TD or 2+TD legs", -1, 0.0, "hit rate", 4, "0 for 4; plain anytime TD 6 for 6", "L83,L94"),
    ("alt_cushion", "Prefer legs that cleared the line in 4+ of last 5 games", 1, 0.90, "hit rate", 20, "18 of 20 (90%) vs 6 of 10 (60%) for 3 or fewer", "L87,L96"),
    ("leg_count", "Leg count kills slips: at 79.2% leg rate a clean 3-leg slip is 49.7%", -1, 0.792, "leg hit rate", 77, "slips ran 8 to 24 legs", "L81"),
    ("fragile_repeat", "One fragile player per day across all slips (Waddle 6+ rec: 1 of 12 games)", -1, None, "slips killed", 2, "Waddle 6+ killed S6 and S7", "L45,L82,L93"),
    ("heavy_juice", "Skip legs priced -300 or shorter", -1, 1.85, "payout multiplier added for 46% fail risk", 8, "8 of 8 juiced groups won but added only 1.85x", "L86,L98"),
    ("live_slips", "Live legs hit 31/37 but 0 of 4 live slips paid", -1, None, "slip cash rate", 4, "31 of 37 live legs vs 30 of 40 pregame", "L85"),
]


def from_dec6(path, created):
    if not Path(path).exists():
        return []
    out = []
    for key, claim, d, mag, unit, n, detail, lines in DEC6:
        out.append(lesson(
            id="dec6:" + key, lane="slip_construction", topic=key, scope={"slip": "all"},
            condition={"claim": claim, "detail": detail},
            effect={"direction": d, "magnitude": mag, "unit": unit},
            evidence={"n": n, "ci": "unknown", "weeks": ["2026-W14 Sunday Dec 6 slate"], "as_of_week": "2026-W14",
                      "as_of_date": "2026-12-07", "single_slate": True},
            status="quarantined", gate="single slate, n small: watch only",
            source=f"/workspace/nfl-sim/bets/fd_20261206_loss_diagnosis.md {lines}", created_at=created, source_kind="dec6"))
    return out


def build(as_of: str | None = None, sources=None, prior_paths=(REPO_STORE, BOX_STORE)):
    src = dict(SOURCES, **(sources or {}))
    created = now_et()
    lessons, missing = [], []
    plan = [("ledger", from_ledger), ("box_registry", from_box_registry), ("candidates", from_candidates),
            ("film", from_film), ("slip_auditor", from_slip_auditor), ("slip_auditor_series", from_slip_auditor),
            ("dec6", from_dec6)]
    for name, fn in plan:
        if Path(src[name]).exists():
            lessons += fn(src[name], created)
        else:
            missing.append(name)
    if Path(src["sgp_pairs"]).exists() and Path(src["sgp_rules"]).exists():
        lessons += from_sgp(src["sgp_pairs"], src["sgp_rules"], created)
    else:
        missing.append("sgp")
    fits_path = HERE / "lessons_store" / "registry_fits.json"
    if fits_path.exists():  # walk-forward per-player fits (learning/fit_registry_lessons.py), Rico OK Dec 11 4:41 PM ET
        fits = json.loads(fits_path.read_text())
        for x in lessons:
            lid = x["id"].replace("boxreg:", "", 1)
            if x.get("source_kind") == "box_registry" and lid in fits["fits"]:
                x["fit"] = {"form": fits["forms"][lid], "by_target_ord": fits["fits"][lid], "cap_log": fits["cap_log"],
                            "walk_forward_eval": fits["walk_forward_eval"].get(lid),
                            "pulls_toward": "FanDuel line" if lid in fits["pulls_toward_fanduel"] else None,
                            "source": "learning/lessons_store/registry_fits.json"}
            elif x.get("source_kind") == "box_registry" and lid in fits.get("reported_only", {}):
                x["fit"] = {"form": None, "reported_only": fits["reported_only"][lid]}
    dedup, ids = [], set()
    for x in lessons:  # the same slip-auditor lesson can appear in the single-as_of file and the series
        if x["id"] not in ids:
            ids.add(x["id"]); dedup.append(x)
    lessons = dedup
    retained = 0
    for prior in prior_paths:
        if prior and Path(prior).exists():
            for old in json.loads(Path(prior).read_text()).get("lessons", []):
                if old["id"] not in ids:
                    old = dict(old, retained=True, status=cap_status(old.get("status", "quarantined")))
                    lessons.append(old); ids.add(old["id"]); retained += 1
    lessons.sort(key=lambda x: (x["lane"], x["id"]))
    count = {}
    for x in lessons:
        k = f"{x['lane']}:{x['status']}"
        count[k] = count.get(k, 0) + 1
    return {
        "schema": SCHEMA, "as_of": as_of or datetime.now(ET).date().isoformat(), "generated_et": created,
        "projection_ready": False, "weights_touched": False,
        "rules": {"lanes": "projection lessons may only feed the shadow overlay; slip_construction lessons may only feed slip builders and NEVER projection weights",
                  "status_cap": "builder never writes 'approved' (Rico only)", "weather": "flag only, never changes numbers",
                  "walk_forward": "learning.lessons_loader.load_lessons returns only lessons with evidence.as_of_date strictly before the game date"},
        "sources": {k: {"path": str(v), "sha256": sha(v), "present": Path(v).exists()} for k, v in src.items()},
        "missing_sources": missing, "retained_from_prior": retained, "counts": count, "lessons": lessons,
    }


def write(store: dict, paths=(REPO_STORE, BOX_STORE)):
    text = json.dumps(store, indent=1, sort_keys=False, default=str)
    for p in paths:
        p = Path(p)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp"); tmp.write_text(text); tmp.replace(p)
        hist = p.parent / "history"; hist.mkdir(exist_ok=True)
        (hist / f"lessons_shadow_{store['as_of']}.json").write_text(text)
    return [str(p) for p in paths]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of")
    ap.add_argument("--repo-only", action="store_true")
    ap.add_argument("--out", help="write ONLY this new path (no in-place overwrite of the repo/box stores, no history copy)")
    a = ap.parse_args(argv)
    store = build(a.as_of)
    if a.out:
        out = Path(a.out)
        if out.resolve() in (REPO_STORE.resolve(), BOX_STORE.resolve()):
            raise SystemExit("--out must be a new path, not the live store")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(store, indent=1, sort_keys=False, default=str))
        paths = [str(out)]
    else:
        paths = write(store, (REPO_STORE,) if a.repo_only else (REPO_STORE, BOX_STORE))
    print(json.dumps({"written": paths, "counts": store["counts"], "missing_sources": store["missing_sources"],
                      "retained_from_prior": store["retained_from_prior"], "projection_ready": False}))


if __name__ == "__main__":
    main()

"""Module status register for the V5.1 modules, derived from the stored holdout results (never hand-set).

Promotion rule (fixed before any result was seen): a module or feature is ``validated`` only if its paired
difference against the existing baseline has a 90% bootstrap CI that excludes zero in its favour on the
evaluation block (2026) AND points the same way on the development block (2025) where one exists. Everything else
is ``research_only`` and must carry production_weight 0.

    python -m engines.scenarios.status            # print
    python -m engines.scenarios.status --persist  # also append the verdicts to the Ghost6 journal
"""
from __future__ import annotations

import argparse
import json
import os

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RES = os.path.join(REPO, "research", "ghost6_v51")


def _load(name):
    p = os.path.join(RES, name)
    return json.load(open(p)) if os.path.exists(p) else None


def _better(pair):
    return bool(pair and pair["ci90"][1] < 0)


def _same_sign(pair):
    return bool(pair and pair["diff"] < 0)


def module_status() -> dict:
    v = _load("validation.json")
    co = _load("coaching_holdout.json")
    me = _load("mechanism_holdout.json")
    st = {}
    if v:
        ev, dv = v["evaluation_2026_w4_12"], v["development_2025_w10_18"]

        def both(sec, name, sub=None):
            a = ev[sec].get(name) if sub is None else ev[sec][sub].get(name)
            b = dv[sec].get(name) if sub is None else dv[sec][sub].get(name)
            return _better(a) and _same_sign(b), a

        mix_ok, mix = both("team_points_paired", "dooe_tilt_minus_single_script")
        tilt_ok, tilt = both("team_points_paired", "dooe_tilt_minus_dooe")
        env_ok, _ = both("environments_paired_logloss", "dooe_tilt_minus_dooe")
        mkt_pts = ev["team_points_paired"].get("dooe_tilt_minus_market_normal")
        mkt_env = ev["environments_paired_logloss"].get("dooe_tilt_minus_market_normal")
        ok = mix_ok and tilt_ok and env_ok
        st["scenario_layer"] = dict(
            status="validated" if ok else "research_only",
            why=("probability-weighted mixture beats a single script, and the market-anchored mixture beats the raw "
                 "engine, on 2025 and 2026; it ties (does not beat) the market itself" if ok else
                 "mixture / market anchoring not proven better on both blocks"),
            mixture_vs_single_script=mix, market_tilt_vs_raw=tilt,
            beats_market_on_points=_better(mkt_pts), beats_market_on_environments=_better(mkt_env),
            production_weight=1.0 if ok else 0.0)
        st["player_market_tilt"] = {}
        for stat in ("targets", "rec_yds", "carries", "rush_yds"):
            okp, pr = both("players_paired", "dooe_tilt_minus_dooe", sub=stat)
            oks, ps = both("players_paired", "dooe_tilt_minus_single_script", sub=stat)
            st["player_market_tilt"][stat] = dict(tilt_vs_raw="validated" if okp else "not_proven",
                                                  mixture_vs_single_script="validated" if oks else "not_proven")
        cons = v["conservation"]["violations"]
        ident = {k: c for k, c in cons.items() if not k.endswith(("possession_alternation", "plays_in_range"))}
        bounds = {k: c for k, c in cons.items() if k not in ident}
        total = v["conservation"]["games"] * 2000
        st["conservation"] = dict(
            identities="hold in every trial" if not ident else ident,
            realism_bounds={k: dict(trials=c["trials"], share_of_all_trials=round(c["trials"] / total, 6))
                            for k, c in bounds.items()},
            status="validated" if not ident else "violations")
        st["receipts"] = v["receipts"]
        nar = ev.get("narrow_assumption_flag", {})
        st["narrow_assumption_flag"] = dict(status="research_only", why="diagnostic; no promotion test defined",
                                            production_weight=0.0, by_stat=nar)
    else:
        st["scenario_layer"] = dict(status="research_only", why="no validation run stored", production_weight=0.0)
    if co:
        st["coaching_profiles"] = {k: dict(status="validated" if b["verdict"] == "documented_and_predictive"
                                           else "research_only", verdict=b["verdict"])
                                   for k, b in co["behaviours"].items()}
    if me:
        st["production_mechanisms"] = dict(status=me["status"], competitive_share=me["T1_target_share"]["verdict"],
                                           explosive_regression=me["T2_explosive_regression"]["verdict"],
                                           production_weight=0.0 if me["status"] != "validated" else 1.0)
    st["trench_protection"] = dict(status="research_only", production_weight=0.0,
                                   why="no 2026 OL snap participation or pressure-by-alignment; earlier PFR pressure "
                                       "feature failed held-out (sim/heldout, learning-blueprint 12-12)")
    st["contextual"] = dict(status="research_only", production_weight=0.0,
                            validated_elsewhere=["wind 15+ ypa x0.93 (7 seasons, sim.pbp_sim)",
                                                 "game-day inactives / active set"],
                            untested_here=["rest", "travel", "officiating", "defensive fatigue", "injury return"])
    st["routes"] = dict(status="not_modeled", why="no free 2026 route participation; not fabricated")
    return st


def persist(st: dict, as_of: str) -> list:
    """Append one verdict record per module to the Ghost6 journal (append-only, content-hash deduped)."""
    from ghost6.memory import MemoryStore
    store = MemoryStore()
    items = [("module_verdict", f"ghost6_v51/{k}", v) for k, v in st.items()]
    out = []
    for kind, key, body in items:
        out.append(store.put(kind, key, json.loads(json.dumps(body, default=str)), available_at=as_of))
    store.close()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--persist", action="store_true")
    ap.add_argument("--as-of")
    a = ap.parse_args(argv)
    st = module_status()
    print(json.dumps(st, indent=1, default=str))
    if a.persist:
        import datetime as dt
        recs = persist(st, a.as_of or dt.datetime.now(dt.timezone.utc).isoformat())
        print(f"persisted {len(recs)} verdict records")


if __name__ == "__main__":
    main()

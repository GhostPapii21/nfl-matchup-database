"""Research-only follow-up to PR #340.

Exact frozen 2026 champion parity is required before any comparison. New features
are based on weeks strictly earlier than each row. With missing raw PBP these
are explicitly game-level QB proxies, measured prior archetype x game outcome
matchups, and receiving 20+ conversion; no claim of actual pressure, routes,
alignment, location-specific explosive allowance, or 30+ rates.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import context
from .opportunity_explosive import KEY, RESEARCH, unique
from .opportunity_explosive_replay import BASE, DIB, load, predict, evaluate

A = ["ox_qb_low_volume_delta", "ox_qb_high_blitz_context_delta"]
B = ["ox_arch_expected_20_delta", "ox_arch_ypt_delta"]
C = ["ox_player_expected_20", "ox_expected_catchable"]
ARCH = {
    "WR": ["deep_threat", "possession", "yac", "contested", "intermediate_technician", "designed_touch"],
    "TE": ["vertical_seam_dest", "possession_safety_valve", "yac"],
    "RB": ["receiving_back"],
}
LOW_TARGETS = 25
HIGH_BLITZ_CONTEXT = .30
PROFILES = "profiles_by_week.csv.gz"
SNAPS = "snaps_2026_pulled_20261215T1217Z.parquet"
ROSTER = "roster_weekly_2026_pulled_20261215T1956Z.parquet"
INJURY = "injuries_2026_pulled_20261216T0350Z.parquet"
REFERENCE = "rankings.csv.gz"
SCORE_SPEC = {
    "evaluation": "2026 weeks 9-14 historical development; 2025 weeks 9-18 common-feature diagnostic",
    "features": {"qb": A, "archetype": B, "conversion": C},
    "low_target_cutoff": LOW_TARGETS, "high_blitz_context_cutoff": HIGH_BLITZ_CONTEXT,
    "min_condition_games": 2, "min_condition_targets": 30, "qb_shrink_targets": 40,
    "min_archetype_def_targets": 10, "min_archetype_league_targets": 50,
    "archetype_shrink_targets": 25, "player_min_targets": 10, "player_shrink_targets": 20,
    "profile_catchable_min_targets": 25, "top_k": 10,
}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def attach_dib(d, snaps, roster, injury):
    """Recreate existing edge_layer.def_injury using cached completed-game weeks."""
    s = snaps[snaps.game_type.eq("REG")]
    ids = roster.dropna(subset=["pfr_id"]).drop_duplicates("pfr_id").set_index("pfr_id").gsis_id
    ins = injury[injury.game_type.eq("REG") & injury.report_status.isin(["Out", "Doubtful"])]
    rows = []
    for week, opp in d[["week", "opp"]].drop_duplicates().itertuples(index=False):
        weeks = sorted(s[(s.team == opp) & (s.week < week)].week.unique())[-3:]
        reg = context._regulars(s, opp, weeks, "defense")
        reg = reg.assign(gsis=reg.index.map(ids))
        inj = ins[(ins.week == week) & (ins.team == opp)]
        gone = reg[reg.gsis.isin(set(inj.gsis_id)) | reg["name"].isin(set(inj.full_name))]
        u = {k: float(gone.loc[np.array([context._unit(p) == k for p in gone.pos], dtype=bool)].pct.sum())
             for k in ("DL", "LB", "DB")}
        rows.append({"week": week, "opp": opp, "db": u["DB"], "front": u["DL"] + u["LB"], "lb": u["LB"]})
    x = d.merge(pd.DataFrame(rows), on=["week", "opp"], validate="many_to_one")
    x["dib_secondary"] = x.db * x.pos.isin(["WR", "TE"]).astype(int)
    x["dib_front"] = x.front * x.is_rb
    x["dib_lb_checkdown"] = x.lb * x.checkdown_rate_l7.fillna(0)
    return x.drop(columns=["db", "front", "lb"])


def verify_champion(d, rankings):
    ids = ["week", "game_id", "team", "player_id"]
    r = rankings.sort_values(["week", "rank"]).drop_duplicates(ids)
    eval_d = d[d.week.isin(range(9, 15))]
    joined = eval_d.merge(r, on=ids, suffixes=("", "_reference"), validate="one_to_one")
    if len(joined) != len(eval_d) or len(joined) != len(r):
        raise ValueError("champion identity coverage differs")
    for col in DIB:
        if not np.allclose(joined[col], joined[col + "_reference"], atol=1e-10, rtol=0):
            raise ValueError("champion input parity failed: " + col)
    if not np.array_equal(joined.breakout, joined.breakout_reference):
        raise ValueError("champion actual labels differ")
    rows = []
    for w in range(9, 15):
        tr, te = d[d.week < w], d[d.week == w]
        p, _ = predict(tr, te, BASE + DIB)
        x = te.assign(score=p).sort_values(["score", "game_id", "team", "player_id"],
                                          ascending=[False, True, True, True]).head(10)
        ref = r[r.week == w].head(10)
        count = len(x.merge(ref, on=ids))
        if count != 10 or x.breakout.sum() != ref.breakout.sum():
            raise ValueError(f"champion top-10 parity failed week {w}")
        rows.append({"week": w, "hits": int(x.breakout.sum()), "same_top_10": count})
    return {"rows": len(joined), "same_calls": sum(r["same_top_10"] for r in rows),
            "hits": sum(r["hits"] for r in rows), "weeks": rows,
            "injury_feature_parity": True, "note": "selection-set parity, not bit-identical probabilities"}


def profile_map(p):
    """One profile per player, team and pregame as-of week; explicit member/partial only."""
    if p.duplicated(["season", "asof_week", "team", "player_id"]).any():
        raise ValueError("duplicate profile")
    if (p.last_week_played >= p.asof_week).any():
        raise ValueError("profile contains same/future-week games")
    if not p.projection_ready.eq(False).all() or not p.production_weight.eq(0).all():
        raise ValueError("not research-only profile")
    def label(r):
        candidates = [(float(r["A_" + name]), name) for name in ARCH.get(r.pos, []) if
                      r["A_" + name + "_status"] in ("member", "partial") and pd.notna(r["A_" + name])]
        return max(candidates, default=(0, None))[1]
    p = p.copy()
    p["archetype"] = p.apply(label, axis=1)
    p = p.rename(columns={"asof_week": "week"})
    return p[["season", "week", "team", "player_id", "pos", "archetype", "tgt", "catchable_rate"]]


def historical_teams(d):
    """One row per prior offense game. QB is archived actual primary passer,
    so only used for earlier games, never the evaluation-week input."""
    if d.groupby(["season", "week", "game_id", "team"]).qb_id.nunique().gt(1).any():
        raise ValueError("ambiguous team primary QB")
    return d.groupby(["season", "week", "game_id", "team"], as_index=False).agg(
        qb_id=("qb_id", "first"), targets=("targets_game", "sum"),
        prior_opp_blitz_rate=("opp_blitz_rate", "first"))


def conditioned_delta(pair, player, condition):
    """Share change in earlier games meeting condition vs all games with QB.
    Counts include zero-target games for player in team denominator."""
    all_n = pair.targets.sum()
    if len(pair) < 2 or all_n < 30:
        return np.nan, 0
    overall = player.targets_game.sum() / all_n
    sel = pair[condition(pair)]
    n = sel.targets.sum()
    if len(sel) < 2 or n < 30:
        return np.nan, len(sel)
    actual = player[player.game_id.isin(sel.game_id)].targets_game.sum()
    return float((actual + 40 * overall) / (n + 40) - overall), len(sel)


def build_features(d, profiles=None, history=None):
    """Construct features from real earlier game totals; all thresholds fixed
    before test. Include current card only as identity/projected opportunities.
    Do not use current-week outcomes in any new feature."""
    unique(d)
    history = d if history is None else unique(history)
    p = profile_map(profiles) if profiles is not None else None
    hist = history.merge(p, on=["season", "week", "team", "player_id", "pos"], how="left",
                         validate="one_to_one") if p is not None else history.copy()
    if p is None:
        hist["archetype"], hist["tgt"], hist["catchable_rate"] = None, np.nan, np.nan
    te = d.merge(p, on=["season", "week", "team", "player_id", "pos"], how="left",
                 validate="one_to_one") if p is not None else d.assign(archetype=None, tgt=np.nan, catchable_rate=np.nan)
    tg = historical_teams(history)
    result = []
    for (s, w), g in te.groupby(["season", "week"], sort=False):
        h = hist[(hist.season == s) & (hist.week < w)]
        ht = tg[(tg.season == s) & (tg.week < w)]
        current = {}
        for team, t in ht.groupby("team"):
            qb = t.sort_values(["week","game_id"]).qb_id.iloc[-1]
            current[team] = (qb, t[t.qb_id.eq(qb)].tail(7))
        for r in g.itertuples(index=False):
            qb, pair = current.get(r.team, (None, ht.iloc[:0]))
            ph = h[(h.team == r.team) & (h.player_id == r.player_id) & h.game_id.isin(pair.game_id)]
            lo, nl = conditioned_delta(pair, ph, lambda x: x.targets <= LOW_TARGETS)
            bl, nb = conditioned_delta(pair, ph, lambda x: x.prior_opp_blitz_rate >= HIGH_BLITZ_CONTEXT)
            a = h[(h.pos == r.pos) & (h.archetype == r.archetype)] if pd.notna(r.archetype) else h.iloc[:0]
            de = a[a.opp == r.opp]
            n, n_def = a.targets_game.sum(), de.targets_game.sum()
            d20 = dy = np.nan
            if n >= 50 and n_def >= 10:
                lg20 = a.expl_game.sum() / n
                lgy = a.rec_yds.sum() / n
                d20 = (de.expl_game.sum() + 25 * lg20) / (n_def + 25) - lg20
                dy = (de.rec_yds.sum() + 25 * lgy) / (n_def + 25) - lgy
            pos = h[h.pos == r.pos]
            own = pos[pos.player_id == r.player_id].sort_values(["week", "game_id"]).tail(7)
            nt, lgnt = own.targets_game.sum(), pos.targets_game.sum()
            p20 = np.nan
            if nt >= 10 and lgnt >= 50:
                p20 = (own.expl_game.sum() + 20 * pos.expl_game.sum() / lgnt) / (nt + 20)
            catchable = r.catchable_rate if pd.notna(r.tgt) and r.tgt >= 25 and 0 <= r.catchable_rate <= 1 else np.nan
            result.append(dict(zip(KEY, (s, w, r.game_id, r.team, r.player_id))) | {
                "ox_qb_low_volume_delta": lo, "ox_qb_high_blitz_context_delta": bl,
                "ox_arch_expected_20_delta": r.exp_targets * d20, "ox_arch_ypt_delta": dy,
                "ox_player_expected_20": r.exp_targets * p20, "ox_expected_catchable": r.exp_targets * catchable,
                "ox_qb_proxy_expected_starter": qb, "ox_qb_history_games": len(pair),
                "ox_qb_low_volume_games": nl, "ox_qb_high_blitz_context_games": nb,
                "ox_arch_type": r.archetype, "ox_arch_opp_target_sample": int(n_def),
                "ox_player_20_target_sample": int(nt),
                "ox_pressure_measured": False, "ox_alignment_measured": False,
                "ox_p30_per_target": np.nan,
            })
    return d.merge(pd.DataFrame(result), on=KEY, validate="one_to_one")


def once(cache, out):
    out.mkdir(parents=True, exist_ok=False)
    d, pins = load(cache, 2026)
    pins.update({f: digest(cache / f) for f in (SNAPS, ROSTER, INJURY, PROFILES, REFERENCE)})
    d = attach_dib(d, *[pd.read_parquet(cache / f) for f in (SNAPS, ROSTER, INJURY)])
    parity = verify_champion(d, pd.read_csv(cache / REFERENCE))
    profiles = pd.read_csv(cache / PROFILES)
    x = build_features(d, profiles)
    steps = {"champion": [], "plus_qb_context_proxy": A, "plus_archetype_matchup": B,
             "plus_explosive_conversion": C, "plus_all_three": A+B+C}
    r26 = evaluate(x, steps, range(9, 15), BASE + DIB)
    # 2025 does not have matching point-in-time profiles; run only common
    # game-level QB and conversion-20 features vs same-year cache baseline.
    d25, p25 = load(cache, 2025)
    x25 = build_features(d25)
    steps25 = {"volume_efficiency_baseline": [], "plus_qb_context_proxy": A,
               "plus_explosive_20_only": C[:1], "plus_both_common_proxies": A+C[:1]}
    r25 = evaluate(x25, steps25, range(9, 19), BASE)
    coverage = {}
    for name, cols in steps.items():
        if cols:
            cov = x[x.week.between(9,14)][cols].notna()
            coverage[name] = {"any": int(cov.any(axis=1).sum()), "all": int(cov.all(axis=1).sum()),
                              "rows": len(cov), "per_feature": cov.sum().astype(int).to_dict()}
    report = RESEARCH | {"spec": SCORE_SPEC, "input_sha256_2026": pins, "input_sha256_2025": p25,
                         "champion_parity": parity, "2026": r26, "2026_coverage": coverage, "2025_common_proxy": r25,
                         "limitations": ["prior actual primary passer used as proxy for next starter",
                             "QB context proxy uses low named skill targets and pregame opponent blitz propensity, not direct pressured-target shares",
                             "archetype based on measured target role, not alignment/route/coverage",
                             "no per-zone explosive or 30+ event rate",
                             "full profile available only 2026; 2025 comparison uses common proxy only and not DIB",
                             "original cached candidate universe and baseline inputs are retrospective and not pregame authenticated",
                             "weeks already examined; not prospective validation, no promotion"]}
    (out / "results.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"champion_parity": parity, "2026": {k: v["hits"] for k,v in r26.items()},
                      "2025": {k: v["hits"] for k,v in r25.items()}, "coverage": coverage}, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    once(a.cache_dir, a.out)

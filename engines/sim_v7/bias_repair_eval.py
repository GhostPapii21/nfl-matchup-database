"""Acceptance evaluation for the repaired SIM V7 Bias engine (see bias_repair.py for the replay contract)."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import bias_repair as B
from . import data as D
from . import engine as E

LEGACY_FILE = os.path.join(os.path.dirname(__file__), "calibration_v7.json")
LINE_MARKETS = {"player_pass_yds": "pass_yds", "player_reception_yds": "rec_yds", "player_receptions": "receptions",
                "player_rush_yds": "rush_yds", "player_rush_reception_yds": "rush_rec_yds"}


def _variants_for(maps: dict, weight: float, legacy: np.ndarray):
    return {
        "raw_mc": lambda r: (None, 0.0),
        "legacy_production": lambda r: ({"markets": {"pass_yds": {"ginv": legacy.tolist()}}}, B.LEGACY_WEIGHT),
        "repaired": lambda r: ({"markets": {"pass_yds": {"ginv": maps[(r["season"], r["week"])][0].tolist()}}}, weight),
    }


def select_on_validation(recs, pits, legacy, log=print, block="validation", min_week=None):
    grid = []
    for K in B.KS:
        maps = B.walk_forward_maps(recs, pits, K, min_week)
        for w in B.WEIGHTS:
            if w == 0 and K != B.KS[0]:
                continue
            v = {"repaired": _variants_for(maps, w, legacy)["repaired"]}
            df = B.evaluate_block(recs, block, v)
            crps = float(df.crps.mean())
            anchor = float(df[df.market == "pass_yds"].crps.mean())
            grid.append(dict(K=K, weight=w, crps_all=round(crps, 5), crps_pass_yds=round(anchor, 5), n=len(df)))
            log(f"  validation K={K} w={w}: all {crps:.4f} pass_yds {anchor:.4f}")
    raw = B.evaluate_block(recs, block, {"raw_mc": lambda r: (None, 0.0)})
    best = min(grid, key=lambda g: g["crps_all"])
    return best, grid, dict(crps_all=round(float(raw.crps.mean()), 5),
                            crps_pass_yds=round(float(raw[raw.market == "pass_yds"].crps.mean()), 5), n=len(raw))


def _name_key(s):
    return "".join(ch for ch in str(s).lower() if ch.isalpha())


def verified_line_rows(recs):
    """Latest verified-pregame main line per (game, player, market): consensus line = median over books of each
    book's latest pre-start Over line. Joined to replay players by team + normalised name."""
    g = B.verified_lines()
    if g.empty:
        return pd.DataFrame()
    g = g[g.market.isin(LINE_MARKETS) & (g.selection == "Over") & (g.pregame_status == "verified_capture_before_start")]
    g = g.sort_values("snapshot_timestamp").groupby(["game_id", "player", "market", "bookmaker"]).tail(1)
    c = g.groupby(["game_id", "player", "market"]).agg(line=("line", "median"), books=("bookmaker", "nunique"),
                                                         last_capture=("snapshot_timestamp", "max")).reset_index()
    c["mk"] = c.market.map(LINE_MARKETS)
    c["nk"] = c.player.map(_name_key)
    by = {r["game_id"]: r for r in recs}
    rows = []
    for x in c.itertuples():
        r = by.get(x.game_id)
        if r is None:
            continue
        p = next((p for p in r["players"] if _name_key(p["name"]) == x.nk and p["settled"]), None)
        if p is None:
            continue
        rows.append(dict(game_id=x.game_id, player_id=p["player_id"], market=x.mk, line=float(x.line), books=x.books,
                         last_capture=x.last_capture, season=r["season"], week=r["week"]))
    return pd.DataFrame(rows)


def brier_at_lines(recs, lines, variants):
    if lines.empty:
        return pd.DataFrame()
    by = {r["game_id"]: r for r in recs}
    out = []
    for gid, L in lines.groupby("game_id"):
        r = by[gid]
        Xr = {k: v.astype(float) for k, v in np.load(r["_npz"]).items()}
        ctxs = B._ctx_stub(r)
        for vname, fn in variants.items():
            calib, w = fn(r)
            X = Xr if calib is None else B.joint_bias_reweight_weighted(
                Xr, ctxs, calib, np.random.default_rng(E.seed_for(5, gid, "joint_recal")), w)[0]
            for x in L.itertuples():
                p = next(p for p in r["players"] if p["player_id"] == x.player_id)
                if x.market == "rush_rec_yds":
                    draws, a = X[f"{x.player_id}|rushyds"] + X[f"{x.player_id}|recyds"], p["actual"]["rushyds"] + p["actual"]["recyds"]
                else:
                    stat = {v: k for k, v in E.MARKET.items()}[x.market]
                    if f"{x.player_id}|{stat}" not in X:
                        continue
                    draws, a = X[f"{x.player_id}|{stat}"], p["actual"][stat]
                if a == x.line:
                    continue
                po = float((draws > x.line).mean())
                out.append(dict(variant=vname, game_id=gid, player_id=x.player_id, market=x.market, line=x.line,
                                p_over=po, over=float(a > x.line), brier=(po - float(a > x.line)) ** 2,
                                season=r["season"], week=r["week"]))
    return pd.DataFrame(out)


def run_evaluation(d: str, out: str, log=print) -> int:
    os.makedirs(out, exist_ok=True)
    recs = B.load_runs(d)
    if not recs:
        log("NO_REPLAY_RECORDS")
        return 2
    blocks = {k: sum(B._in(k, r["season"], r["week"]) for r in recs) for k in B.SPLITS}
    log(f"games by block: {blocks}")
    legacy_art = json.load(open(LEGACY_FILE))
    legacy = np.asarray(legacy_art["markets"]["pass_yds"]["ginv"], dtype=float)
    pits = B.anchor_pits(recs)
    pits.to_csv(os.path.join(out, "anchor_pits.csv"), index=False)

    best, grid, raw_val = select_on_validation(recs, pits, legacy, log)
    log(f"selected on validation: {best}")
    maps = B.walk_forward_maps(recs, pits, best["K"])
    V = _variants_for(maps, best["weight"], legacy)
    test = B.evaluate_block(recs, "test", V)
    diag = B.evaluate_block(recs, "diagnostic", V)
    test.to_csv(os.path.join(out, "test_rows.csv.gz"), index=False)
    diag.to_csv(os.path.join(out, "diagnostic_rows.csv.gz"), index=False)

    # ---- late-season challenger: map from weeks >= 9 only, K/w chosen on 2025 wk9-18, scored on the same test
    lbest, lgrid, lraw = select_on_validation(recs, pits, legacy, log, block="late_validation", min_week=B.LATE_WEEK)
    log(f"late-season selected on 2025 wk9-18: {lbest}")
    lmaps = B.walk_forward_maps(recs, pits, lbest["K"], B.LATE_WEEK)
    LV = {"raw_mc": V["raw_mc"], "late_season": _variants_for(lmaps, lbest["weight"], legacy)["repaired"]}
    ltest = B.evaluate_block(recs, "test", LV)
    d_late = B.paired_delta(ltest, "raw_mc", "late_season")
    d_late.to_csv(os.path.join(out, "delta_late_season_vs_raw.csv"), index=False)
    B.summarize(ltest).to_csv(os.path.join(out, "late_season_summary.csv"), index=False)
    late_ok = (d_late.set_index("market").loc["pass_yds", "hi"] < 0 and not (d_late[d_late.market != "ALL"].lo > 0).any()
               and d_late.set_index("market").loc["ALL", "delta"] < 0 and lbest["weight"] > 0)

    summ = B.summarize(test)
    d_rep = B.paired_delta(test, "raw_mc", "repaired")
    d_leg = B.paired_delta(test, "raw_mc", "legacy_production")
    d_rl = B.paired_delta(test, "legacy_production", "repaired")
    by_pos = B.summarize(test, ("variant", "pos"))
    by_cat = B.summarize(test, ("variant", "category"))
    by_env = B.summarize(test, ("variant", "env"))
    rel = {v: B.reliability(test, v) for v in V}

    # Anchor-specific evidence size
    test_anchor_games = int(test[(test.variant == "raw_mc") & (test.market == "pass_yds")].game_id.nunique())
    test_anchor_obs = int(((test.variant == "raw_mc") & (test.market == "pass_yds")).sum())

    # Verified-line Brier (threshold component)
    lines = verified_line_rows(recs)
    lines.to_csv(os.path.join(out, "verified_lines_joined.csv"), index=False)
    br = brier_at_lines(recs, lines, V)
    brier = {}
    for blk in ("validation", "test"):
        sub = br[[B._in(blk, s, w) for s, w in zip(br.season, br.week)]] if not br.empty else br
        brier[blk] = ({} if sub.empty else
                      {v: dict(n=int(len(g)), games=int(g.game_id.nunique()), brier=round(float(g.brier.mean()), 4),
                               by_market={m: dict(n=int(len(x)), brier=round(float(x.brier.mean()), 4))
                                          for m, x in g.groupby("market")})
                       for v, g in sub.groupby("variant")})

    # Acceptance per market (distribution component)
    acc = {}
    worse = []
    for row in d_rep.itertuples():
        n_ok = row.n >= B.MIN_TEST_OBS
        better = row.delta < 0
        sig_better = row.hi < 0
        sig_worse = row.lo > 0
        if sig_worse and row.market != "ALL":
            worse.append(row.market)
        acc[row.market] = dict(n=row.n, games=row.games, crps_delta_vs_raw=row.delta, ci95=[row.lo, row.hi],
                               min_obs=n_ok, not_worse=bool(not sig_worse), improved=bool(better),
                               significant_improvement=bool(sig_better))
    a_pass = acc.get("pass_yds", {})
    distribution_status = ("VALIDATED" if (a_pass.get("significant_improvement") and test_anchor_games >= B.MIN_TEST_GAMES_ANCHOR
                                           and not worse and acc.get("ALL", {}).get("improved"))
                           else "NOT_VALIDATED")
    test_lines = brier.get("test") or {}
    market_status = ("BLOCKED_WITH_EVIDENCE" if not test_lines or test_lines.get("raw_mc", {}).get("n", 0) < B.MIN_TEST_OBS
                     else "VALIDATED" if test_lines["repaired"]["brier"] <= test_lines["raw_mc"]["brier"] else "NOT_VALIDATED")

    # Final map: fitted on every anchor PIT available (fit + validation + test) for prospective use only.
    final_map = B.fit_anchor_map(pits.pit.values, best["K"])
    art = dict(
        schema="sim-v7-bias-repair/1", engine=E.ENGINE_VERSION, engine_source_sha256=sorted({r["engine_source_sha256"] for r in recs}),
        engine_source_sha256_now=B.engine_source_hash(),
        feature_signature=list(B.REPLAY_FEATURES), feature_signature_hash=B.feature_signature_hash(),
        mechanism="engine.joint_bias_reweight: whole-row resample anchored on each starting QB's pass_yds PIT",
        as_of=datetime.now(timezone.utc).isoformat(),
        data_cutoff=str(max(r["gameday"] for r in recs)),
        splits={k: [[s, min(w), max(w)] for s, w in v] for k, v in B.SPLITS.items()},
        games_by_block=blocks, K_selected=best["K"], weight_selected=best["weight"],
        validation_grid=grid, validation_raw=raw_val,
        market_line_basis=("VERIFIED_PREGAME_SPORTSBOOK_SNAPSHOTS" if market_status == "VALIDATED" else "NONE_IN_TEST_BLOCK"),
        distribution_status=distribution_status, market_probability_status=market_status,
        holdout_scorecard=dict(phase="test", exact_engine_core_replay=True, exact_engine_full_pipeline=False,
                               full_pipeline_gap="defensive_profiles / shared_intelligence / lesson_draw / weather "
                                                 "inputs exist only for 2026 wk12+ pregame packets; not replayable",
                               anchor_test_games=test_anchor_games, anchor_test_obs=test_anchor_obs,
                               crps_delta_repaired_vs_raw=acc, markets_significantly_worse=worse,
                               legacy_vs_raw=d_leg.to_dict("records"), repaired_vs_legacy=d_rl.to_dict("records")),
        verified_line_brier=brier,
        late_season_challenger=dict(selected=lbest, grid=lgrid, raw=lraw, status=("VALIDATED_WITH_DISCLOSURE" if late_ok
                                    else "NOT_VALIDATED"), delta_vs_raw=d_late.to_dict("records"),
                                    disclosure="hypothesis formed after seeing anchor PIT means that included the "
                                               "2026 wk9-13 test block; also visible in 2024 and 2025 fit weeks"),
        markets={"pass_yds": {"ginv": np.round(final_map, 5).tolist(), "n_fit": int(len(pits)), "K": best["K"],
                              "weight": best["weight"]}},
        provenance=dict(pbp_2026=B.PBP_2026_REPLAY, rosters=B.ROSTERS, games=D.GAMES_FILE,
                        legacy_artifact=dict(file="engines/sim_v7/calibration_v7.json", engine=legacy_art.get("engine"))),
    )
    json.dump(art, open(os.path.join(out, "calibration_v732.json"), "w"), indent=1, default=float)
    tables = dict(summary=summ, delta_repaired_vs_raw=d_rep, delta_legacy_vs_raw=d_leg, delta_repaired_vs_legacy=d_rl,
                  by_position=by_pos, by_category=by_cat, by_environment=by_env)
    for k, t in tables.items():
        t.to_csv(os.path.join(out, f"{k}.csv"), index=False)
    if not diag.empty:
        B.summarize(diag).to_csv(os.path.join(out, "diagnostic_summary.csv"), index=False)
        B.paired_delta(diag, "raw_mc", "repaired").to_csv(os.path.join(out, "diagnostic_delta.csv"), index=False)
    json.dump(rel, open(os.path.join(out, "reliability.json"), "w"), indent=1)
    log(json.dumps(dict(distribution_status=distribution_status, market_status=market_status,
                        K=best["K"], weight=best["weight"], anchor_games=test_anchor_games), indent=1))
    log(d_rep.to_string())
    return 0


def run_compare(champ_dir: str, chall_dir: str, out: str, log=print, champion_allow_refused: bool = False) -> int:
    """Champion/challenger on raw MC: same games, same scoring, game-clustered paired CRPS deltas per block."""
    os.makedirs(out, exist_ok=True)
    A = {r["game_id"]: r for r in B.load_runs(champ_dir, "*", allow_refused_integrity=champion_allow_refused)}
    Cc = {r["game_id"]: r for r in B.load_runs(chall_dir, "*")}
    common = sorted(set(A) & set(Cc))
    res = {"champion_engine": sorted({A[g]["engine"] for g in common}),
           "challenger_engine": sorted({Cc[g]["engine"] for g in common}), "games": len(common), "blocks": {}}
    raw = {"raw_mc": lambda r: (None, 0.0)}
    for blk in ("validation", "test", "diagnostic", "late_validation"):
        da = B.evaluate_block([A[g] for g in common], blk, raw).assign(variant="champion")
        dc = B.evaluate_block([Cc[g] for g in common], blk, raw).assign(variant="challenger")
        if da.empty:
            continue
        df = pd.concat([da, dc], ignore_index=True)
        delta = B.paired_delta(df, "champion", "challenger")
        summ = B.summarize(df)
        delta.to_csv(os.path.join(out, f"delta_{blk}.csv"), index=False)
        summ.to_csv(os.path.join(out, f"summary_{blk}.csv"), index=False)
        B.summarize(df, ("variant", "pos")).to_csv(os.path.join(out, f"by_position_{blk}.csv"), index=False)
        res["blocks"][blk] = dict(delta=delta.to_dict("records"))
        log(f"== {blk}\n{delta.to_string()}")
    def verdict(blk):
        d = pd.DataFrame(res["blocks"].get(blk, {}).get("delta", []))
        if d.empty:
            return "NO_DATA"
        all_ = d.set_index("market").loc["ALL"]
        worse = d[(d.market != "ALL") & (d.lo > 0)].market.tolist()
        return dict(all_delta=float(all_.delta), all_ci=[float(all_.lo), float(all_.hi)], worse=worse,
                    passes=bool(all_.delta < 0 and not worse))
    res["verdict"] = {b: verdict(b) for b in res["blocks"]}
    res["accepted"] = bool(all(isinstance(res["verdict"].get(b), dict) and res["verdict"][b]["passes"]
                               for b in ("validation", "test")))
    json.dump(res, open(os.path.join(out, "compare.json"), "w"), indent=1, default=float)
    log(json.dumps(res["verdict"], indent=1))
    log(f"ACCEPTED={res['accepted']}")
    return 0

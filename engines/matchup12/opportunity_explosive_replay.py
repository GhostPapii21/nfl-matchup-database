"""Research-only read-only ablation, using the existing model.matrix/fit_logit.
Run from repo root:
  python -m engines.matchup12.opportunity_explosive_replay --cache-dir runs/matchup12 --out NEW_DIR
  python -m engines.matchup12.opportunity_explosive_replay --cache-dir runs/matchup12 --live-card runs/matchup12/pregame_2026_wk15/players.csv --native --out NEW_DIR
Do not use as a production probability, promote weights, or overwrite a forecast lock.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from . import model as M, features as F, volume_efficiency as V
from .opportunity_explosive import KEY, PROXY, NATIVE, RESEARCH, cached_features, from_repo, unique

BASE = list(dict.fromkeys(F.BASE + V.VOL + V.EFF))
DIB = ["dib_secondary", "dib_front", "dib_lb_checkdown"]
# Incomplete inputs are preserved in the exported features. For research model
# matrix only: train medians and explicit missing indicators (no test-data fit).
STEPS = {
    "existing_volume_efficiency": [],
    "plus_explosive_opportunity": ["ox_expected_20"],
    "plus_positional_zone": ["ox_expected_20", "ox_pos_ypt", "ox_zone_overlap"],
    "plus_qb_and_rush": PROXY,
}
NATIVE_STEPS = {
    "existing_volume_efficiency": [],
    "plus_explosive_opportunity": ["ox_expected_20", "ox_expected_30"],
    "plus_positional_zone": ["ox_expected_20", "ox_expected_30", "ox_pos_ypt", "ox_zone_ypt"],
    "plus_qb_and_rush": list(dict.fromkeys(NATIVE + ["ox_zone_ypt"])),
}
LIMITS = ["historical candidate eligibility uses same-game offensive snaps",
          "historical QB identity uses actual-game passer",
          "cached features include retrospective absence/weather/market context",
          "weeks 9-14 already examined, not an untouched holdout",
          "not equivalent to champion + defensive-injury model",
          "no production, no memory write"]


def fingerprint(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(cache, season):
    a = cache / f"features_{season}.parquet"
    b = cache / f"volume_efficiency_{season}.parquet"
    f, v = unique(pd.read_parquet(a)), unique(pd.read_parquet(b))
    if set(map(tuple, f[KEY].to_numpy())) != set(map(tuple, v[KEY].to_numpy())):
        raise ValueError("feature/volume identity mismatch")
    x = f.merge(v, on=KEY, validate="one_to_one")
    return x, {str(a.name): fingerprint(a), str(b.name): fingerprint(b)}


def predict(train, test, feats):
    if not set(feats) <= set(train.columns) or not set(feats) <= set(test.columns):
        raise ValueError("missing required model input column")
    tr, te = train.copy(), test.copy()
    cols = []
    for c in feats:
        tr[c] = pd.to_numeric(tr[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
        te[c] = pd.to_numeric(te[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
        if c.startswith("ox_"):
            if tr[c].notna().sum() == 0:
                continue
            n = c + "_missing"
            tr[n], te[n] = tr[c].isna().astype(int), te[c].isna().astype(int)
            med = tr[c].median()
            tr[c], te[c] = tr[c].fillna(med), te[c].fillna(med)
            cols.append(n)
        cols.append(c)
    x, mu, sd = M.matrix(tr, cols)
    y, pp = tr.breakout.to_numpy(float), tr.ppr.to_numpy(float)
    xt, _, _ = M.matrix(te, cols, mu, sd)
    log = M.fit_logit(x, y)
    mean = M.fit_ridge(x, pp)
    p = 1 / (1 + np.exp(-np.clip(log["b0"] + xt @ np.asarray(log["w"]), -30, 30)))
    return p, mean["b0"] + xt @ np.asarray(mean["w"])


def evaluate(d, steps, weeks, base=BASE):
    out = {}
    for n, extra in steps.items():
        rows, selected = [], []
        for w in weeks:
            train, test = d[d.week < w], d[d.week == w]
            if train.empty or len(test) < 10:
                raise ValueError(f"insufficient week {w} history/candidates")
            p, mean = predict(train, test, base + extra)
            a = test.assign(ox_rank_score=p, mean=mean).sort_values(
                ["ox_rank_score", "game_id", "team", "player_id"], ascending=[False, True, True, True])
            top = a.head(10)
            selected.extend(top[KEY + ["pos", "breakout"]].to_dict("records"))
            rows.append({"week": w, "hits": int(top.breakout.sum()), "calls": len(top),
                         "rmse": float(np.sqrt(np.mean((test.ppr - mean) ** 2))),
                         "brier": float(np.mean((test.breakout - p) ** 2)),
                         "wr_missed_outside20": int(a.iloc[20:].query("pos == 'WR'").breakout.sum()),
                         "rb_missed_outside20": int(a.iloc[20:].query("pos == 'RB'").breakout.sum())})
        picks = pd.DataFrame(selected)
        out[n] = {"hits": int(sum(x["hits"] for x in rows)), "calls": int(sum(x["calls"] for x in rows)),
                  "mean_weekly_rmse": float(np.mean([x["rmse"] for x in rows])),
                  "mean_weekly_brier": float(np.mean([x["brier"] for x in rows])),
                  "position_picks": {pos: {"hits": int(g.breakout.sum()), "calls": len(g)}
                                     for pos, g in picks.groupby("pos")},
                  "weeks": rows}
    return out


def reference(path, data):
    """Frozen 31/60 rankings reference, not a refit or a new validation.
    Report coverage against same 2026 cached identities, not falsely claim identical universes."""
    r = pd.read_csv(path).sort_values(["week", "rank"]).drop_duplicates(["week", "game_id", "team", "player_id"])
    picks = r.groupby("week", sort=True).head(10)
    ids = ["week", "game_id", "team", "player_id"]
    overlap = r.merge(data[ids], on=ids, how="inner", validate="one_to_one")
    return {"hits": int(picks.breakout.sum()), "calls": len(picks), "reference_rows": len(r),
            "shared_rows": len(overlap), "cache_rows": len(data[data.week.isin(r.week)]),
            "note": "frozen retrospective champion reference only", "sha256": fingerprint(path)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True, help="new research output directory, must not exist")
    ap.add_argument("--native", action="store_true")
    ap.add_argument("--live-card", type=Path)
    ap.add_argument("--reference", type=Path)
    ap.add_argument("--shared-target-budget-input", type=Path, help="JSON mapping season to complete pregame manifests; retrospective research only")
    a = ap.parse_args(argv)
    if a.shared_target_budget_input and not a.native:
        ap.error("--shared-target-budget-input requires --native")
    budget_inputs = json.loads(a.shared_target_budget_input.read_text()) if a.shared_target_budget_input else None
    a.out.mkdir(parents=True, exist_ok=False)
    report = RESEARCH | {"mode": "native" if a.native else "cached_proxy",
                         "limitations": LIMITS, "promotion": "not_evaluated_on_untouched_holdout"}
    steps = dict(NATIVE_STEPS if a.native else STEPS)
    if budget_inputs is not None:
        from .shared_target_budget import add_budget_features, BUDGET_FEATURES
        steps["competitive_target_budget"] = [c for c in steps["plus_qb_and_rush"] if c not in ("ox_expected_20", "ox_expected_30", "ox_qb_explosive_interaction")] + BUDGET_FEATURES
        report["shared_budget_manifest_sha256"] = fingerprint(a.shared_target_budget_input)
        report["limitations"] = report["limitations"] + ["manifest timestamps are asserted input evidence; no untouched holdout certified"]
    base = BASE + DIB if a.native else BASE
    report["feature_sets"] = {k: base + v for k, v in steps.items()}
    if a.native:
        from . import edge_layer as E
        report["limitations"] = [x for x in report["limitations"] if not x.startswith("not equivalent")] + [
            "champion-family features reconstructed; verify exact ranking parity before claiming a champion comparison"]
    for s, end in [(2025, 18), (2026, 14)]:
        d, hashes = load(a.cache_dir, s)
        x = from_repo(E.add_components(d, s), s) if a.native else cached_features(d, d)
        if budget_inputs is not None:
            x = add_budget_features(x, budget_inputs[str(s)])
        report[str(s)] = {"input_sha256": hashes, "row_count": len(x),
                          "coverage": {c: int(x[c].notna().sum()) for c in steps["plus_qb_and_rush"]},
                          "ablation": evaluate(x, steps, range(9, end + 1), base)}
        if s == 2026 and a.reference:
            report["frozen_reference"] = reference(a.reference, d)
        if s == 2026 and a.live_card:
            card = pd.read_csv(a.live_card)
            if not card.season.eq(s).all() or card.week.nunique() != 1 or not card.week.gt(end).all():
                raise ValueError("live card must be 2026 and strictly after replay end")
            # Attach to a copy, not a forecast lock. No verified inactive receipt/market price assumed.
            live = from_repo(E.add_components(card, s, live_week=int(card.week.iloc[0])), s) if a.native else cached_features(card, d)
            chosen = "plus_qb_and_rush"
            if budget_inputs is not None:
                live = add_budget_features(live, budget_inputs["live"])
                chosen = "competitive_target_budget"
            p, _ = predict(x, live, base + steps[chosen])
            live["ox_research_rank_score"] = p
            live["research_only"], live["projection_ready"], live["production_weight"] = True, False, 0.0
            cols = KEY + ["name", "pos", "exp_targets", "exp_carries"] + [c for c in live if c.startswith("ox_")] + list(RESEARCH)
            live[cols].sort_values("ox_research_rank_score", ascending=False).to_csv(a.out / "live_research.csv", index=False)
            report["live"] = {"rows": len(live), "input_sha256": fingerprint(a.live_card),
                              "note": "draft research input, no authenticated active roster or price lock"}
    (a.out / "results.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({s: {k: v["hits"] for k,v in report[s]["ablation"].items()} for s in ("2025","2026")}))


if __name__ == "__main__":
    main()

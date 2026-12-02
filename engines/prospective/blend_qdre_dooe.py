"""Frozen prospective candidate: 50/50 average of QDRE-N and DOOE Eq D dropback-outcome probabilities.

Pre-registration (written 2026-12-02, before Week 13 kickoff; see PREREGISTRATION.md next to the frozen files):
  * Candidate: p_blend = 0.5 * p_DOOE_EqD + 0.5 * p_QDRE_N over {pass (target/untargeted/throwaway), sack, scramble}.
  * Fixed settings (no retuning, ever, for this candidate): QDRE k_n = 50, pressure model MParams(k=50,
    half_life=365, off="qb_id"); DOOE models.fit(cutoff, use_personnel=False) defaults; weights 0.5 / 0.5.
  * Baseline: DOOE Eq D alone (the model already used in simulation).
  * Metric: 3-class log loss per dropback; paired game-level bootstrap (B=2000, seed 7), 90% interval.
  * Untouched evaluation: 2026 weeks 13, 14, 15, 16, pooled. Each week's models are fitted with only plays before
    that week's first kickoff and frozen to disk BEFORE kickoff (`freeze`). Scoring (`score`) only reads frozen files.
  * Decision rule: the blend may replace DOOE Eq D only if the pooled 90% interval of (DOOE loss - blend loss) is
    entirely above 0. Anything else = stays rejected. Weekly results are reported but do not trigger changes.

    python -m engines.prospective.blend_qdre_dooe freeze --season 2026 --week 13 --out research/prospective_blend/2026_wk13
    python -m engines.prospective.blend_qdre_dooe score  --frozen research/prospective_blend/2026_wk13 [...more weeks] --out R.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pickle
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
WEIGHTS = (0.5, 0.5)                    # (DOOE, QDRE) - frozen
KN = 50.0
MPARAMS = dict(k=50, half_life=365.0, off="qb_id")
CODE = ["engines/prospective/blend_qdre_dooe.py", "engines/spatial/qdre.py", "engines/spatial/charting.py",
        "engines/dooe/models.py", "engines/dooe/data.py", "engines/dooe/glm.py"]
EPS = 1e-9


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def first_kickoff(season: int, week: int) -> str:
    from engines.spatial import data as SD
    g = SD.games()
    g = g[(g.season == season) & (g.week == week)]
    if g.empty:
        raise SystemExit(f"{season} wk{week} not in the schedule data; pass --cutoff (first kickoff date)")
    return str(pd.to_datetime(g.game_date).min().date())


def freeze(season: int, week: int, out: Path, cutoff: str | None = None):
    from engines.dooe import models as DM
    from engines.spatial.charting import ledger
    from engines.spatial.qdre import MParams, outcome_tables, pressure_model
    cutoff = cutoff or first_kickoff(season, week)
    out.mkdir(parents=True, exist_ok=True)
    P = DM.fit(cutoff, use_personnel=False)
    L = ledger()
    L = L[L.qb_id.notna()]
    H = L[L.game_date < cutoff]
    assert H.game_date.max() < cutoff
    mp = MParams(**MPARAMS)
    lg, off, de = pressure_model(H, cutoff, mp)
    tabs = outcome_tables(H, cutoff, KN)
    with open(out / "dooe_dbout.pkl", "wb") as f:
        pickle.dump(P.dbout, f)
    with open(out / "qdre_tables.pkl", "wb") as f:
        pickle.dump({"lg": lg, "off": off, "de": de, "tabs": tabs, "mparams": MPARAMS, "kn": KN}, f)
    try:
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        head = None
    man = {"candidate": "qdre_N_dooe_eqD_blend_50_50", "season": season, "week": week, "cutoff": cutoff,
           "frozen_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "git_head": head,
           "weights": {"dooe": WEIGHTS[0], "qdre": WEIGHTS[1]}, "kn": KN, "mparams": MPARAMS,
           "history_rows": int(len(H)), "history_max_date": str(H.game_date.max()),
           "code_sha256": {c: sha(ROOT / c) for c in CODE},
           "frozen_sha256": {p.name: sha(p) for p in (out / "dooe_dbout.pkl", out / "qdre_tables.pkl")}}
    (out / "manifest.json").write_text(json.dumps(man, indent=1))
    return man


def _verify(fz: Path):
    man = json.loads((fz / "manifest.json").read_text())
    for n, h in man["frozen_sha256"].items():
        assert sha(fz / n) == h, f"frozen file changed: {fz / n}"
    changed = [c for c, h in man["code_sha256"].items() if (ROOT / c).exists() and sha(ROOT / c) != h]
    return man, changed


def score_week(fz: Path):
    """Scores one frozen week on its actual dropbacks. Only frozen parameters are used."""
    from engines.dooe import data as DD, models as DM
    from engines.spatial.charting import ledger
    from engines.spatial.qdre import predict_outcomes, predict_pressure
    man, changed = _verify(fz)
    dbout = pickle.load(open(fz / "dooe_dbout.pkl", "rb"))
    Q = pickle.load(open(fz / "qdre_tables.pkl", "rb"))
    cutoff, season, week = man["cutoff"], man["season"], man["week"]
    nxt = (pd.Timestamp(cutoff) + pd.Timedelta(days=6)).strftime("%Y-%m-%d")
    S = DD.scrimmage(nxt, cutoff)
    B = S[S.is_db & S.dbout.isin(DD.DB_OUT)].copy()
    if B.empty:
        return None, man, changed
    Xb = DM.feat_db(B.down, B.ydstogo, B.yardline_100, B.margin, B.game_seconds_remaining, B.half_seconds_remaining, B.qtr)
    gb = {"qb": dbout.level_index("qb", B.passer_player_id.fillna(B.rusher_player_id).astype(str).values),
          "off": dbout.level_index("off", (B.posteam.astype(str) + "_" + B.season.astype(str)).values)}
    if "def" in dbout.groups_meta:
        gb["def"] = dbout.level_index("def", (B.defteam.astype(str) + "_" + B.season.astype(str)).values)
    pr = dbout.proba(Xb, gb)
    dd = pd.DataFrame(np.column_stack([pr[:, 0] + pr[:, 1], pr[:, 2], pr[:, 3]]), columns=["d_pass", "d_sack", "d_scr"])
    dd["game_id"], dd["play_id"] = B.game_id.values, B.play_id.astype(float).values
    L = ledger()
    G = L[(L.season == season) & (L.week == week) & L.qb_id.notna()]
    G = G[G.outcome.isin(("sack", "scramble", "throwaway", "target", "untargeted"))].copy()
    pi = predict_pressure(Q["lg"], Q["off"], Q["de"], G[Q["mparams"]["off"]].values, G.defteam.values)
    q = predict_outcomes(Q["tabs"], G.qb_id.values, pi)
    G["q_pass"], G["q_sack"], G["q_scr"] = q[:, 2] + q[:, 3], q[:, 0], q[:, 1]
    G["play_id"] = G.play_id.astype(float)
    m = G.merge(dd, on=["game_id", "play_id"], how="inner")
    y = m.outcome.map({"sack": 1, "scramble": 2}).fillna(0).astype(int).values
    D3 = m[["d_pass", "d_sack", "d_scr"]].values
    Q3 = m[["q_pass", "q_sack", "q_scr"]].values
    D3, Q3 = D3 / D3.sum(1, keepdims=True), Q3 / Q3.sum(1, keepdims=True)
    B3 = WEIGHTS[0] * D3 + WEIGHTS[1] * Q3
    ix = np.arange(len(y))
    r = pd.DataFrame({"season": season, "week": week, "game_id": m.game_id.values, "play_id": m.play_id.values, "y": y,
                      "ll_dooe": -np.log(np.clip(D3[ix, y], EPS, 1)), "ll_qdre": -np.log(np.clip(Q3[ix, y], EPS, 1)),
                      "ll_blend": -np.log(np.clip(B3[ix, y], EPS, 1))})
    return r, man, changed


def boot(diff_by_game: pd.Series, B=2000, seed=7):
    rng = np.random.default_rng(seed)
    v = diff_by_game.values
    idx = rng.integers(0, len(v), (B, len(v)))
    bs = v[idx].mean(1)
    return float(v.mean()), float(np.quantile(bs, 0.05)), float(np.quantile(bs, 0.95))


def score(frozen_dirs, out):
    rows, info = [], []
    for d in frozen_dirs:
        r, man, changed = score_week(Path(d))
        info.append({"dir": str(d), "week": man["week"], "frozen_utc": man["frozen_utc"], "cutoff": man["cutoff"],
                     "code_changed_since_freeze": changed, "dropbacks": 0 if r is None else int(len(r))})
        if r is not None:
            rows.append(r)
    res = {"weeks": info}
    if rows:
        R = pd.concat(rows, ignore_index=True)
        g = R.groupby("game_id")[["ll_dooe", "ll_qdre", "ll_blend"]].sum()
        n = R.groupby("game_id").size()
        res["pooled"] = {"dropbacks": int(len(R)), "games": int(len(g)),
                         "mean_ll": {k: float(R[k].mean()) for k in ("ll_dooe", "ll_qdre", "ll_blend")},
                         "blend_gain_vs_dooe": boot((g.ll_dooe - g.ll_blend) / n),
                         "qdre_gain_vs_dooe": boot((g.ll_dooe - g.ll_qdre) / n)}
        lo = res["pooled"]["blend_gain_vs_dooe"][1]
        res["decision"] = ("PASS: blend may replace DOOE Eq D" if lo > 0 and len({i["week"] for i in info}) >= 4
                           else "NOT PASSED (needs pooled wk13-16 with 90% CI above 0)")
    Path(out).write_text(json.dumps(res, indent=1))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    f = sp.add_parser("freeze")
    f.add_argument("--season", type=int, required=True)
    f.add_argument("--week", type=int, required=True)
    f.add_argument("--cutoff")
    f.add_argument("--out", required=True)
    s = sp.add_parser("score")
    s.add_argument("--frozen", nargs="+", required=True)
    s.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "freeze":
        print(json.dumps(freeze(a.season, a.week, Path(a.out), a.cutoff), indent=1))
    else:
        print(json.dumps(score(a.frozen, a.out), indent=1))


if __name__ == "__main__":
    main()

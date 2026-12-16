"""Re-test of the losing-streak factor ('lose2': team lost its previous 2 games) on new games only.

Test set: 2026 Weeks 11-14 (games played after the Nov 22 study). Everything else is fit on rows before 2026 Week 11:
  * base yards/targets GLMs: test_context's equations, fit on 2022-2024 (unchanged),
  * context multipliers: Poisson GLM with offset log(base projection), all 13 situations, fit on rows before 2026 W11.
Holdout checks on Weeks 11-14:
  1. lose2 coefficient estimated on the test rows alone (offset = log of the base projection times the pre-W11 model's
     other situation multipliers): direction, size and significance (|z| > 1.96);
  2. test deviance and MAE of the base projection, the pre-W11 context model, and the pre-W11 lose2-only model.
Decision rule (set by the scheduled task before running): adopt only if lose2 is significant on Weeks 11-14 with the
same direction as before (about -5% receiving yards). Writes retest_lose2.json.

    python3 -c "from pathlib import Path; from pregame.sources import fetch_all; [fetch_all(y, Path('pregame/.cache')) for y in range(2022, 2027)]"
    python3 research/receiver_volatility_2026-11-14/build_table.py
    python3 research/context_effects_2026-11-22/retest_lose2.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_context as T  # noqa: E402

E, S = T.E, T.S
CTX = ["off_bye", "short_week", "intl", "after_intl", "wet", "windy", "cold", "indoor", "lose2", "win3", "home", "qb_new", "div"]
TEST_SEASON, TEST_WEEKS = 2026, (11, 12, 13, 14)


def dev(y, mu):
    y = np.asarray(y, float); mu = np.asarray(mu, float)
    return float(2 * np.sum(np.where(y > 0, y * np.log(np.where(y > 0, y, 1) / mu), 0) - (y - mu)))


def frame():
    r = E.prep(S.load())
    tr = r[r.season.isin(S.TRAIN)]
    Xy = ["log_tgt", "log_ypt", "imp_c", "log_def_pos"]; Xt = ["log_tgt", "imp_c", "log_def_pos"]
    my = sm.GLM(tr.y_yds, sm.add_constant(tr[Xy]), family=sm.families.Poisson()).fit(scale="X2")
    mt = sm.GLM(tr.y_tgt, sm.add_constant(tr[Xt]), family=sm.families.Poisson()).fit(scale="X2")
    r["pred_yds"] = my.predict(sm.add_constant(r[Xy], has_constant="add"))
    r["pred_tgt"] = mt.predict(sm.add_constant(r[Xt], has_constant="add"))
    r = r.merge(T.context(), on=["season", "week", "game_id", "team"], how="left")
    outdoor = ~r.roof.isin(["dome", "closed"])
    r["windy"] = (outdoor & (r.wind.fillna(0) >= 15)).astype(int)
    r["cold"] = (outdoor & (r.temp.fillna(60) <= 32)).astype(int)
    r["indoor"] = (~outdoor).astype(int)
    r["qb_new"] = r.qb_changed.fillna(0).astype(int)
    r[CTX] = r[CTX].fillna(0)
    return r


def main():
    r = frame()
    is_test = (r.season == TEST_SEASON) & r.week.isin(TEST_WEEKS)
    before = (r.season < TEST_SEASON) | ((r.season == TEST_SEASON) & (r.week < min(TEST_WEEKS)))
    trn, tst = r[before], r[is_test]
    out = {"rows_train": int(len(trn)), "rows_test": int(len(tst)), "test": f"{TEST_SEASON} weeks {TEST_WEEKS[0]}-{TEST_WEEKS[-1]}",
           "train": f"2022 to {TEST_SEASON} week {min(TEST_WEEKS) - 1}", "test_lose2_rows": int(tst.lose2.sum()),
           "test_lose2_team_games": int(tst[tst.lose2 == 1][["game_id", "team"]].drop_duplicates().shape[0]), "effects": {}}
    for target, pred in (("y_yds", "pred_yds"), ("y_tgt", "pred_tgt")):
        m_all = sm.GLM(trn[target], sm.add_constant(trn[CTX]), family=sm.families.Poisson(), offset=np.log(trn[pred])).fit(scale="X2")
        m_l2 = sm.GLM(trn[target], sm.add_constant(trn[["lose2"]]), family=sm.families.Poisson(), offset=np.log(trn[pred])).fit(scale="X2")
        b, se = m_all.params["lose2"], m_all.bse["lose2"]
        # holdout-only estimate of lose2, other situations held at their pre-W11 multipliers
        others = [c for c in CTX if c != "lose2"]
        off = np.log(tst[pred]) + m_all.params["const"] + tst[others].values @ m_all.params[others].values
        m_te = sm.GLM(tst[target], sm.add_constant(tst[["lose2"]], has_constant="add"),
                      family=sm.families.Poisson(), offset=off).fit(scale="X2")
        bt, st = m_te.params["lose2"], m_te.bse["lose2"]
        mu_base = tst[pred]
        mu_all = m_all.predict(sm.add_constant(tst[CTX], has_constant="add"), offset=np.log(tst[pred]))
        mu_l2 = m_l2.predict(sm.add_constant(tst[["lose2"]], has_constant="add"), offset=np.log(tst[pred]))
        sub = tst[tst.lose2 == 1]
        out["effects"][target] = {
            "train_lose2": {"multiplier": round(float(np.exp(b)), 3), "ci95": [round(float(np.exp(b - 1.96 * se)), 3), round(float(np.exp(b + 1.96 * se)), 3)],
                            "z": round(float(b / se), 2)},
            "test_lose2": {"multiplier": round(float(np.exp(bt)), 3), "ci95": [round(float(np.exp(bt - 1.96 * st)), 3), round(float(np.exp(bt + 1.96 * st)), 3)],
                           "z": round(float(bt / st), 2), "significant": bool(abs(bt / st) > 1.96), "same_direction": bool(bt < 0),
                           "raw_actual_vs_base_projection": round(float(sub[target].sum() / sub[pred].sum()), 3) if len(sub) else None,
                           "raw_actual_vs_base_projection_not_lose2": round(float(tst.loc[tst.lose2 == 0, target].sum() / tst.loc[tst.lose2 == 0, pred].sum()), 3)},
            "test_deviance": {"base": round(dev(tst[target], mu_base), 1), "all_context": round(dev(tst[target], mu_all), 1), "lose2_only": round(dev(tst[target], mu_l2), 1)},
            "test_mae": {"base": round(float(np.mean(np.abs(tst[target] - mu_base))), 3), "all_context": round(float(np.mean(np.abs(tst[target] - mu_all))), 3),
                         "lose2_only": round(float(np.mean(np.abs(tst[target] - mu_l2))), 3)},
        }
    y = out["effects"]["y_yds"]["test_lose2"]
    out["decision"] = "ADOPT" if (y["significant"] and y["same_direction"]) else "DID_NOT_HOLD"
    (HERE / "retest_lose2.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()

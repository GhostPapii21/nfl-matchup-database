"""2026 weeks 10-12 check of the injury findings (lockbox weeks 13+ excluded), using rows.csv (open/close FanDuel lines).
Needs a fresh nflverse injuries_2026.parquet: pass its path as argv[1]
(https://github.com/nflverse/nflverse-data/releases/download/injuries/injuries_2026.parquet).
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from injury_build import itype  # noqa: E402
i = pd.read_parquet(sys.argv[1]); i = i[(i.week <= 12) & (i.game_type == "REG")].drop_duplicates(["week", "gsis_id"], keep="last")
i["inj_type"] = i.report_primary_injury.fillna(i.practice_primary_injury).map(itype)
i["prac"] = i.practice_status.map({"Full Participation in Practice": "FP", "Limited Participation in Practice": "LP", "Did Not Participate In Practice": "DNP"})
r = pd.read_csv(HERE / "rows.csv"); r = r[r.actual.notna() & r.gsis_id.notna()]
r = r.merge(i[["week", "gsis_id", "report_status", "prac", "inj_type"]], on=["week", "gsis_id"], how="left")
pay = lambda a: np.where(a > 0, a / 100, 100 / -np.minimum(a, -100))
r["uh"] = r.actual < r.line_c; r["ru"] = np.where(r.uh, pay(r.under_c), -1.0)
r["mv"] = r.p_over_nv_c + r.vf_shift.fillna(0) - r.p_over_nv_o
grp = {"not listed": r[r.report_status.isna() & r.prac.isna()], "practice-only": r[r.report_status.isna() & r.prac.notna()],
       "practice-only hamstring/ankle": r[r.report_status.isna() & r.prac.notna() & r.inj_type.isin(["hamstring", "ankle"])],
       "Questionable": r[r.report_status == "Questionable"]}
for k, x in grp.items():
    print(f"{k}: n={len(x)} games={x.game_id.nunique()} under hit={x.uh.mean():.3f} under ROI={x.ru.mean():+.3f} "
          f"open->close move toward over={100 * x.mv.mean():+.2f} pts")

"""Full offensive personnel census + emerging-role alerts (Phase 6).

Every rostered skill player of a team for a week gets exactly one row: PROJECTED (with the reason he is in the
modeled set) or an explicit exclusion reason. No minimum projection is invented for anyone.

Reason codes:
  PROJECTED_IN_BASE_MODEL       in the frozen sim_v7 modeled set
  PROJECTED_CENSUS_ADDED        active (weekly roster ACT) but missing from the base model; added by the census
  EXCLUDED_OFFICIAL_OR_BOARD    in the board's Out/IR/Doubtful/official-inactive exclude list
  EXCLUDED_ROSTER_INACTIVE      weekly roster status INA (game-day inactive)
  EXCLUDED_RESERVE              RES (IR/PUP/NFI/suspended)
  EXCLUDED_PRACTICE_SQUAD       DEV (not elevated)
  EXCLUDED_NOT_ON_ROSTER        CUT/RET/traded
Emerging-role flags (pregame-only inputs): SNAP_RISE (last-game snap share >= 1.5x prior ewm and >= 35%),
TARGET_RISE (last 2 games targets per snap above season rate by >= 50%), TEAMMATE_OUT (a same-position player
with >= 15% target share is excluded this week), NEW_TO_ROLE (< 3 games with snaps on this team).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import data as D

SKILL = ("WR", "TE", "RB", "FB")
STATUS_REASON = {"INA": "EXCLUDED_ROSTER_INACTIVE", "RES": "EXCLUDED_RESERVE", "DEV": "EXCLUDED_PRACTICE_SQUAD",
                 "CUT": "EXCLUDED_NOT_ON_ROSTER", "RET": "EXCLUDED_NOT_ON_ROSTER", "TRD": "EXCLUDED_NOT_ON_ROSTER",
                 "TRC": "EXCLUDED_NOT_ON_ROSTER", "TRT": "EXCLUDED_NOT_ON_ROSTER", "EXE": "EXCLUDED_NOT_ON_ROSTER"}


def census(team: str, season: int, week: int, cutoff: str, base_model: set, exclude: set) -> pd.DataFrame:
    r = D.roster_2026()
    r = r[(r.team == team) & (r.season == season) & (r.position.isin(SKILL))]
    # the upcoming week's roster is usually not published yet: use the team's latest roster week up to it
    wk = week if (r.week == week).any() else (int(r.loc[r.week < week, "week"].max()) if (r.week < week).any() else week)
    r = r[r.week == wk]
    s = D.snaps()
    s = s[(s.team == team) & (s.game_date < cutoff)].sort_values("game_date")
    T = D.targets(cutoff)
    T = T[T.posteam == team]
    tt = T.groupby("game_id").size()
    rows = []
    shares = (T.groupby("receiver_player_id").size() / max(len(T), 1)).to_dict()
    for x in r.itertuples(index=False):
        pid = x.gsis_id
        if pid in exclude:
            reason = "EXCLUDED_OFFICIAL_OR_BOARD"
        elif x.status != "ACT":
            reason = STATUS_REASON.get(x.status, f"EXCLUDED_STATUS_{x.status}")
        elif pid in base_model:
            reason = "PROJECTED_IN_BASE_MODEL"
        else:
            reason = "PROJECTED_CENSUS_ADDED"
        ps = s[s.gsis_id == pid]
        flags = []
        if len(ps) >= 2:
            prev = ps.offense_pct.iloc[:-1].ewm(alpha=0.3).mean().iloc[-1]
            last = ps.offense_pct.iloc[-1]
            if last >= 0.35 and last >= 1.5 * max(prev, 0.01):
                flags.append("SNAP_RISE")
        if 0 < len(ps) < 3:
            flags.append("NEW_TO_ROLE")
        pt = T[T.receiver_player_id == pid]
        if len(ps) >= 4 and len(pt):
            g2 = list(ps.game_id.iloc[-2:])
            rate2 = (pt.game_id.isin(g2).sum()) / max(ps.offense_snaps.iloc[-2:].sum(), 1)
            rate = len(pt) / max(ps.offense_snaps.sum(), 1)
            if rate2 >= 1.5 * rate and pt.game_id.isin(g2).sum() >= 5:
                flags.append("TARGET_RISE")
        rows.append(dict(team=team, week=week, player_id=pid, name=x.full_name, position=x.position,
                         roster_status=x.status, reason=reason, season_target_share=round(shares.get(pid, 0.0), 4),
                         games_with_snaps=int(len(ps)),
                         last_snap_pct=float(ps.offense_pct.iloc[-1]) if len(ps) else np.nan, role_flags=flags))
    df = pd.DataFrame(rows)
    if len(df):
        out_pos = df[df.reason.str.startswith("EXCLUDED") & (df.season_target_share >= 0.15)].position.tolist()
        df["role_flags"] = [f + (["TEAMMATE_OUT"] if p in out_pos and r_.startswith("PROJECTED") else [])
                       for f, p, r_ in zip(df["role_flags"], df["position"], df["reason"])]
    return df

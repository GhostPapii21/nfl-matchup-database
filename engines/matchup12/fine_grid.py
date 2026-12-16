"""Research-only display grid. Do not feed into the existing 12-zone model."""
import numpy as np
import pandas as pd

LANES = ("left", "middle", "right")
EDGES = [-np.inf, -10, -5, 0, 5, 10, 15, 20, 25, 30, np.inf]
BANDS = ("<-10", "-10 to <-5", "-5 to <0", "0–4", "5–9", "10–14",
         "15–19", "20–24", "25–29", "30+")
MIN_SAMPLE = 12

def display_grid(pbp, before_week, defense=None, position=None):
    """One season's pre-week target ledger; optional position from a verified roster join.
    Missing destinations are reported separately. Yards are actual receiving yards,
    depth is air yards. No interpolation of coarse cells or imputation of unknowns.
    """
    t = pbp.loc[(pbp.week < before_week) & pbp.pass_attempt.eq(1)
                & pbp.receiver_player_id.notna() & pbp.sack.eq(0)
                & pbp.two_point_attempt.eq(0)].copy()
    if position is not None:
        t = t[t["position"].eq(position)].copy()
    t["depth"] = pd.cut(t.air_yards, EDGES, labels=BANDS, right=False)
    t["lane"] = t.pass_location
    known = t.depth.notna() & t.lane.isin(LANES)
    t["yards"] = t.receiving_yards.where(t.complete_pass.eq(1), 0)
    def cells(rows):
        return rows.groupby(["depth", "lane"], observed=True).agg(
            targets=("complete_pass", "size"), completions=("complete_pass", "sum"),
            yards=("yards", lambda x: x.sum(min_count=len(x))))
    league = cells(t[known])
    if defense is not None:
        t = t[t.defteam.eq(defense)]
    observed = cells(t[t.depth.notna() & t.lane.isin(LANES)])
    result = []
    for depth in BANDS:
        for lane in LANES:
            key = (depth, lane)
            n = int(observed.loc[key, "targets"]) if key in observed.index else 0
            y = float(observed.loc[key, "yards"]) if n else None
            y = y if y is not None and np.isfinite(y) else None
            ln = int(league.loc[key, "targets"]) if key in league.index else 0
            ly = float(league.loc[key, "yards"]) if ln else None
            baseline = ly / ln if ln and np.isfinite(ly) else None
            ypt = y / n if y is not None and n else None
            shrunk = (y + 25 * baseline) / (n + 25) if y is not None and baseline is not None else None
            ratio = shrunk / baseline if shrunk is not None and baseline and baseline > 0 else None
            color = ("insufficient" if n < MIN_SAMPLE or ratio is None else
                     "vulnerable" if ratio >= 1.15 else
                     "strong" if ratio <= .85 else "neutral")
            result.append(dict(depth=depth, lane=lane, targets=n,
                completions=int(observed.loc[key, "completions"]) if n else 0,
                yards=y, yards_per_target=ypt, league_ypt=baseline,
                shrunk_ypt=shrunk, relative_ypt=ratio, color=color))
    return dict(cells=result, unknown_destination=int((~(t.depth.notna() & t.lane.isin(LANES))).sum()),
                target_count=len(t), numerical_weight=0, projection_ready=False)

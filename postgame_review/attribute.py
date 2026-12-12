"""Step 2: explain each result. Why did the projection miss or hit?

For every graded player row we split the error into
  volume part     = (actual opportunities - projected opportunities) x projected yards per opportunity
  efficiency part = actual opportunities x (actual - projected yards per opportunity)
and attach the game facts that usually drive each part:

  volume drivers:   game script (margin vs spread), team play volume, snap-share change,
                    teammate absent, QB change, early exit (snaps far below normal)
  efficiency drivers: defense collapse (opponent allowed far above its own norm),
                    one big play, drops, weather (wind/rain/cold), QB change

Tags are descriptive post-game facts (they use the game's own outcome and are
NEVER fed back directly as features for the same game). The learner turns the
history of these attributions into pre-game features (features.py).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import boxscore as B

VOL = {"rec_yds": "targets", "receptions": "targets", "rush_yds": "carries", "pass_yds": "pass_att",
       "combined_yds": None, "anytime_td": None}


def order(season, week):
    return season * 100 + week


def history_box() -> pd.DataFrame:
    """All player-games 2025-2026 with prior-game rolling context (shift(1): pre-game knowable)."""
    pg = pd.concat([B.player_games(s) for s in (2025, 2026)], ignore_index=True)
    pg = pg.drop_duplicates(["game_id", "player_id"])
    tg = pd.concat([B.team_games(s) for s in (2025, 2026)], ignore_index=True)
    tt = tg.groupby(["game_id", "team"]).agg(team_dropbacks=("dropbacks", "first"), team_rush=("rush_att", "first")).reset_index()
    tgt = pg.groupby(["game_id", "team"]).agg(team_targets=("targets", "sum"), team_carries=("carries", "sum")).reset_index()
    pg = pg.merge(tt, on=["game_id", "team"], how="left").merge(tgt, on=["game_id", "team"], how="left")
    pg["tgt_share"] = pg.targets / pg.team_targets.replace(0, np.nan)
    pg["car_share"] = pg.carries / pg.team_carries.replace(0, np.nan)
    pg["ord"] = order(pg.season, pg.week)
    pg = pg.sort_values(["player_id", "ord"])
    g = pg.groupby("player_id")
    for c in ("snap_pct", "tgt_share", "car_share", "targets", "carries", "rec_yds", "rush_yds", "receptions", "pass_yds"):
        pg[f"prior3_{c}"] = g[c].transform(lambda x: x.shift(1).rolling(3, min_periods=1).mean())
        pg[f"prior_season_{c}"] = pg.groupby(["player_id", "season"])[c].transform(lambda x: x.shift(1).expanding().mean())
    return pg


def team_context() -> pd.DataFrame:
    tg = pd.concat([B.team_games(s) for s in (2025, 2026)], ignore_index=True)
    tg["ord"] = order(tg.season, tg.week)
    tg = tg.sort_values(["team", "ord"])
    g = tg.groupby("team")
    tg["prev_qb"] = g.qb_id.shift(1)
    tg["qb_change"] = ((tg.qb_id != tg.prev_qb) & tg.prev_qb.notna()).astype(int)
    tg["prior_dropbacks"] = g.dropbacks.transform(lambda x: x.shift(1).rolling(4, min_periods=1).mean())
    tg["prior_plays"] = g.plays.transform(lambda x: x.shift(1).rolling(4, min_periods=1).mean())
    dg = pd.concat([B.defense_games(s) for s in (2025, 2026)], ignore_index=True)
    dg["ord"] = order(dg.season, dg.week)
    dg = dg.sort_values(["team", "ord"])
    h = dg.groupby("team")
    for c in ("pass_yds_allowed", "rush_yds_allowed", "pass_epa_allowed", "rush_epa_allowed"):
        dg[f"prior_{c}"] = h[c].transform(lambda x: x.shift(1).rolling(6, min_periods=2).mean())
        dg[f"prior_sd_{c}"] = h[c].transform(lambda x: x.shift(1).rolling(6, min_periods=3).std())
    d = dg[["game_id", "team", "pass_yds_allowed", "rush_yds_allowed", "prior_pass_yds_allowed", "prior_rush_yds_allowed",
            "prior_sd_pass_yds_allowed", "prior_sd_rush_yds_allowed"]].rename(columns={"team": "opp"})
    t = tg[["game_id", "team", "opp", "qb_id", "qb_change", "dropbacks", "plays", "prior_dropbacks", "prior_plays",
            "margin", "exp_margin", "script_resid", "pass_oe", "turnovers", "wind", "temp", "precip", "roof", "total_line", "points",
            "lead9_share", "trail9_share", "garbage_share", "halftime_margin", "qb_in_game_change", "provisional"]]
    return t.merge(d, on=["game_id", "opp"], how="left")


def absent_teammates(hb: pd.DataFrame) -> pd.DataFrame:
    """Share of recent targets/carries that belonged to teammates who did not play this game."""
    hb = hb.copy()
    out = []
    played = hb.groupby(["game_id", "team"]).player_id.apply(set).to_dict()
    tg = hb.sort_values("ord")
    team_games = tg.groupby("team").apply(lambda x: x[["game_id", "ord"]].drop_duplicates().sort_values("ord").game_id.tolist(), include_groups=False).to_dict()
    idx = tg.set_index(["game_id", "team"])
    for team, gl in team_games.items():
        for i, gid in enumerate(gl):
            prev = gl[max(0, i - 3):i]
            if not prev:
                out.append((gid, team, 0.0, 0.0)); continue
            pp = tg[tg.game_id.isin(prev) & (tg.team == team)]
            sh = pp.groupby("player_id").agg(t=("tgt_share", "mean"), c=("car_share", "mean"))
            now = played.get((gid, team), set())
            # only regulars who played the team's most recent game (not long-gone or traded players)
            recent = played.get((prev[-1], team), set())
            miss = sh[~sh.index.isin(now) & sh.index.isin(recent)]
            miss = miss.assign(t=miss.t.where(miss.t >= .10, 0), c=miss.c.where(miss.c >= .20, 0))
            out.append((gid, team, float(miss.t.fillna(0).sum()), float(miss.c.fillna(0).sum())))
    return pd.DataFrame(out, columns=["game_id", "team", "absent_tgt_share", "absent_car_share"])


def attribute(G: pd.DataFrame) -> pd.DataFrame:
    hb = history_box()
    tc = team_context()
    ab = absent_teammates(hb)
    keep = ["game_id", "player_id", "targets", "receptions", "carries", "pass_att", "rec_long", "rush_long", "drops",
            "snap_pct", "prior3_snap_pct", "tgt_share", "prior3_tgt_share", "car_share", "prior3_car_share",
            "rz_targets", "rz_carries", "team_targets", "team_carries", "prior_season_rec_yds", "prior_season_rush_yds",
            "prior_season_receptions", "prior_season_pass_yds", "prior3_rec_yds", "prior3_rush_yds",
            "garbage_opp_share", "trail9_opp_share", "lead9_opp_share"]
    A = G.merge(hb[keep], on=["game_id", "player_id"], how="left")
    A = A.merge(tc, on=["game_id", "team"], how="left", suffixes=("", "_tc"))
    A = A.merge(ab, on=["game_id", "team"], how="left")
    A["opp"] = A.opp.fillna(A.get("opp_tc"))

    # --- volume / efficiency split
    vol_col = A.market.map(VOL)
    A["vol_act"] = [r[c] if isinstance(c, str) and c in A.columns else np.nan for (_, r), c in zip(A.iterrows(), vol_col)]
    vp = A.vol_proj.astype(float)
    eff_p = A.proj_med / vp.where(vp > 0)
    eff_a = A.actual / A.vol_act.where(A.vol_act > 0)
    A["vol_effect"] = (A.vol_act - vp) * eff_p
    A["eff_effect"] = A.vol_act * (eff_a.fillna(0) - eff_p)

    # --- driver facts
    A["script_tag"] = np.select([A.script_resid >= 10, A.script_resid <= -10], ["led_more_than_expected", "trailed_more_than_expected"], "")
    A["team_volume_delta"] = A.dropbacks - A.prior_dropbacks
    A["snap_delta"] = A.snap_pct - A.prior3_snap_pct
    A["share_delta"] = np.where(A.market.isin(["rec_yds", "receptions"]), A.tgt_share - A.prior3_tgt_share,
                                np.where(A.market == "rush_yds", A.car_share - A.prior3_car_share, np.nan))
    pz = (A.pass_yds_allowed - A.prior_pass_yds_allowed) / A.prior_sd_pass_yds_allowed.clip(lower=25)
    rz = (A.rush_yds_allowed - A.prior_rush_yds_allowed) / A.prior_sd_rush_yds_allowed.clip(lower=20)
    A["def_collapse_z"] = np.where(A.market.isin(["rush_yds"]), rz, pz)
    long_ = np.where(A.market == "rush_yds", A.rush_long, A.rec_long)
    A["big_play"] = ((pd.Series(long_, index=A.index) >= 30) & (pd.Series(long_, index=A.index) >= 0.45 * A.actual.clip(lower=1))).astype(int)
    A["weather_bad"] = ((A.wind.fillna(0) >= 15) | (A.precip.fillna(0) == 1) | (A.temp.fillna(60) <= 32)).astype(int)
    A["early_exit"] = ((A.snap_pct < 0.6 * A.prior3_snap_pct) & (A.prior3_snap_pct >= 0.4)).astype(int)
    A["reasons"] = [explain(r) for r in A.itertuples()]
    parts = A.reasons.str.split(";")
    A["component"] = parts.str[0]
    A["driver"] = [next((x for x in p if not x.startswith(("volume_", "efficiency_", "redzone_"))), "no_visible_reason") for p in parts]
    return A


def explain(r) -> str:
    """Ordered reason codes for one result. First = biggest."""
    if r.market in ("spread", "total"):
        out = []
        if r.turnovers == r.turnovers and r.turnovers >= 3: out.append("turnovers")
        if r.qb_change == 1: out.append("qb_change")
        if r.qb_in_game_change == 1: out.append("qb_left_game")
        if r.weather_bad == 1: out.append("weather")
        return ";".join(out) or "no_visible_reason"
    if not r.played or (r.snap_pct != r.snap_pct and r.vol_act != r.vol_act):
        return "did_not_play"
    out = []
    if r.early_exit == 1:
        out.append("early_exit_injury_or_benching")
    ve, ee = r.vol_effect, r.eff_effect
    vol_first = (ve == ve) and (ee != ee or abs(ve) >= abs(ee))
    vol_reasons, eff_reasons = [], []
    sgn = np.sign(r.err) if r.err == r.err else 0
    if r.absent_tgt_share == r.absent_tgt_share and (r.absent_tgt_share >= .15 or r.absent_car_share >= .3) and sgn > 0:
        vol_reasons.append("teammate_absent_more_volume")
    if r.share_delta == r.share_delta and abs(r.share_delta) >= .08:
        vol_reasons.append("role_up" if r.share_delta > 0 else "role_down")
    if r.snap_delta == r.snap_delta and abs(r.snap_delta) >= .15:
        vol_reasons.append("snaps_up" if r.snap_delta > 0 else "snaps_down")
    if r.script_tag:
        vol_reasons.append(r.script_tag)
    # in-game state from the play-by-play (not just the final score): who was chasing, and was it garbage time
    if r.trail9_share == r.trail9_share and r.trail9_share >= .5:
        vol_reasons.append("trailed_by_9plus_most_of_game")
    elif r.lead9_share == r.lead9_share and r.lead9_share >= .5:
        vol_reasons.append("led_by_9plus_most_of_game")
    if r.garbage_opp_share == r.garbage_opp_share and r.garbage_opp_share >= .35 and sgn > 0:
        vol_reasons.append("garbage_time_volume")
    elif r.garbage_share == r.garbage_share and r.garbage_share >= .35 and sgn < 0:
        vol_reasons.append("blowout_rested_or_clock_killed")
    if r.qb_in_game_change == 1:
        vol_reasons.append("qb_left_game")
    if r.team_volume_delta == r.team_volume_delta and abs(r.team_volume_delta) >= 8:
        vol_reasons.append("team_pass_volume_up" if r.team_volume_delta > 0 else "team_pass_volume_down")
    if r.qb_change == 1:
        vol_reasons.append("qb_change")
    if r.def_collapse_z == r.def_collapse_z and abs(r.def_collapse_z) >= 1.0:
        eff_reasons.append("defense_collapsed" if r.def_collapse_z > 0 else "defense_dominated")
    if r.big_play == 1:
        eff_reasons.append("one_big_play")
    if r.drops == r.drops and r.drops >= 2:
        eff_reasons.append("drops")
    if r.weather_bad == 1:
        eff_reasons.append("weather")
    head = ["volume_" + ("over" if ve > 0 else "under")] if vol_first and ve == ve else (["efficiency_" + ("over" if ee > 0 else "under")] if ee == ee else [])
    out += head + (vol_reasons + eff_reasons if vol_first else eff_reasons + vol_reasons)
    if r.market == "anytime_td":
        rzo = (r.rz_targets if r.rz_targets == r.rz_targets else 0) + (r.rz_carries if r.rz_carries == r.rz_carries else 0)
        out = [f"redzone_opps_{int(rzo)}"] + out
    return ";".join(out) or "no_visible_reason"

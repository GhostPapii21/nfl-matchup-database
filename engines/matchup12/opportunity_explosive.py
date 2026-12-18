"""Read-only Ghost6 opportunity/explosive research adapter.

Consumes the existing V volume forecast once; no simulation, yard multiplier,
or production learning write. Native uses charted target destinations, not routes.
Cached diagnostic is a separate proxy, never a substitute for native coverage.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

KEY = ["season", "week", "game_id", "team", "player_id"]
Z = [f"z{i}" for i in range(12)]
PROXY = ["ox_expected_20", "ox_pos_ypt", "ox_zone_overlap", "ox_qb_pressure",
         "ox_rush_ypc", "ox_rush_expected_yards"]
NATIVE = ["ox_expected_20", "ox_expected_30", "ox_pos_ypt", "ox_qb_target_rate",
          "ox_qb_sack_rate", "ox_qb_target_share", "ox_blitz_target_share",
          "ox_drive_plays", "ox_qb_explosive_interaction", "ox_rush_expected_yards", "ox_expected_rush_20"]
RESEARCH = {"research_only": True, "projection_ready": False, "production_weight": 0.0}


def unique(frame):
    if frame.duplicated(KEY).any():
        raise ValueError("duplicate forecast identity")
    return frame


def ratio(n, d):
    return float(n / d) if d > 0 else np.nan


def shrunk(n, d, prior, strength=25):
    return float((n + strength * prior) / (d + strength)) if d > 0 and np.isfinite(prior) else np.nan


def prior_rows(history, season, week):
    return history[(history.season == season) & (history.week < week)].copy()


def _target_profile(h, player, pos):
    a = h[h.player_id == player].sort_values("week").tail(7)
    b = h[h.pos == pos]
    n = a[Z].sum().to_numpy(float)
    pop = b[Z].sum().to_numpy(float)
    if n.sum() == 0 or pop.sum() == 0:
        return None
    return (n + 8 * pop / pop.sum()) / (n.sum() + 8)


def cached_features(frame, history):
    """Proxy with earlier player-game aggregates only. Cannot recover per-zone
    yardage/explosives, 30+, true blitz response or route alignment."""
    unique(frame)
    unique(history)
    results = []
    for (season, week), g in frame.groupby(["season", "week"], sort=False):
        h = prior_rows(history, season, week)
        for r in g.itertuples(index=False):
            league = h[h.pos == r.pos]
            opp = league[league.opp == r.opp]
            mine = league[league.player_id == r.player_id].sort_values("week").tail(7)
            lg20 = ratio(league.expl_game.sum(), league.targets_game.sum())
            de20 = shrunk(opp.expl_game.sum(), opp.targets_game.sum(), lg20)
            pl20 = shrunk(mine.expl_game.sum(), mine.targets_game.sum(), lg20, 12)
            p20 = np.clip(pl20 + de20 - lg20, 0, 1)
            ypt = shrunk(opp.rec_yds.sum(), opp.targets_game.sum(),
                         ratio(league.rec_yds.sum(), league.targets_game.sum()))
            ypc = shrunk(opp.rush_yds.sum(), opp.carries_game.sum(),
                         ratio(league.rush_yds.sum(), league.carries_game.sum()))
            prof = _target_profile(h, r.player_id, r.pos)
            a, b = opp[Z].sum().to_numpy(float), league[Z].sum().to_numpy(float)
            zone = np.nan
            if prof is not None and a.sum() and b.sum():
                p = b / b.sum()
                q = (a + 25 * p) / (a.sum() + 25)
                zone = float(np.sum(prof * np.divide(q, p, out=np.zeros_like(q), where=p > 0)))
            pressure = r.qb_epa_rel * r.opp_blitz_rate  # QB quality x opposing blitz propensity, not measured response
            results.append(dict(zip(KEY, (season, week, r.game_id, r.team, r.player_id))) | {
                "ox_expected_20": r.exp_targets * p20, "ox_pos_ypt": ypt, "ox_zone_overlap": zone,
                "ox_qb_pressure": pressure, "ox_rush_ypc": ypc,
                "ox_rush_expected_yards": r.exp_carries * ypc, "ox_p20_per_target_proxy": p20,
                "ox_expected_30": np.nan, "ox_source": "cached_prior_game_proxy",
                "ox_target_sample": int(mine.targets_game.sum()), "ox_def_target_sample": int(opp.targets_game.sum()),
            })
    return frame.merge(pd.DataFrame(results), on=KEY, validate="one_to_one")


def _hist(t, week):
    return t[t.week < week]


def _blend(n, d, lg, k=25):
    """Per-cell shrink with league support. No source -> missing, no invented rate."""
    return (n + k * lg) / (d + k) if np.isfinite(lg) else np.nan


def _rate(x, col):
    return ratio(float(x[col].sum()), len(x)) if len(x) else np.nan


def native_features(frame, targets, dropbacks, drives, rushes):
    """Use exact prior play data. Expected QB identity comes from the input card.
    Historical cards containing actual-game starter/eligibility remain retrospective.
    Targets: grid.targets plus point-in-time roster position (pos).
    Dropbacks: context.dropbacks with observed n_blitzers only; unknown is not zero.
    Drives: context.drives. Rushes: designed carries with actual rushing yards.
    All five inputs single-season; no same-week target, drive or outcome accesses.
    """
    unique(frame)
    if frame.season.nunique() != 1:
        raise ValueError("use one season per native input")
    results = []
    for week, g in frame.groupby("week", sort=False):
        t, db, dr, ru = (_hist(x, week) for x in (targets, dropbacks, drives, rushes))
        t = t[t.zone.between(0, 11) & t.yds.notna()].copy()
        t["expl20"] = ((t.complete_pass == 1) & (t.yds >= 20)).astype(int)
        t["expl30"] = ((t.complete_pass == 1) & (t.yds >= 30)).astype(int)
        chart = db[db.n_blitzers.notna()].copy()
        chart["blitz"] = chart.n_blitzers > 0
        chart["targetable"] = ((chart.pass_attempt == 1) & (chart.sack == 0) &
                               chart.receiver_player_id.notna()).astype(int)
        for r in g.itertuples(index=False):
            pos = t[t.pos == r.pos]
            d = pos[pos.defteam == r.opp]
            offense = t[t.posteam == r.team]
            own = offense[offense.passer_player_id == r.qb_id]
            own = own[own.week.isin(sorted(own.week.unique())[-7:])]
            pl = offense[offense.receiver_player_id == r.player_id]
            pl = pl[pl.week.isin(sorted(pl.week.unique())[-7:])]
            pair = own[own.receiver_player_id == r.player_id]
            profile = pair if len(pair) >= 10 else pl
            # QB and player profiles reflect targets, not alignment or route participation.
            count = profile.groupby("zone").size().reindex(range(12), fill_value=0).to_numpy(float)
            qcount = own.groupby("zone").size().reindex(range(12), fill_value=0).to_numpy(float)
            lg = pos.groupby("zone").size().reindex(range(12), fill_value=0).to_numpy(float)
            weights = None
            if count.sum() and qcount.sum() >= 30 and lg.sum() and len(d):
                lshare = lg / lg.sum()
                pshare = (count + 8 * lshare) / (count.sum() + 8)
                # The QB/player pairing already contains both signals; do not multiply QB spray twice.
                if len(pair) >= 10:
                    weights = pshare
                else:
                    qshare = (qcount + 40 * lshare) / (qcount.sum() + 40)
                    # fallback uses QB distribution relative to league position-neutral target profile
                    all_lg = t.groupby("zone").size().reindex(range(12), fill_value=0).to_numpy(float)
                    all_lg = all_lg / all_lg.sum()
                    w = pshare * np.divide(qshare, all_lg, out=np.zeros_like(qshare), where=all_lg > 0)
                    if w.sum():
                        weights = w / w.sum()
            rate = {}
            for col in ("expl20", "expl30", "yds"):
                vals = []
                for z in range(12):
                    pz, dz, lz = (x[x.zone == z] for x in (pl, d, pos))
                    lrate = _rate(lz, col)
                    a = _blend(pz[col].sum(), len(pz), lrate, 12)
                    b = _blend(dz[col].sum(), len(dz), lrate, 25)
                    x = a + b - lrate  # one joint adjustment, not stacked yard factors
                    vals.append(np.clip(x, 0, 1) if col != "yds" else x)
                rate[col] = float(np.dot(weights, np.nan_to_num(vals))) if weights is not None and all(
                    np.isfinite(v) or weights[i] == 0 for i, v in enumerate(vals)) else np.nan
            # Enforce nested event probabilities, no independent target multiplication.
            p20 = rate["expl20"]
            p30 = min(rate["expl30"], p20) if np.isfinite(p20) and np.isfinite(rate["expl30"]) else np.nan
            cd = chart[chart.defteam == r.opp]
            cq = chart[(chart.passer_player_id == r.qb_id) & (chart.posteam == r.team)]
            cq = cq[cq.week.isin(sorted(cq.week.unique())[-7:])]
            blitz_rate = float(cd.blitz.mean()) if len(cd) >= 30 else np.nan
            mixed = {}
            for col in ("targetable", "sack"):
                a, b = cq[cq.blitz], cq[~cq.blitz]
                mixed[col] = (blitz_rate * a[col].mean() + (1 - blitz_rate) * b[col].mean()
                              if len(a) >= 10 and len(b) >= 30 else np.nan)
            bq = cq[cq.blitz & (cq.targetable == 1)]
            bs = ratio((bq.receiver_player_id == r.player_id).sum(), len(bq)) if len(bq) >= 10 else np.nan
            drive = dr[dr.posteam == r.team]
            drive = drive[drive.week.isin(sorted(drive.week.unique())[-7:])]
            # RB ground opportunity separate from receiving; no proxy receiving 20+ rate for carries.
            pru = ru[ru.pos == r.pos] if "pos" in ru.columns else ru
            rp = pru[pru.rusher_player_id == r.player_id]
            rp = rp[rp.week.isin(sorted(rp.week.unique())[-7:])]
            rd = pru[pru.defteam == r.opp]
            lg_r = _rate(pru, "rushing_yards")
            ry = shrunk(rd.rushing_yards.sum(), len(rd), lg_r)
            p_run = np.nan
            if len(rp) and len(rd) and len(pru):
                base = float((pru.rushing_yards >= 20).mean())
                p_run = np.clip(shrunk((rp.rushing_yards >= 20).sum(), len(rp), base, 12) +
                                shrunk((rd.rushing_yards >= 20).sum(), len(rd), base) - base, 0, 1)
            results.append(dict(zip(KEY, (r.season, week, r.game_id, r.team, r.player_id))) | {
                "ox_expected_20": r.exp_targets * p20, "ox_expected_30": r.exp_targets * p30,
                "ox_p20_per_target": p20, "ox_p30_per_target": p30,
                "ox_pos_ypt": ratio(d.yds.sum(), len(d)), "ox_zone_ypt": rate["yds"],
                "ox_qb_target_rate": mixed["targetable"], "ox_qb_sack_rate": mixed["sack"],
                "ox_qb_explosive_interaction": r.exp_targets * p20 * mixed["targetable"],
                "ox_qb_target_share": ratio(len(pair), len(own)), "ox_blitz_target_share": bs,
                "ox_drive_plays": float(drive.plays.mean()) if len(drive) else np.nan,
                "ox_rush_expected_yards": 0.0 if r.exp_carries == 0 else r.exp_carries * ry,
                "ox_expected_rush_20": 0.0 if r.exp_carries == 0 else r.exp_carries * p_run,
                "ox_qb_charted": len(cq), "ox_qb_blitz_charted": int(cq.blitz.sum()),
                "ox_def_charted": len(cd), "ox_def_blitz_rate": blitz_rate,
                "ox_pair_targets": len(pair), "ox_def_target_sample": len(d), "ox_target_sample": len(pl),
                "ox_source": "native_prior_target_events", "ox_profile_source": "qb_player_pair" if len(pair) >= 10 else "player_plus_qb",
                "ox_route_alignment": None,
            })
    return frame.merge(pd.DataFrame(results), on=KEY, validate="one_to_one")


def from_repo(frame, season):
    """Reuse the existing data / grid / context loaders; never fetch or write learning memory."""
    from . import context, data, grid
    # Cut each evaluation week inside native_features. Position comes from the
    # earlier published weekly roster; never use a future roster to label an old target.
    t = grid.targets(season)
    roster = data.roster(season)
    roster = roster[["week", "gsis_id", "position"]].drop_duplicates()
    ambiguity = roster.groupby(["week", "gsis_id"]).position.transform("nunique") > 1
    roster = roster[~ambiguity].drop_duplicates(["week", "gsis_id"])
    t = t.merge(roster.rename(columns={"gsis_id": "receiver_player_id", "position": "pos"}),
                on=["week", "receiver_player_id"], how="left", validate="many_to_one")
    p = data.pbp(season)
    rush = p[(p.rush_attempt == 1) & (p.qb_scramble == 0) & (p.qb_kneel == 0) &
             (p.two_point_attempt == 0) & p.rusher_player_id.notna() & p.rushing_yards.notna()]
    rush = rush.merge(roster.rename(columns={"gsis_id": "rusher_player_id", "position": "pos"}),
                      on=["week", "rusher_player_id"], how="left", validate="many_to_one")
    return native_features(frame, t, context.dropbacks(season), context.drives(season), rush)


def export_native(frame, season, path, *, budget_manifests=None):
    """Opt-in report integration. Only new research artifact; never overwrite a lock."""
    x = from_repo(frame, season)
    if budget_manifests is not None:
        from .shared_target_budget import add_budget_features
        x = add_budget_features(x, budget_manifests)
    x["research_only"], x["projection_ready"], x["production_weight"] = True, False, 0.0
    cols = KEY + ["name", "pos", "exp_targets", "exp_carries"] + [c for c in x if c.startswith("ox_")] + list(RESEARCH)
    with open(path, "x", encoding="utf-8") as f:
        x[cols].to_csv(f, index=False)
    return x[cols]

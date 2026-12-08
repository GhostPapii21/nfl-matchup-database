"""Game "edges" report on top of the spatial method (sp): turns the simulation draws and the as-of play data into
the answers a bettor asks for, one table per question.

  1. receptions_given_targets   P(receptions = k | targets = t) per player, straight from the joint draws
                                (catch probability is the fitted zone x QB x defense completion model, Eq D)
  2. team_volume                team targets distribution + season / last-5 / last-3 form and the
                                regressed-to-market expectation (persist fractions from research/mnf_audit_2026-11-30)
  3. ceiling_leans              players whose median looks "moderate" but whose P(rec yds >= 90) is high.
                                Rule backtested on 765 walk-forward player-games (see CEILING_RULE)
  4. held_in_check              conditional draws: when the lead target is held under his P20 in targets, who gains
                                (sim), plus the same question asked of the team's real games (history)
  5. qb_zones                   where the QB throws (last 5 / last 10 / season vs league), what the opponent allows by
                                zone, and who gets the targets in each zone
  6. blitz                      QB vs blitz (FTN charting) and who gets the ball when blitzed; opponent blitz rate
  7. census                     every rostered skill player with a reason code (catches players the base model missed)

    python -m engines.spatial.edges --game 2026_12_CAR_TB --frozen runs/mnf_car_tb_2026-11-30/sim_v7 \
        --cutoff 2026-11-30 --n 100000 --out runs/mnf_car_tb_2026-11-30/edges

Research only (projection_ready=false). Coverage assignment, true pressure (hurries) and OL win/loss data are not in
any free source, so nothing here claims individual coverage matchups or where a rusher beat a blocker.
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
import pandas as pd

from . import data as D
from .build import Context, VARIANTS, team_spec
from .census import census
from .fit import POS_GROUP
from .sim import simulate_game
from .zones import ZONES

# Backtest (engines/spatial walk-forward V3 rows, 2025 wk10-18 + 2026 wk4-12, players with median 35-70 rec yds):
#   P(>=90) > 0.18  -> 270 player-games, predicted 24.6%, observed 28.9% hit 90+ (42.6% hit 70+)
#   P(>=90) <= 0.18 -> 495 player-games, observed 3.4%-10.8% hit 90+
# see research/mnf_audit_2026-11-30/ceiling_backtest.json
CEILING_RULE = {"median_max": 70.0, "p90plus_min": 0.18}
# share of a deviation from league average that carries into the next game after the market (LOSO, 2,558 team-games)
PERSIST = {"std": 0.50, "l5": 0.43, "l3": 0.37}
ZONE_LABEL = {"L0": "left behind LOS", "M0": "middle behind LOS", "R0": "right behind LOS",
              "L1": "left 0-9", "M1": "middle 0-9", "R1": "right 0-9", "L2": "left 10-19", "M2": "middle 10-19",
              "R2": "right 10-19", "L3": "left 20+", "M3": "middle 20+", "R3": "right 20+", "UNK": "unknown"}


def _specs(gid, path, cutoff, ctx):
    fz = json.load(open(path))
    g = fz["meta"]["game"]
    home, away = g["home"], g["away"]
    exclude = set(g.get("exclude", []))
    implied = g.get("implied", {})
    mu = float(implied.get(home, 0) - implied.get(away, 0)) if implied else 1.5
    pos = D.positions()
    week = int(gid.split("_")[1])
    specs, cen, qbs = {}, {}, {}
    for tm, op in ((home, away), (away, home)):
        plist = fz["meta"]["players"][tm]
        base = {p["gsis"] for p in plist if p.get("role") == "SKILL"}
        qb = next((p["gsis"] for p in plist if p.get("role") == "QB"), None)
        c = census(tm, 2026, week, cutoff, base, exclude)
        cen[tm] = c
        rec = sorted(set(c.loc[c.reason.str.startswith("PROJECTED"), "player_id"]) | (base - exclude))
        rush = sorted({p for p in rec if POS_GROUP.get(pos.get(p, "WR")) == "RB"} | ({qb} if qb else set()))
        qbs[tm] = qb
        specs[tm] = team_spec(ctx, tm, op, qb, rec, rush, VARIANTS["V3_plus_def_completion"])
    return home, away, mu, specs, cen, qbs, exclude, implied


def receptions_given_targets(o, players, names, tmin=3, tmax=11):
    out = []
    T, R = o["targets"], o["rec"]
    for i, pid in enumerate(players[:-1]):
        rows = {}
        for t in range(tmin, tmax + 1):
            m = T[:, i] == t
            if m.mean() < 0.01:
                continue
            r = R[m, i]
            rows[t] = {"p_targets": round(float(m.mean()), 3), "mean_rec": round(float(r.mean()), 2),
                       "p_rec": {int(k): round(float((r == k).mean()), 3) for k in range(0, t + 1) if (r == k).mean() >= .005},
                       "p_rec_ge_half_plus": round(float((r >= np.ceil(t * 0.6)).mean()), 3)}
        if rows:
            out.append({"player": names.get(pid, pid), "player_id": pid, "by_targets": rows,
                        "catch_rate_model": round(float(R[:, i].sum() / max(T[:, i].sum(), 1)), 3)})
    return out


def team_volume(ctx, team, opp, o, implied):
    T = ctx.T
    season = T[(T.season == T.season.max())]
    tg = season.groupby(["game_id", "game_date", "posteam"]).size().rename("targets").reset_index()
    lg = float(tg.targets.mean())
    off = tg[tg.posteam == team].sort_values("game_date").targets
    dg = season.groupby(["game_id", "game_date", "defteam"]).size().rename("targets").reset_index()
    de = dg[dg.defteam == opp].sort_values("game_date").targets
    form = {"season": float(off.mean()), "last5": float(off.tail(5).mean()), "last3": float(off.tail(3).mean()),
            "league": lg, "opp_def_allowed_season": float(de.mean()), "opp_def_allowed_last5": float(de.tail(5).mean())}
    reg = {k: lg + PERSIST[w] * (form[k] - lg) for k, w in (("season", "std"), ("last5", "l5"), ("last3", "l3"))}
    x = o["N_pass"]
    return {"team": team, "implied_points": implied.get(team), "form_targets_per_game": {k: round(v, 1) for k, v in form.items()},
            "regressed_expectation": {k: round(v, 1) for k, v in reg.items()},
            "games_this_season": int(len(off)),
            "sim_team_targets": {"mean": round(float(x.mean()), 1), "p10": float(np.quantile(x, .1)),
                                 "p50": float(np.median(x)), "p90": float(np.quantile(x, .9))},
            "note": "Regressed = league + persist x (form - league); persist fractions from a leave-one-season-out fit "
                    "after the market (season 0.50, last-5 0.43, last-3 0.37)."}


def ceiling_leans(o, players, pos, names, team):
    rows = []
    for i, pid in enumerate(players[:-1]):
        y = o["rec_yds"][:, i]
        med = float(np.median(y))
        p = {th: float((y >= th).mean()) for th in (50, 70, 90, 100)}
        flag = med <= CEILING_RULE["median_max"] and p[90] > CEILING_RULE["p90plus_min"]
        rows.append({"team": team, "player": names.get(pid, pid), "player_id": pid, "pos": pos[i],
                     "median": round(med, 1), "mean": round(float(y.mean()), 1), "p75": round(float(np.quantile(y, .75)), 1),
                     "p90": round(float(np.quantile(y, .9)), 1), **{f"p_ge_{k}": round(v, 3) for k, v in p.items()},
                     "targets_mean": round(float(o["targets"][:, i].mean()), 2),
                     "ceiling_lean": bool(flag)})
    return sorted(rows, key=lambda r: -r["p_ge_90"])


def held_in_check_sim(o, players, names):
    """Conditional draws. 'Held' = the lead target's SHARE of team targets is in his bottom 20% (bracketed / schemed
    away), so the question is who absorbs share at the same team volume. Conditioning on raw targets instead would
    mostly pick low-volume games, where every teammate also loses targets."""
    T, Y, N = o["targets"], o["rec_yds"], o["N_pass"]
    means = T[:, :-1].mean(0)
    lead = int(np.argmax(means))
    ok = N > 0
    sh = np.where(ok, T[:, lead] / np.maximum(N, 1), np.nan)
    q20 = np.nanquantile(sh, .2)
    m = ok & (sh <= q20)
    rows = []
    for i, pid in enumerate(players):
        if i == lead:
            continue
        s_all = float((T[ok, i] / N[ok]).mean())
        s_held = float((T[m, i] / N[m]).mean())
        rows.append({"player": names.get(pid, pid) if pid != "OTHER" else "OTHER (unmodeled)",
                     "share_all": round(s_all, 3), "share_when_lead_held": round(s_held, 3), "d_share": round(s_held - s_all, 3),
                     "targets_all": round(float(T[:, i].mean()), 2), "targets_when_lead_held": round(float(T[m, i].mean()), 2),
                     "p70_all": round(float((Y[:, i] >= 70).mean()), 3), "p70_when_lead_held": round(float((Y[m, i] >= 70).mean()), 3)})
    return {"lead": names.get(players[lead], players[lead]), "lead_share_p20": round(float(q20), 3),
            "lead_share_mean": round(float(np.nanmean(sh)), 3), "share_of_sims": round(float(m.mean()), 3),
            "team_targets_all": round(float(N.mean()), 1), "team_targets_when_lead_held": round(float(N[m].mean()), 1),
            "teammates": sorted(rows, key=lambda r: -r["d_share"])}


def held_in_check_history(ctx, team, names, n_games=17):
    """Real games: lead receiver = highest season-to-date target share entering the game (min 3 games). 'Held' = his
    share that game < 60% of his entering share. Who absorbed the share (vs their own entering share)?"""
    T = ctx.T[(ctx.T.posteam == team)].sort_values("game_date")
    gids = list(dict.fromkeys(T.game_id))[-n_games:]
    out, absorb = [], {}
    for k, g in enumerate(gids):
        prior = T[T.game_id.isin(gids[:k])]
        if prior.game_id.nunique() < 3:
            continue
        ps = prior.receiver_player_id.value_counts(normalize=True)
        lead = ps.index[0]
        cur = T[T.game_id == g].receiver_player_id.value_counts(normalize=True)
        held = cur.get(lead, 0.0) < 0.6 * ps[lead]
        row = {"game_id": g, "lead": names.get(lead, lead), "lead_share_in": round(float(ps[lead]), 3),
               "lead_share_game": round(float(cur.get(lead, 0.0)), 3), "held": bool(held)}
        if held:
            d = (cur.reindex(ps.index.union(cur.index)).fillna(0) - ps.reindex(ps.index.union(cur.index)).fillna(0)).drop(lead)
            top = d.sort_values(ascending=False).head(3)
            row["gainers"] = {names.get(p, p): round(float(v), 3) for p, v in top.items()}
            for p, v in d.items():
                absorb.setdefault(names.get(p, p), []).append(float(v))
        out.append(row)
    summ = sorted(({"player": p, "games": len(v), "mean_share_gain": round(float(np.mean(v)), 3)}
                   for p, v in absorb.items() if len(v) >= 2), key=lambda r: -r["mean_share_gain"])
    return {"games": out, "held_games": int(sum(r["held"] for r in out)), "absorption_summary": summ[:6],
            "note": "Descriptive only: few held games per team, so gains are not shrunk or significance-tested."}


def qb_zones(ctx, team, opp, qb, spec, names):
    T = ctx.T
    q = T[(T.passer_player_id == qb)].sort_values("game_date")
    gids = list(dict.fromkeys(q.game_id))
    lg = ctx.league
    rows = []
    season = int(T.season.max())
    dz = T[(T.defteam == opp) & (T.season == season)]
    lz = T[T.season == season]
    Xd = ctx.def_profiles().get(opp, np.zeros(len(ZONES)))
    ten = q[q.game_id.isin(gids[-10:])]
    for z, name in enumerate(ZONES):
        if name == "UNK":
            continue
        def share(df):
            return float((df.zone == z).mean()) if len(df) else np.nan
        dd, ll = dz[dz.zone == z], lz[lz.zone == z]
        recv = ten[ten.zone == z].receiver_player_id.value_counts()
        rows.append({"zone": name, "label": ZONE_LABEL[name],
                     "qb_share_last5": round(share(q[q.game_id.isin(gids[-5:])]), 3),
                     "qb_share_last10": round(share(ten), 3), "qb_share_season": round(share(q[q.season == season]), 3),
                     "league_share": round(float(lg[z]), 3), "model_share_neutral": round(float(spec.P["neutral"][z]), 3),
                     "model_share_vs_opp": round(float(spec.P["matchup"][z]), 3),
                     "opp_targets_faced": int(len(dd)), "opp_cmp_allowed": round(float(dd.cmp.mean()), 3) if len(dd) else None,
                     "league_cmp": round(float(ll.cmp.mean()), 3), "opp_ypt_allowed": round(float(dd.yds.mean()), 2) if len(dd) else None,
                     "league_ypt": round(float(ll.yds.mean()), 2), "opp_direction_log_ratio": round(float(Xd[z]), 3),
                     "targets_last10_by_player": {names.get(p, p): int(c) for p, c in recv.head(4).items()}})
    df = pd.DataFrame(rows)
    df["qb_lean"] = df.qb_share_last10 - df.league_share
    df["opp_weak_ypt"] = df.opp_ypt_allowed - df.league_ypt
    hot = df[(df.qb_lean > 0.01) & (df.opp_weak_ypt > 0.5) & (df.opp_targets_faced >= 15)]
    return {"qb": names.get(qb, qb), "games_last10": gids[-10:], "zones": rows,
            "overlap_qb_likes_and_opp_weak": hot.zone.tolist(),
            "note": "Shares are target locations (pass_location x air_yards), not routes. The fitted model shrinks QB "
                    "direction hard toward league (kappa=400) because raw last-N shares did not predict better out of "
                    "sample; the defensive direction tilt was not significant in the walk-forward."}


def blitz(team, opp, qb, names, cutoff):
    t = D.targets(cutoff=cutoff, with_ftn=True)
    db = D.dropbacks(cutoff).merge(D.ftn(), on=["game_id", "play_id"], how="left")
    season = int(t.season.max())
    def qsum(x):
        pa = x[(x.pass_attempt == 1) & (x.sack != 1)]
        return {"dropbacks": int(len(x)), "epa_per_db": round(float(x.epa.mean()), 3),
                "sack_rate": round(float((x.sack == 1).mean()), 3),
                "ypa": round(float(pa.receiving_yards.fillna(0).sum() / max(len(pa), 1)), 2),
                "cmp": round(float((pa.complete_pass == 1).mean()), 3) if len(pa) else None}
    q = db[(db.passer_player_id == qb) & (db.season == season) & db.n_blitzers.notna()]
    b = q.n_blitzers >= 1
    tt = t[(t.passer_player_id == qb) & (t.season == season) & t.n_blitzers.notna()]
    tb = tt.n_blitzers >= 1
    share_b = tt[tb].receiver_player_id.value_counts(normalize=True)
    share_n = tt[~tb].receiver_player_id.value_counts(normalize=True)
    idx = share_b.index.union(share_n.index)
    who = sorted(({"player": names.get(p, p), "share_vs_blitz": round(float(share_b.get(p, 0)), 3),
                   "share_no_blitz": round(float(share_n.get(p, 0)), 3), "targets_vs_blitz": int((tt[tb].receiver_player_id == p).sum())}
                  for p in idx), key=lambda r: -r["share_vs_blitz"])[:7]
    od = db[(db.defteam == opp) & (db.season == season) & db.n_blitzers.notna()]
    lgb = db[(db.season == season) & db.n_blitzers.notna()]
    return {"qb": names.get(qb, qb), "season": season, "vs_blitz": qsum(q[b]), "no_blitz": qsum(q[~b]),
            "qb_blitz_faced_rate": round(float(b.mean()), 3), "opp_blitz_rate": round(float((od.n_blitzers >= 1).mean()), 3),
            "league_blitz_rate": round(float((lgb.n_blitzers >= 1).mean()), 3), "who_gets_it_vs_blitz": who,
            "note": "FTN charting, blitz = 1+ blitzers. True pressure/hurries are not charted publicly; sack and hit only. "
                    "The QB-vs-blitz term was tested for the Opportunity board and rejected (all |z| < 1.2), so it is "
                    "reported, not applied."}


def run(gid, frozen, cutoff, n, seed, out_dir):
    ctx = Context(cutoff)
    path = os.path.join(frozen, f"{gid}.sim_v7.json")
    home, away, mu, specs, cen, qbs, exclude, implied = _specs(gid, path, cutoff, ctx)
    res = simulate_game(specs[home], specs[away], mu, ctx.vol.margin_sd, n, seed, mode="matchup")
    names = D.player_names()
    doc = {"game_id": gid, "cutoff": cutoff, "trials": n, "seed": seed, "projection_ready": False,
           "margin_mu_home": mu, "ceiling_rule": CEILING_RULE, "teams": {}}
    for tm, op in ((home, away), (away, home)):
        sp, o = specs[tm], res[tm]
        c = cen[tm]
        doc["teams"][tm] = {
            "team_volume": team_volume(ctx, tm, op, o, implied),
            "ceiling_leans": ceiling_leans(o, sp.players, sp.pos, names, tm),
            "receptions_given_targets": receptions_given_targets(o, sp.players, names),
            "held_in_check_sim": held_in_check_sim(o, sp.players, names),
            "held_in_check_history": held_in_check_history(ctx, tm, names),
            "qb_zones": qb_zones(ctx, tm, op, qbs[tm], sp, names),
            "blitz": blitz(tm, op, qbs[tm], names, cutoff),
            "census_added_to_model": c.loc[c.reason == "PROJECTED_CENSUS_ADDED", "name"].tolist(),
            "census_flagged": c.loc[c.reason.str.startswith("PROJECTED") & c.role_flags.map(len).gt(0),
                                    ["name", "position", "role_flags", "season_target_share", "last_snap_pct"]]
                               .assign(role_flags=lambda d: d.role_flags.map(",".join)).to_dict("records"),
            "census": c.assign(role_flags=c["role_flags"].map(",".join)).to_dict("records"),
            "modeled_players": [names.get(p, p) for p in sp.players[:-1]],
        }
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"{gid}.edges.json")
    json.dump(doc, open(out, "w"), indent=1, default=str)
    return doc


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", required=True)
    ap.add_argument("--frozen", required=True)
    ap.add_argument("--cutoff", required=True)
    ap.add_argument("--n", type=int, default=100_000)
    ap.add_argument("--seed", type=int, default=20261130)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    run(a.game, a.frozen, a.cutoff, a.n, a.seed, a.out)
    print("wrote", os.path.join(a.out, f"{a.game}.edges.json"))


if __name__ == "__main__":
    main()

"""Football tables built from finished games: what each defense allows by position, how offenses sustain drives, how
coaches have called games, what weather has done, and comparable player games. Descriptive only; nothing is a forecast.

Rank 1 is always the strongest side for that metric: the defense that allows least (or takes most sacks and
interceptions), or the offense that produces most.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from engines.intelligence import history as H

WINDOWS = ("season", "last5", "last7", "last10", "home", "away")
# metric: (numerator, denominator or "g" for per game, higher is a stronger defense)
RECV = lambda p: {"targets_pg": (f"{p}_tgt", "g", 0), "receptions_pg": (f"{p}_rec", "g", 0), "rec_yards_pg": (f"{p}_ryd", "g", 0), "rec_tds_pg": (f"{p}_rtd", "g", 0),
                  "catch_rate": (f"{p}_rec", f"{p}_tgt", 0), "yards_per_target": (f"{p}_ryd", f"{p}_tgt", 0)}
DEFENSE = {
    "QB": {"pass_attempts_pg": ("q_att", "g", 0), "completions_pg": ("q_cmp", "g", 0), "pass_yards_pg": ("q_yds", "g", 0), "pass_tds_pg": ("q_td", "g", 0), "interceptions_pg": ("q_int", "g", 1),
           "sacks_pg": ("q_sack", "g", 1), "designed_rush_yards_pg": ("q_des", "g", 0), "scramble_yards_pg": ("q_scr", "g", 0), "yards_per_attempt": ("q_yds", "q_att", 0), "completion_rate": ("q_cmp", "q_att", 0)},
    "RB": {"carries_pg": ("RB_car", "g", 0), "rush_yards_pg": ("RB_ru", "g", 0), "rush_tds_pg": ("RB_rutd", "g", 0), "explosive_runs_pg": ("RB_ex", "g", 0), "combined_yards_pg": ("RB_comb", "g", 0),
           "yards_per_carry": ("RB_ru", "RB_car", 0), **RECV("RB")},
    "WR": {**RECV("WR"), "explosive_receptions_pg": ("WR_exr", "g", 0), "short_yards_pg": ("WR_short", "g", 0), "intermediate_yards_pg": ("WR_mid", "g", 0), "deep_yards_pg": ("WR_deep", "g", 0)},
    "TE": {**RECV("TE"), "middle_yards_pg": ("TE_midf", "g", 0), "middle_10_plus_air_yards_pg": ("TE_seam", "g", 0), "red_zone_targets_pg": ("TE_rz", "g", 0)},
}
SITUATION = {"possessions_pg": ("drv", "g"), "plays_per_drive": ("n", "drv"), "yards_per_drive": ("yds", "drv"), "points_per_drive": ("pts", "drv"), "three_and_out_rate": ("tno", "drv"),
             "first_down_conversion": ("c1", "n1"), "second_down_conversion": ("c2", "n2"), "third_down_conversion": ("c3", "n3"), "fourth_down_conversion": ("c4", "n4"),
             "third_and_short": ("c3s", "n3s"), "third_and_medium": ("c3m", "n3m"), "third_and_long": ("c3l", "n3l"), "early_down_success": ("se", "ne"), "epa_per_play": ("epa", "n"),
             "hit_or_sack_rate": ("prs", "drop"), "sack_rate": ("sk", "drop"), "turnover_rate_per_drive": ("to", "drv"), "explosive_play_rate": ("ex", "n"), "plays_pg": ("n", "g"),
             "minutes_of_possession_pg": ("top", "g"), "red_zone_trips_pg": ("rzt", "g"), "red_zone_plays_pg": ("rzn", "g"), "red_zone_td_rate": ("rztd", "rzt"), "tds_outside_red_zone_pg": ("otd", "g"),
             "epa_when_hit_or_sacked": ("prs_epa", "prs")}
OFF_LOW_GOOD = {"three_and_out_rate", "hit_or_sack_rate", "sack_rate", "turnover_rate_per_drive"}


def boot(a, b, n=1500, seed=11):
    """Difference in means (a minus b) with a 95% interval."""
    a, b, r = np.asarray(a, float), np.asarray(b, float), np.random.default_rng(seed)
    if len(a) < 8 or len(b) < 8:
        return None
    d = a[r.integers(0, len(a), (n, len(a)))].mean(1) - b[r.integers(0, len(b), (n, len(b)))].mean(1)
    return [round(float(x), 3) for x in (a.mean() - b.mean(), *np.quantile(d, [.025, .975]))]


def _rank(v):
    """None when a team had no such play in the window: no attempts is not a rank."""
    return int(v) if np.isfinite(v) else None


def _r(x, k=3):
    return None if x is None or not np.isfinite(x) else round(float(x), k)


class Facts:
    def __init__(self, hist, season, week):
        self.h, self.season, self.week = hist, season, week
        self.teams, self.players = hist.before(season, week)
        d = hist.plays_before(season, week)
        d = d[d.season >= season - 1]
        pos = lambda c: d[c].map(hist.pos)
        d = d.assign(rp=pos("receiver_player_id"), cp=pos("rusher_player_id"), att=(d.pass_attempt == 1) & (d.sack != 1), ptd=d.pass_touchdown.fillna(0), rtd=d.rush_touchdown.fillna(0))
        self.d = d
        self.now = d[d.season == season]

    # -- positional defense -------------------------------------------------------------------------------------------

    @lru_cache(None)
    def allowance_games(self):
        d = self.now
        tgt = d.att & d.receiver_player_id.notna()
        c, ry, ru = {}, d.receiving_yards.fillna(0), d.rushing_yards.fillna(0)
        run = d.rush_attempt == 1
        c |= dict(q_att=d.att, q_cmp=d.complete_pass.fillna(0), q_yds=d.passing_yards.fillna(0), q_td=d.ptd, q_int=d.interception.fillna(0), q_sack=d.sack.fillna(0),
                  q_scr=ru * (d.qb_scramble == 1), q_des=ru * ((d.cp == "QB") & (d.qb_scramble != 1) & (d.qb_kneel != 1)))
        for p in ("RB", "WR", "TE"):
            k = tgt & (d.rp == p)
            c |= {f"{p}_tgt": k, f"{p}_rec": k * d.complete_pass.fillna(0), f"{p}_ryd": k * ry, f"{p}_rtd": k * d.ptd}
        w, t, b = tgt & (d.rp == "WR"), tgt & (d.rp == "TE"), run & (d.cp == "RB")
        c |= dict(WR_exr=w & (ry >= 20), WR_short=ry * (w & (d.air_yards < 10)), WR_mid=ry * (w & d.air_yards.between(10, 19)), WR_deep=ry * (w & (d.air_yards >= 20)),
                  TE_midf=ry * (t & (d.pass_location == "middle")), TE_seam=ry * (t & (d.pass_location == "middle") & (d.air_yards >= 10)), TE_rz=t & (d.yardline_100 <= 20),
                  RB_car=b, RB_ru=ru * b, RB_rutd=d.rtd * b, RB_ex=b & (ru >= 10))
        f = pd.DataFrame({k: np.asarray(v, float) for k, v in c.items()}, index=d.index)
        f["RB_comb"] = f.RB_ru + f.RB_ryd
        f["g"] = 0.0
        g = f.groupby([d.defteam, d.week, d.game_id]).sum()
        g["g"] = 1.0
        g["home"] = [x[2].split("_")[3] == x[0] for x in g.index]
        return g

    @staticmethod
    def window(g, name):
        if name == "home" or name == "away":
            return g[g.home == (name == "home")]
        return g if name == "season" else g.groupby(level=0).tail(int(name[4:]))

    @lru_cache(None)
    def allowance(self):
        """{window: {position: (values, ranks)}} for all defenses."""
        g, out = self.allowance_games(), {}
        for w in WINDOWS:
            s = self.window(g, w).drop(columns="home").groupby(level=0).sum()
            for p, ms in DEFENSE.items():
                v = pd.DataFrame({m: s[a] / s[b].replace(0, np.nan) for m, (a, b, _) in ms.items()})
                r = pd.DataFrame({m: v[m].rank(ascending=not ms[m][2], method="min") for m in ms})
                out[w, p] = (v, r, s.g)
        return out

    def defense(self, team):
        a, out = self.allowance(), {}
        for p, ms in DEFENSE.items():
            rows = []
            for m, (_, den, _) in ms.items():
                row = {"metric": m, "kind": "volume" if den == "g" else "efficiency"}
                for w in WINDOWS:
                    v, _, _ = a[w, p]
                    row[w] = _r(v.at[team, m]) if team in v.index else None
                s, l5 = a["season", p][1], a["last5", p][1]
                row["league_rank"], row["recent_rank"] = _rank(s.at[team, m]), _rank(l5.at[team, m])
                row["rank_movement"] = None if None in (row["league_rank"], row["recent_rank"]) else row["league_rank"] - row["recent_rank"]
                rows.append(row)
            out[p] = {"rows": rows, "games": {w: int(a[w, p][2].get(team, 0)) for w in WINDOWS}}
        return out

    # -- situational --------------------------------------------------------------------------------------------------

    @lru_cache(None)
    def situation_games(self):
        d = self.now[self.now.qb_kneel != 1]
        y, fd, dn, tg = d.yards_gained.fillna(0), d.first_down.fillna(0), d.down, d.ydstogo
        drop, hit = d.qb_dropback == 1, (d.qb_hit == 1) | (d.sack == 1)
        c = dict(n=1.0, yds=y, epa=d.epa.fillna(0), drop=drop, sk=d.sack == 1, prs=drop & hit, prs_epa=d.epa.fillna(0) * (drop & hit), ne=dn <= 2, se=(dn <= 2) * d.success.fillna(0),
                 to=d.interception.fillna(0) + d.fumble_lost.fillna(0), ex=((d.att & (y >= 20)) | ((d.rush_attempt == 1) & (y >= 10))), rzn=d.yardline_100 <= 20,
                 otd=((d.ptd + d.rtd) > 0) & (d.yardline_100 > 20))
        for k in (1, 2, 3, 4):
            c |= {f"n{k}": dn == k, f"c{k}": (dn == k) * fd}
        for k, lo, hi in (("s", 1, 3), ("m", 4, 6), ("l", 7, 99)):
            z = (dn == 3) & tg.between(lo, hi)
            c |= {f"n3{k}": z, f"c3{k}": z * fd}
        f = pd.DataFrame({k: np.asarray(v, float) if not np.isscalar(v) else v for k, v in c.items()}, index=d.index)
        keys = [d.posteam, d.defteam, d.week, d.game_id]
        g = f.groupby(keys).sum()
        dr = d.groupby([*keys, d.drive]).agg(res=("fixed_drive_result", "first"), n=("epa", "size"), rz=("yardline_100", lambda s: (s <= 20).any()), top=("drive_time_of_possession", "first"))
        mins = dr.top.fillna("0:00").map(lambda s: int(s.split(":")[0]) + int(s.split(":")[1]) / 60)
        td = dr.res == "Touchdown"
        q = pd.DataFrame(dict(drv=1.0, pts=7.0 * td + 3.0 * (dr.res == "Field goal"), tno=1.0 * ((dr.n <= 3) & (dr.res == "Punt")), rzt=1.0 * dr.rz, rztd=1.0 * (dr.rz & td), top=mins), index=dr.index)
        g = g.join(q.groupby(level=[0, 1, 2, 3]).sum())
        g["g"] = 1.0
        return g

    @lru_cache(None)
    def situation(self):
        g, out = self.situation_games(), {}
        for side, lv in (("offense", 0), ("defense", 1)):
            x = g.sort_index(level=2)
            for w in ("season", "last5", "last10"):
                z = x if w == "season" else x.groupby(level=lv).tail(int(w[4:]))
                s = z.groupby(level=lv).sum()
                v = pd.DataFrame({m: s[a] / s[b].replace(0, np.nan) for m, (a, b) in SITUATION.items()})
                low_good = [m for m in v if (m in OFF_LOW_GOOD) == (side == "offense")]
                r = pd.DataFrame({m: v[m].rank(ascending=m in low_good, method="min") for m in v})
                out[side, w] = (v, r)
        return out

    def situational(self, team, side):
        t, out = self.situation(), []
        for m in SITUATION:
            v = {w: _r(t[side, w][0].at[team, m]) for w in ("season", "last5", "last10")}
            out.append({"metric": m, **v, "league_rank": _rank(t[side, "season"][1].at[team, m]), "recent_rank": _rank(t[side, "last5"][1].at[team, m])})
        return out

    @lru_cache(None)
    def pace(self):
        """Game-clock seconds between snaps in one drive, by score state (neutral = within 7, quarters 1 to 3)."""
        d = self.now[self.now.qb_kneel != 1].sort_values(["game_id", "game_seconds_remaining"], ascending=[True, False])
        gap = d.groupby(["game_id", "posteam", "drive"]).game_seconds_remaining.diff(-1)
        ok = gap.between(1, 60)
        m, q = d.score_differential, d.qtr
        lab = np.select([(m.abs() <= 7) & (q <= 3), m >= 8, m <= -8], ["neutral", "leading_8_plus", "trailing_8_plus"], "other")
        return gap[ok].groupby([d.posteam[ok], lab[ok]]).mean().unstack()

    def red_zone_usage(self, team):
        d = self.now[(self.now.posteam == team) & (self.now.qb_kneel != 1)]
        out = {}
        for lab, k in (("inside_20", d.yardline_100 <= 20), ("inside_10", d.yardline_100 <= 10), ("inside_5", d.yardline_100 <= 5)):
            for c, m in (("receiver_player_id", "targets"), ("rusher_player_id", "carries")):
                z = d[k & (d.att if m == "targets" else d.rush_attempt == 1)][c].dropna().value_counts()
                for i, n in z.items():
                    out.setdefault(i, {})[f"{lab}_{m}"] = int(n)
        e = d[d.att & (d.air_yards >= d.yardline_100)].receiver_player_id.dropna().value_counts()
        for i, n in e.items():
            out.setdefault(i, {})["end_zone_targets"] = int(n)
        g = d.game_id.nunique()
        names = self.players[self.players.team == team].drop_duplicates("player_id", keep="last").set_index("player_id").name
        return [{"player_id": i, "player": names.get(i), "team_games": g, **v} for i, v in sorted(out.items(), key=lambda kv: -sum(kv[1].values()))[:14]]

    # -- team ---------------------------------------------------------------------------------------------------------

    def team_form(self, team):
        t = self.teams[(self.teams.team == team) & (self.teams.season == self.season)]
        s = self.situation_games()
        strength = self.teams[self.teams.season == self.season].groupby("team").margin.mean()
        def block(x):
            if not len(x):
                return None
            e = s.reset_index()
            o, f = e[(e.posteam == team) & e.game_id.isin(x.game_id)], e[(e.defteam == team) & e.game_id.isin(x.game_id)]
            return {"games": len(x), "average_margin": _r(x.margin.mean(), 1), "pass_attempts": _r(x.att.mean(), 1), "carries": _r(x.car.mean(), 1), "pass_rate_over_expected": _r(x.proe.mean(), 1),
                    "offense_epa_per_play": _r(o.epa.sum() / o.n.sum()), "defense_epa_per_play_allowed": _r(f.epa.sum() / f.n.sum()), "opponents_average_margin": _r(strength.reindex(x.opp).mean(), 1)}
        return {"season": block(t), "last5": block(t.tail(5)), "last10": block(t.tail(10)), "home": block(t[t.home]), "away": block(t[~t.home])}

    def share_changes(self, team, floor=.05):
        p = self.players[(self.players.team == team) & (self.players.season == self.season)]
        wk = sorted(p.week.unique())
        out = []
        for c, lab in (("targets", "target_share"), ("carries", "carry_share")):
            tot = p.groupby("week")[c].sum()
            m = p.pivot_table(index="player_id", columns="week", values=c, aggfunc="sum", fill_value=0)
            r, b = m[wk[-3:]].sum(axis=1) / tot[wk[-3:]].sum(), m[wk[:-3]].sum(axis=1) / max(tot[wk[:-3]].sum(), 1)
            nm = p.drop_duplicates("player_id", keep="last").set_index("player_id").name
            for i in (r - b).abs().sort_values(ascending=False).index:
                if abs(r[i] - b[i]) >= floor:
                    out.append({"player_id": i, "player": nm[i], "measure": lab, "before": _r(b[i]), "last3": _r(r[i]), "change": _r(r[i] - b[i])})
        return out

    # -- coaches, scripts, weather, randomness ------------------------------------------------------------------------

    def coach(self, name, team):
        t = self.teams
        a = t[t.coach == name]
        d = self.d[self.d.posteam.eq(team) & (self.d.qb_kneel != 1)]
        d = d[np.where(d.home_team == team, d.home_coach, d.away_coach) == name]
        L = self.d[self.d.qb_kneel != 1]
        rate = lambda x: {"plays": len(x), "pass_rate": _r((x.qb_dropback == 1).mean())} if len(x) >= 15 else {"plays": len(x), "pass_rate": None}
        cut = lambda x: {"neutral_early_down": rate(x[(x.down <= 2) & x.score_differential.abs().le(7) & (x.qtr <= 3)]), "leading_8_plus": rate(x[x.score_differential >= 8]), "trailing_8_plus": rate(x[x.score_differential <= -8]),
                         "red_zone": rate(x[x.yardline_100 <= 20]), "fourth_and_2_or_less_go": {"plays": int(((x.down == 4) & (x.ydstogo <= 2)).sum())}}
        lead = self.players[(self.players.team == team) & (self.players.season == self.season) & (self.players.pos == "RB")]
        top = lead.groupby("week").carries.agg(lambda s: s.max() / max(s.sum(), 1))
        last = t[(t.team == team) & (t.season == self.season - 1)].coach
        return {"coach": name, "games_in_data": len(a), "first_season_here": bool(len(last) and last.iloc[-1] != name), "pass_rate_over_expected": _r(a.proe.mean(), 2), "with_this_team": cut(d), "league": cut(L),
                "lead_back_share_of_rb_carries": _r(top.mean()), "lead_back_share_sd": _r(top.std()), "no_huddle_rate": _r(d.no_huddle.mean()), "league_no_huddle_rate": _r(L.no_huddle.mean()),
                "shotgun_rate": _r(d.shotgun.mean()), "league_shotgun_rate": _r(L.shotgun.mean())}

    @lru_cache(None)
    def state_time(self):
        """Share of a team's snaps in each score state, by how much it was favored by."""
        d = self.d.dropna(subset=["score_differential", "spread_line"])
        fav = np.where(d.posteam == d.home_team, d.spread_line, -d.spread_line)
        b = pd.cut(fav, [-30, -6.5, -2.5, 2.4, 6.4, 30], labels=["dog_7_plus", "dog_3_to_6", "near_even", "favorite_3_to_6", "favorite_7_plus"])
        x = pd.crosstab(b, H.state(d.score_differential), normalize="index")
        return x, b.value_counts()

    def weather_effect(self):
        """Outdoor games with rain (or 15+ mph wind) against other outdoor games, in two separate periods."""
        t = self.teams[(self.teams.season >= self.season - 3) & ~self.teams.indoor].copy()
        t["ypa"], t["ypc"], t["points"] = t.pass_yds / t.att, t.rush_yds / t.car, None
        s = self.h.plays_before(self.season, self.week)
        x = s.groupby(["game_id", "posteam"]).agg(cmp=("complete_pass", "sum"), a=("pass_attempt", "sum"), fum=("fumble_lost", "sum"), deep=("air_yards", lambda v: (v >= 20).sum()))
        t = t.merge(x, left_on=["game_id", "team"], right_index=True)
        t["catch_rate"], t["deep_attempts"] = t.cmp / t.a, t.deep
        out = {}
        for lab, k in (("rain", t.wet), ("wind_15_plus", t.wind >= 15)):
            for m in ("att", "car", "ypa", "ypc", "catch_rate", "deep_attempts", "fum", "plays", "drives"):
                parts = [boot(t[k & z][m].astype(float), t[~t.wet & (t.wind < 15) & z][m].astype(float)) for z in (t.season < self.season - 1, t.season >= self.season - 1)]
                ok = all(p and (p[1] > 0 or p[2] < 0) for p in parts) and parts[0][0] * parts[1][0] > 0
                out.setdefault(lab, []).append({"measure": m, "earlier_seasons": parts[0], "last_two_seasons": parts[1], "team_games": int(k.sum()), "verdict": "SUPPORTED" if ok else "HYPOTHESIS_ONLY"})
        return out

    def surprises(self, spread):
        """How often games like this one went off script. `spread` is the size of the favorite's line."""
        t = self.teams.dropna(subset=["margin", "spread", "total"])
        near = t[t.home & (t.spread.abs() - abs(spread)).abs().le(1.5)]
        fav = near.margin * np.sign(near.spread.replace(0, 1))
        both = t[t.game_id.isin(near.game_id)]
        base = self.teams.groupby("game_id").plays.sum()
        g = base.reindex(near.game_id)
        turn = self.d.assign(x=self.d.interception.fillna(0) + self.d.fumble_lost.fillna(0)).groupby(["game_id", "posteam"]).x.sum().unstack().T
        def rate(k):
            k = np.asarray(k, bool)
            p, n = k.mean(), len(k)
            half = 1.96 * np.sqrt(max(p * (1 - p), .25 / max(n, 1) / 4) / max(n, 1))
            return {"rate": _r(p), "low": _r(max(0, p - half)), "high": _r(min(1, p + half)), "games": n}
        p = self.players[self.players.season >= self.season - 1].sort_values(["season", "week"])
        z = p[p.pos == "RB"].copy()
        z["prev"] = z.groupby("player_id").carries.transform(lambda s: s.shift(1).ewm(halflife=5).mean())
        w = p[p.pos.isin(["WR", "TE"])].copy()
        w["prev"] = w.groupby("player_id").targets.transform(lambda s: s.shift(1).ewm(halflife=5).mean())
        return {"favorite_lost_outright": rate(fav < 0), "favorite_won_by_14_plus": rate(fav >= 14), "underdog_won_by_8_plus": rate(fav <= -8), "decided_by_7_or_less": rate(fav.abs() <= 7),
                "combined_plays_under_110": rate(g < 110), "combined_plays_over_135": rate(g > 135), "a_team_lost_3_plus_turnovers": rate((turn.max() >= 3).reindex(near.game_id).dropna()),
                "lead_back_under_60pct_of_usual_carries": rate(z[z.prev >= 12].carries < .6 * z[z.prev >= 12].prev), "lead_receiver_under_60pct_of_usual_targets": rate(w[w.prev >= 7].targets < .6 * w[w.prev >= 7].prev),
                "team_passed_10_more_than_average": rate((both.att - both.groupby("team").att.transform("mean")) >= 10)}

    # -- comparable player games --------------------------------------------------------------------------------------

    @lru_cache(None)
    def comparables(self):
        p = self.players[self.players.season >= self.season - 2].sort_values(["season", "week"]).copy()
        for c in ("targets", "carries", "pass_att"):
            p[f"pre_{c}"] = p.groupby("player_id")[c].transform(lambda s: s.shift(1).ewm(halflife=5).mean())
        a = p.groupby(["season", "week", "opp", "pos"])[["rec_yds", "rush_yds", "pass_yds"]].sum().reset_index().sort_values(["season", "week"])
        for c in ("rec_yds", "rush_yds", "pass_yds"):
            a[f"def_{c}"] = a.groupby(["season", "opp", "pos"])[c].transform(lambda s: s.shift(1).expanding(3).mean())
            a[f"pct_{c}"] = a.groupby(["season", "week", "pos"])[f"def_{c}"].rank(pct=True)
        return p.merge(a[["season", "week", "opp", "pos", "pct_rec_yds", "pct_rush_yds", "pct_pass_yds"]], on=["season", "week", "opp", "pos"], how="left"), a

    def comps(self, pos, market, volume, opp, line, k=3):
        """Games by same-position players with similar recent volume against defenses with a similar allowance."""
        c, a = self.comparables()
        vol, allow = {"rec_yds": ("pre_targets", "rec_yds"), "receptions": ("pre_targets", "rec_yds"), "targets": ("pre_targets", "rec_yds"), "rush_yds": ("pre_carries", "rush_yds"),
                      "carries": ("pre_carries", "rush_yds"), "rush_rec_yds": ("pre_carries", "rush_yds"), "pass_yds": ("pre_pass_att", "pass_yds"), "pass_att": ("pre_pass_att", "pass_yds")}[market]
        now = a[(a.season == self.season) & (a.pos == pos)].groupby("opp")[allow].mean().rank(pct=True)
        pct = float(now.get(opp, .5))
        z = c[(c.pos == pos) & c[vol].between(volume * .8 - .5, volume * 1.2 + .5) & (c[f"pct_{allow}"] - pct).abs().le(.2)].dropna(subset=[vol])
        if len(z) < 20:
            return {"games": len(z), "defense_allowance_percentile": _r(pct, 2), "hit_rate": None, "successes": [], "failures": []}
        hit = z[market] > line
        ex = lambda x: [{"game_id": r.game_id, "player": r.name, "player_id": r.player_id, "opponent": r.opp, "value": float(getattr(r, market))} for r in x.tail(k)[["game_id", "name", "player_id", "opp", market]].itertuples(index=False)]
        return {"games": len(z), "defense_allowance_percentile": _r(pct, 2), "hit_rate": _r(hit.mean()), "successes": ex(z[hit]), "failures": ex(z[~hit])}

    # -- field maps ---------------------------------------------------------------------------------------------------

    @lru_cache(None)
    def zones(self):
        """Twelve passing zones (four depths by three thirds): per defense, and per receiver."""
        d = self.now[self.now.att & self.now.receiver_player_id.notna() & self.now.pass_location.notna() & self.now.air_yards.notna()]
        z = pd.cut(d.air_yards, [-99, -1, 9, 19, 99], labels=["behind line", "0-9", "10-19", "20+"]).astype(str) + " " + d.pass_location
        x = pd.DataFrame(dict(team=d.defteam, off=d.posteam, who=d.receiver_player_id, zone=z, t=1, c=d.complete_pass.fillna(0), y=d.receiving_yards.fillna(0), td=d.ptd))
        a = x.groupby(["team", "zone"])[["t", "c", "y", "td"]].sum()
        a["ypt"] = a.y / a.t
        a["rank"] = a.groupby(level="zone").ypt.rank(method="min").astype(int)
        return a, x.groupby(["who", "zone"])[["t", "c", "y", "td"]].sum()

    @lru_cache(None)
    def lanes(self):
        """Seven rushing lanes: per defense, per offense and per runner (kneels and scrambles left out)."""
        d = self.now[(self.now.rush_attempt == 1) & (self.now.qb_kneel != 1) & (self.now.qb_scramble != 1) & self.now.run_location.notna()]
        lane = np.where(d.run_location == "middle", "middle", d.run_location + " " + d.run_gap.fillna("guard"))
        x = pd.DataFrame(dict(team=d.defteam, off=d.posteam, who=d.rusher_player_id, lane=lane, n=1, y=d.rushing_yards.fillna(0), ex=(d.rushing_yards >= 10).astype(int), td=d.rtd))
        f = lambda k: x.groupby([k, "lane"])[["n", "y", "ex", "td"]].sum().assign(ypc=lambda s: s.y / s.n)
        a, o = f("team"), f("off")
        a["rank"] = a.groupby(level="lane").ypc.rank(method="min").astype(int)
        o["rank"] = o.groupby(level="lane").ypc.rank(ascending=False, method="min").astype(int)
        return a, o, f("who")

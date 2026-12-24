"""Analyst forecast: script -> volume -> share -> efficiency, drawn jointly for both teams of one game.

Each intelligence stage owns one switch in COMPONENTS. backtest.py removes them one at a time and writes
validation.json; the live pipeline applies only the switches that file marks VALIDATED. Everything else is shown as
context and changes no number. Research only: projection_ready is always false.

Conserved in every draw: player targets + others = team targets, carries + others = team carries, receptions <= targets.
"""
from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd

from engines.intelligence.history import STATES, state

VERSION = "intelligence-analyst/1"
COMPONENTS = ("script", "coaching", "personnel", "opportunity", "matchup", "weather")
MARKETS = ("targets", "receptions", "rec_yds", "carries", "rush_yds", "rush_rec_yds", "pass_att", "pass_yds")
HALF_LIFE, KAPPA_T, KAPPA_C = 5.0, 45.0, 30.0       # games; share concentration (targets, carries). Set on 2025 only.
RIDGE = 8.0


def seed_for(*parts):
    return int.from_bytes(hashlib.sha256("|".join(map(str, parts)).encode()).digest()[:4], "big")


def _ewma(v, hl=HALF_LIFE):
    v = np.asarray(v, float)
    if not len(v):
        return np.nan
    w = 0.5 ** (np.arange(len(v))[::-1] / hl)
    return float((v * w).sum() / w.sum())


def _volume_frame(t):
    """Per team-game: what was known before it (own and opponent recent volume, coach tendency) and what happened."""
    t = t.sort_values(["season", "week"]).reset_index(drop=True)
    shifted = lambda key, col: t.groupby(key)[col].transform(lambda s: s.shift(1).ewm(halflife=HALF_LIFE).mean())
    out = t.copy()
    for col in ("att", "car"):
        out[f"own_{col}"] = shifted("team", col)
        out[f"opp_{col}"] = shifted("opp", col)
    out["coach_proe"] = t.groupby("coach")["proe"].transform(lambda s: s.shift(1).expanding().mean()).fillna(0.0)
    return out


def _design(f, use, margin):
    cols = [np.ones(len(f)), f.own_att, f.opp_att, f.own_car, f.opp_car]
    if "script" in use:
        m = np.asarray(margin, float)
        cols += [np.clip(m, -21, 21) / 7, np.abs(np.clip(m, -21, 21)) / 7, (f.total - 44) / 7]
    if "coaching" in use:
        cols += [f.coach_proe / 5]
    if "weather" in use:
        cols += [f.wet.astype(float), np.maximum(f.wind.astype(float) - 10, 0) / 5]
    return np.column_stack([np.asarray(c, float) for c in cols])


def _ridge(x, y, lam=RIDGE):
    s = x.std(0)
    s[0] = 1
    s[s == 0] = 1
    z = x / s
    pen = lam * np.eye(z.shape[1])
    pen[0, 0] = 0
    return np.linalg.solve(z.T @ z + pen, z.T @ y) / s


class Forecaster:
    """Everything fitted on games before (season, week)."""

    def __init__(self, hist, season, week, use=COMPONENTS):
        self.season, self.week, self.use = season, week, frozenset(use)
        self.t, self.p = hist.before(season, week)
        self.pos = hist.pos
        f = _volume_frame(self.t)
        self.latest = f
        f = f.dropna(subset=["own_att", "opp_att", "own_car", "opp_car", "margin", "total"])
        x = _design(f, self.use, f.margin)
        self.b_att, self.b_car = _ridge(x, f.att.to_numpy(float)), _ridge(x, f.car.to_numpy(float))
        self.resid = np.column_stack([f.att - x @ self.b_att, f.car - x @ self.b_car])
        self.tgt_rate = float(self.t.tgt.sum() / self.t.att.sum())
        ok = self.t.dropna(subset=["margin", "spread"])
        ok = ok[ok.home]
        self.margin_err = (ok.margin - ok.spread).to_numpy(float)
        recent = self.p[self.p.season >= season - 1]
        g = recent.groupby("pos")[["targets", "receptions", "rec_yds", "carries", "rush_yds"]].sum()
        self.lg = {k: dict(catch=r.receptions / max(r.targets, 1), ypr=r.rec_yds / max(r.receptions, 1), ypc=r.rush_yds / max(r.carries, 1)) for k, r in g.iterrows()}
        self.lg_ypa = float(recent.pass_yds.sum() / recent.pass_att.sum())
        self.defense = recent.groupby(["opp", "pos"])[["targets", "receptions", "rec_yds", "carries", "rush_yds"]].sum() if len(recent) else None
        self.by_player = dict(tuple(self.p[self.p.season >= season - 2].groupby("player_id")))
        self.by_team = dict(tuple(self.p.groupby("team")))

    # -- one team ---------------------------------------------------------------------------------------------------

    def volume_row(self, team, opp, coach, total, wet, wind):
        t = self.t
        own, face = t[t.team == team], t[t.opp == opp]
        tend = t[t.coach == coach].proe
        return pd.DataFrame([dict(own_att=_ewma(own.att[-24:]), own_car=_ewma(own.car[-24:]), opp_att=_ewma(face.att[-24:]), opp_car=_ewma(face.car[-24:]),
                                  coach_proe=float(tend.mean()) if len(tend) else 0.0, total=total, wet=bool(wet), wind=float(wind or 0))])

    def def_factor(self, opp, pos, num, den, n0):
        if "matchup" not in self.use or (opp, pos) not in self.defense.index:
            return 1.0
        d, lg = self.defense.loc[(opp, pos)], self.lg[pos]
        base = {"receptions": lg["catch"], "rec_yds": lg["ypr"], "rush_yds": lg["ypc"]}[num]
        return float(((d[num] + base * n0) / (d[den] + n0)) / base) if base else 1.0

    def roster(self, team, active=None):
        """Recent usage shares for this team's skill players. `active` limits it to who can play."""
        g = self.by_team.get(team)
        if g is None:
            return []
        weeks = g[["season", "week"]].drop_duplicates().tail(10)
        g = g.merge(weeks, on=["season", "week"])
        tot = g.groupby(["season", "week"])[["targets", "carries"]].sum().rename(columns={"targets": "tt", "carries": "tc"})
        rows, ids = [], list(dict.fromkeys(g.player_id))
        if active is not None:
            ids = [i for i in dict.fromkeys([*active]) if i in self.by_player or i in set(ids)]
        for pid in ids:
            h = self.by_player.get(pid)
            if h is None or not len(h):
                continue
            mine = g[g.player_id == pid].merge(tot, on=["season", "week"])
            if len(mine) >= 1:
                ts, cs = _ewma(mine.targets / mine.tt.clip(lower=1)), _ewma(mine.carries / mine.tc.clip(lower=1))
                n = len(mine)
            else:                                # new to this team: half of what he did elsewhere
                last = h.tail(6)
                ts, cs, n = float(last.targets.mean() / 33) * .5, float(last.carries.mean() / 27) * .5, 0
            shrink = n / (n + 1.5)
            pos = h.pos.iloc[-1]
            prior_t = {"WR": .08, "TE": .06, "RB": .05}.get(pos, 0.0)
            ts = ts * shrink + prior_t * (1 - shrink) * (0 if pos == "QB" else 1)
            rows.append(dict(player_id=pid, name=h.name.iloc[-1], pos=pos, target_share=ts, carry_share=cs * (n + .5) / (n + 1.0) if n else cs, games=n,
                             raw_targets=_ewma(mine.targets) if n else h.targets.tail(6).mean() * .5, raw_carries=_ewma(mine.carries) if n else h.carries.tail(6).mean() * .5))
        return rows

    def rates(self, row, opp):
        h, lg = self.by_player[row["player_id"]].tail(24), self.lg.get(row["pos"]) or self.lg["WR"]
        tg, rc, ry, ca, ru = (h[c].sum() for c in ("targets", "receptions", "rec_yds", "carries", "rush_yds"))
        catch = (rc + lg["catch"] * 40) / (tg + 40) * self.def_factor(opp, row["pos"], "receptions", "targets", 120)
        ypr = (ry + lg["ypr"] * 30) / (rc + 30) * self.def_factor(opp, row["pos"], "rec_yds", "receptions", 120)
        ypc = (ru + lg["ypc"] * 80) / (ca + 80) * self.def_factor(opp, row["pos"], "rush_yds", "carries", 250)
        return dict(catch=float(np.clip(catch, .3, .95)), ypr=float(np.clip(ypr, 4, 25)), ypc=float(np.clip(ypc, 1.5, 9)))

    def qb_factor(self, team, qb):
        """For a new starter only: his yards per attempt against what the team's receivers have been getting."""
        if "personnel" not in self.use or qb is None:
            return 1.0
        h = self.by_player.get(qb)
        a, y = (h.pass_att.tail(24).sum(), h.pass_yds.tail(24).sum()) if h is not None else (0, 0)
        mine = (y + .93 * self.lg_ypa * 150) / (a + 150)
        g = self.by_team[team]
        g = g[g.pass_att > 0].tail(8)
        if g[g.player_id == qb].pass_att.sum() >= .5 * g.pass_att.sum():
            return 1.0
        been = (g.pass_yds.sum() + self.lg_ypa * 60) / (g.pass_att.sum() + 60)
        return float(np.clip(mine / been, .75, 1.25))

    # -- one game ---------------------------------------------------------------------------------------------------

    def draw(self, game_id, home, away, spread, total, *, coaches, actives=None, qbs=None, wet=False, wind=0, n=10_000, seed=None):
        """Joint draws. `spread` is the expected home margin. Returns {team: {...}} with arrays of length n."""
        rng = np.random.default_rng(seed_for(VERSION, game_id) if seed is None else seed)
        margin = np.round(spread + rng.choice(self.margin_err, n))
        margin[margin == 0] = rng.choice([-1, 1], int((margin == 0).sum()))      # ties are about 0.4% of games
        out = {}
        for team, opp, side in ((home, away, 1), (away, home, -1)):
            out[team] = self._team(rng, team, opp, side * margin, coaches.get(team), total, (actives or {}).get(team), (qbs or {}).get(team), wet, wind, n)
        return {"margin_home": margin, "teams": out}

    def _team(self, rng, team, opp, margin, coach, total, active, qb, wet, wind, n):
        row = self.volume_row(team, opp, coach, total, wet, wind)
        f = pd.concat([row] * 1, ignore_index=True)
        base = _design(f, self.use, [0.0])[0]
        x = np.repeat(base[None], n, 0)
        if "script" in self.use:
            m = np.clip(margin, -21, 21) / 7
            x[:, 5], x[:, 6] = m, np.abs(m)
        e = self.resid[rng.integers(0, len(self.resid), n)]
        att = np.clip(np.round(x @ self.b_att + e[:, 0]), 12, 70).astype(int)
        car = np.clip(np.round(x @ self.b_car + e[:, 1]), 8, 60).astype(int)
        tgt = rng.binomial(att, self.tgt_rate)
        rows = self.roster(team, active)
        qf = self.qb_factor(team, qb)
        if "weather" in self.use and wet:
            qf *= .95
        ts, cs = (np.array([r[k] for r in rows]) for k in ("target_share", "carry_share"))
        if not len(rows):
            raise ValueError(f"no usable history for {team}")
        ts, cs = ts * min(1, .97 / ts.sum()) if ts.sum() > .97 else ts * (.95 / ts.sum()), cs * (.97 / cs.sum())
        if "opportunity" in self.use:
            t_all, c_all = self._split(rng, tgt, ts, KAPPA_T), self._split(rng, car, cs, KAPPA_C)
        else:                                    # his own recent count, unconnected to the team total
            t_all = np.stack([rng.poisson(max(r["raw_targets"], .05), n) for r in rows], 1)
            c_all = np.stack([rng.poisson(max(r["raw_carries"], .02), n) for r in rows], 1)
        team_eff = rng.lognormal(-.5 * .16 ** 2, .16, n) * qf
        players = {}
        for i, r in enumerate(rows):
            q = self.rates(r, opp)
            t_i, c_i = t_all[:, i], c_all[:, i]
            rec = rng.binomial(t_i, np.clip(q["catch"] * (1 + (qf - 1) * .35), .2, .97))
            ry = np.where(rec > 0, rng.gamma(np.maximum(rec, 1) * 1.25, q["ypr"] / 1.25) * team_eff, 0.0)
            shift = 3.0
            ru = np.where(c_i > 0, rng.gamma(np.maximum(c_i, 1) * (q["ypc"] + shift) ** 2 / 36.0, 36.0 / (q["ypc"] + shift)) - shift * c_i, 0.0)
            players[r["player_id"]] = dict(name=r["name"], pos=r["pos"], games=r["games"], target_share=float(ts[i]), carry_share=float(cs[i]), rates=q,
                                           targets=t_i, receptions=rec, rec_yds=np.round(ry), carries=c_i, rush_yds=np.round(ru), rush_rec_yds=np.round(ry) + np.round(ru))
        rest = 1 - ts.sum()
        named = sum(p["rec_yds"] for p in players.values())
        extra = np.round(np.maximum(tgt - t_all.sum(1), 0) * 6.8 * qf) if "opportunity" in self.use else np.round(tgt * rest * 6.8)
        team_out = dict(margin=margin, pass_att=att, targets=tgt, carries=car, pass_yds=named + extra, qb_factor=qf, volume_inputs=row.iloc[0].to_dict(), players=players,
                        state=state(margin), conserved=bool((t_all.sum(1) <= tgt).all() and (c_all.sum(1) <= car).all()) if "opportunity" in self.use else False)
        if qb and qb in self.by_player:
            team_out["passer"] = qb
            if qb not in players:
                h = self.by_player[qb]
                players[qb] = dict(name=h.name.iloc[-1], pos="QB", games=0, target_share=0.0, carry_share=0.0, rates={}, **{k: np.zeros(n) for k in ("targets", "receptions", "rec_yds", "carries", "rush_yds", "rush_rec_yds")})
            players[qb]["pass_att"], players[qb]["pass_yds"] = att, team_out["pass_yds"]
        return team_out

    @staticmethod
    def _split(rng, total, share, kappa):
        """Dirichlet-multinomial split of `total` between named players and everyone else, never more than the total."""
        n, k = len(total), len(share)
        a = np.append(np.maximum(share, 1e-3), max(1 - share.sum(), 1e-3)) * kappa
        w = rng.gamma(a, 1.0, (n, k + 1))
        w /= w.sum(1, keepdims=True)
        out, left, mass = np.zeros((n, k), int), total.copy(), np.ones(n)
        for i in range(k):
            out[:, i] = rng.binomial(left, np.clip(w[:, i] / np.maximum(mass, 1e-12), 0, 1))
            left = left - out[:, i]
            mass = mass - w[:, i]
        return out


def markets_of(player):
    return {m: player[m] for m in MARKETS if m in player}


def script_table(team):
    """Probability of each final-margin state and the volume that goes with it."""
    rows = {}
    for s in STATES:
        k = team["state"] == s
        if k.any():
            rows[s] = dict(probability=float(k.mean()), pass_att=float(team["pass_att"][k].mean()), carries=float(team["carries"][k].mean()))
    return rows

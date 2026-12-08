"""Fitted DOOE components, all strictly from plays with game_date < cutoff.

Equation map (spec numbering):
  C  play selection          PlaySelect  multinomial {run, pass, punt, fg, kneel, spike}, coach/team + defense effects
  D  dropback outcomes       DropOut     multinomial {target, untargeted, sack, scramble}, QB / offense / defense
     interceptions           IntModel    logistic per pass attempt, QB + defense
  E  defensive suppression   group effects inside C, D, INT, penalties, fumbles and the defensive run-yard factor
  A  clock                   ClockPools  whole-play elapsed draws by (outcome kind x clock regime), team tempo
  B  transitions             SpecialTeams (kickoff/punt/turnover start pools, FG make curve, XP/2pt), penalties
  F  shared game randomness  latent_cov  covariance of team-game residual effects (pace, pass tendency, rush eff,
                                          accuracy, disruption) from chronological residuals, shrunk
Nothing here hardcodes a football tendency: every rate, curve and pool is estimated from the training window.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import data as D
from .glm import fit_mlogit, make_group, ridge_effects, MLogit

KINDS = ("run", "complete", "incomplete", "sack", "scramble", "kneel", "spike", "nplay", "punt", "fg", "score",
         "turnover")
KIND = {k: i for i, k in enumerate(KINDS)}
NREG = 4


# ------------------------------------------------------------------------------------------------- features
def feat_select(down, togo, yl, margin, gsr, hsr, qtr, vac_rush=None, vac_tgt=None):
    down, togo, yl, margin, gsr, hsr, qtr = (np.asarray(a, float) for a in (down, togo, yl, margin, gsr, hsr, qtr))
    n = len(down)
    d2, d3, d4 = (down == 2), (down == 3), (down == 4)
    lt = np.log1p(np.clip(togo, 1, 40))
    y = yl / 100.0
    fgr = (yl <= 37)
    m = np.clip(margin, -28, 28) / 14.0
    el = 1 - np.clip(gsr, 0, 3600) / 3600.0
    late = (qtr >= 4) & (gsr <= 300)
    vlate = (qtr >= 4) & (gsr <= 120)
    h2 = hsr <= 120
    hend = hsr <= 30
    cols = [np.ones(n), d2, d3, d4, lt, togo <= 2, togo >= 10, y, y ** 2, yl <= 5, (yl > 5) & (yl <= 10), fgr,
            d4 * y, d4 * lt, d4 * fgr, d4 * (yl <= 5), d4 * (togo <= 1), m, m * el, (m ** 2) * el, (margin > 0) * vlate,
            (margin > 0) * late, (margin < 0) * late, h2, h2 * (margin <= 0), hend, hend * fgr, d4 * m * el,
            d4 * (margin < 0) * late, h2 * (qtr == 2), d3 * lt, d2 * lt,
            np.zeros(n) if vac_rush is None else np.asarray(vac_rush, float),
            np.zeros(n) if vac_tgt is None else np.asarray(vac_tgt, float)]
    return np.column_stack(cols).astype(float)


def feat_db(down, togo, yl, margin, gsr, hsr, qtr):
    down, togo, yl, margin, gsr, hsr, qtr = (np.asarray(a, float) for a in (down, togo, yl, margin, gsr, hsr, qtr))
    n = len(down)
    late = (qtr >= 4) & (gsr <= 300)
    lt = np.log1p(np.clip(togo, 1, 40))
    return np.column_stack([np.ones(n), down == 3, down == 4, lt, (down == 3) * lt, yl / 100, yl <= 10, yl <= 3,
                            np.clip(margin, -28, 28) / 14, (margin < 0) * late, hsr <= 120]).astype(float)


def feat_int(down, yl, margin, gsr, qtr):
    down, yl, margin, gsr, qtr = (np.asarray(a, float) for a in (down, yl, margin, gsr, qtr))
    n = len(down)
    late = (qtr >= 4) & (gsr <= 300)
    return np.column_stack([np.ones(n), down == 3, yl <= 10, (margin < -8) * late]).astype(float)


def decay_w(dates, cutoff, half_life_days):
    d = (pd.Timestamp(cutoff) - pd.to_datetime(pd.Series(dates))).dt.days.values.astype(float)
    return np.power(0.5, d / half_life_days)


# ------------------------------------------------------------------------------------------- personnel input
def share_history(cutoff, games=None):
    """Pregame EWMA (alpha .3) designed-carry and target shares per team, game by game, from data before each game.

    Every player in the team's history decays each game (share 0 when absent or untouched), so a long-term absence
    fades over ~5 games as the replacement's own share grows. Returns {(game_id, team): {"rush": {pid: s},
    "tgt": {pid: s}}} (snapshot BEFORE that game) and {team: {"rush": ..., "tgt": ...}} (state after the last game
    before cutoff, for live slates)."""
    p = D.plays()
    p = p[(p.game_date < cutoff) | (p.game_id.isin(games or []))]
    tg = p[p.posteam.notna()].groupby(["game_id", "posteam"]).game_date.first().reset_index().sort_values(["game_date", "game_id"])
    sh = {}
    for kind, col, flag in (("rush", "rusher_player_id", "is_des"), ("tgt", "receiver_player_id", "is_tgt")):
        x = p[p[flag]]
        c = x.groupby(["game_id", "posteam", col]).size()
        tot = x.groupby(["game_id", "posteam"]).size()
        sh[kind] = (c / tot.reindex(c.index.droplevel(2)).values)
    pre, state = {}, {}
    for r in tg.itertuples(index=False):
        st = state.setdefault(r.posteam, {"rush": {}, "tgt": {}})
        pre[(r.game_id, r.posteam)] = {k: dict(v) for k, v in st.items()}
        if r.game_date >= cutoff:
            continue
        for kind in ("rush", "tgt"):
            s_ = sh[kind]
            cur = s_.loc[(r.game_id, r.posteam)].to_dict() if (r.game_id, r.posteam) in s_.index.droplevel(2) else {}
            e = st[kind]
            for pid in set(e) | set(cur):
                e[pid] = 0.7 * e.get(pid, 0.0) + 0.3 * float(cur.get(pid, 0.0)) if pid in e else float(cur[pid])
    return pre, state


def vacated(ewm: dict, active: set, floor=0.05) -> float:
    tot = sum(ewm.values())
    if tot <= 0:
        return 0.0
    return float(sum(v for k, v in ewm.items() if v >= floor and k not in active) / tot)


def vacated_shares(cutoff, games=None):
    """Per (game, team) vacated carry / target share vs that game's snap-based active set (training feature)."""
    from engines.spatial import data as SD
    sn = SD.snaps()
    on = sn[sn.offense_snaps > 0].groupby("game_id").gsis_id.apply(set).to_dict()
    pre, _ = share_history(cutoff, games)
    out = {}
    for (gid, team), e in pre.items():
        act = on.get(gid)
        if act is None:
            out[(gid, team)] = {"rush": 0.0, "tgt": 0.0}
            continue
        out[(gid, team)] = {k: vacated(e[k], act) for k in ("rush", "tgt")}
    return out


# ---------------------------------------------------------------------------------------------- components
@dataclass
class Params:
    cutoff: str
    select: MLogit = None
    dbout: MLogit = None
    intm: MLogit = None
    pen: MLogit = None
    fum: MLogit = None
    coach_mode: str = "coach"
    clock: dict = field(default_factory=dict)       # (kind, regime) -> np.ndarray elapsed
    tempo: dict = field(default_factory=dict)       # group label -> log tempo multiplier (regime 0)
    tempo_mode: str = "team"
    pen_pool: np.ndarray = None                     # [m, 3] (gain from offense view, first_down, is_offense)
    sack_yds: np.ndarray = None
    kneel_yds: np.ndarray = None
    ko_start: np.ndarray = None                     # receiving team yardline_100 at first snap
    punt_pool: dict = field(default_factory=dict)   # bucket -> [m, 2] (opp start yl, return td)
    to_pool: dict = field(default_factory=dict)     # ("int"|"fum", bucket) -> [m, 2]
    fg_coef: np.ndarray = None                      # logistic on kick distance
    xp_make: float = 0.94
    two_rate: dict = field(default_factory=dict)    # margin-after-TD bucket -> P(go for 2)
    two_succ: float = 0.47
    run_def: dict = field(default_factory=dict)     # defense -> multiplicative factor on designed-run gains
    run_off: dict = field(default_factory=dict)
    ypc_league: float = 4.3
    latent: dict = field(default_factory=dict)      # names, Sigma, sd
    meta: dict = field(default_factory=dict)


def _group_labels(df, mode):
    if mode == "coach":
        return df.coach.astype(str).values
    if mode == "team":
        return (df.posteam.astype(str) + "_" + df.season.astype(str)).values
    return np.array([None] * len(df))


def fit(cutoff: str, half_life=365.0, coach_mode="coach", lam_off=30.0, lam_def=60.0, lam_qb=40.0,
        use_def=True, use_personnel=True, window_days=800) -> Params:
    since = (pd.Timestamp(cutoff) - pd.Timedelta(days=window_days)).strftime("%Y-%m-%d")
    S = D.scrimmage(cutoff, since)
    S = S[S.cls.isin(D.CLASSES)]
    w = decay_w(S.game_date.values, cutoff, half_life)
    P = Params(cutoff=cutoff, coach_mode=coach_mode)
    # ---------------- C: play selection
    vac = vacated_shares(cutoff) if use_personnel else {}
    vr = np.array([vac.get((g, t), {}).get("rush", 0.0) for g, t in zip(S.game_id, S.posteam)])
    vt = np.array([vac.get((g, t), {}).get("tgt", 0.0) for g, t in zip(S.game_id, S.posteam)])
    X = feat_select(S.down, S.ydstogo, S.yardline_100, S.margin, S.game_seconds_remaining, S.half_seconds_remaining,
                    S.qtr, vr, vt)
    y = S.cls.map({c: i for i, c in enumerate(D.CLASSES)}).values
    groups = []
    if coach_mode in ("coach", "team"):
        lab = _group_labels(S, coach_mode)
        groups.append(make_group("off_pass", lab, (1,), lam_off))
        groups.append(make_group("off_4th", lab, (2, 3), lam_off * 2))
    if use_def:
        groups.append(make_group("def_pass", (S.defteam.astype(str) + "_" + S.season.astype(str)).values, (1,), lam_def))
    P.select = fit_mlogit(X, y, len(D.CLASSES), groups, w)
    # ---------------- D: dropback outcomes
    B = S[S.is_db]
    wb = decay_w(B.game_date.values, cutoff, half_life)
    Xb = feat_db(B.down, B.ydstogo, B.yardline_100, B.margin, B.game_seconds_remaining, B.half_seconds_remaining, B.qtr)
    yb = B.dbout.map({c: i for i, c in enumerate(D.DB_OUT)}).values
    g2 = [make_group("qb", B.passer_player_id.fillna(B.rusher_player_id).astype(str).values, (1, 2, 3), lam_qb),
          make_group("off", (B.posteam.astype(str) + "_" + B.season.astype(str)).values, (2,), lam_off)]
    if use_def:
        g2.append(make_group("def", (B.defteam.astype(str) + "_" + B.season.astype(str)).values, (1, 2, 3), lam_def))
    P.dbout = fit_mlogit(Xb, yb, len(D.DB_OUT), g2, wb)
    # ---------------- INT per pass attempt (targeted or not)
    A = B[B.dbout.isin(["target", "untargeted"])]
    wa = decay_w(A.game_date.values, cutoff, half_life)
    Xi = feat_int(A.down, A.yardline_100, A.margin, A.game_seconds_remaining, A.qtr)
    gi = [make_group("qb", A.passer_player_id.astype(str).values, (1,), lam_qb * 3)]
    if use_def:
        gi.append(make_group("def", (A.defteam.astype(str) + "_" + A.season.astype(str)).values, (1,), lam_def * 3))
    P.intm = fit_mlogit(Xi, (A.interception.fillna(0) == 1).astype(int).values, 2, gi, wa)
    # ---------------- penalties (accepted, play nullified) per snap
    Pl = D.plays()
    Pl = Pl[(Pl.game_date < cutoff) & (Pl.game_date >= since) & Pl.posteam.notna() & Pl.down.notna()]
    snaps = Pl[Pl.cls.isin(D.CLASSES + ("nplay",))]
    yn = (snaps.cls == "nplay").astype(int).values
    wn = decay_w(snaps.game_date.values, cutoff, half_life)
    Xn = np.ones((len(snaps), 1))
    gn = [make_group("off", (snaps.posteam.astype(str) + "_" + snaps.season.astype(str)).values, (1,), 200.0)]
    if use_def:
        gn.append(make_group("def", (snaps.defteam.astype(str) + "_" + snaps.season.astype(str)).values, (1,), 200.0))
    P.pen = fit_mlogit(Xn, yn, 2, gn, wn)
    npl = snaps[snaps.cls == "nplay"]
    is_off = (npl.penalty_team == npl.posteam).values
    py = npl.penalty_yards.fillna(0).values.astype(float)
    gain = np.where(is_off, -py, py)
    fd = (~is_off) & ((npl.first_down_penalty.fillna(0).values == 1) | (gain >= npl.ydstogo.values))
    P.pen_pool = np.column_stack([gain, fd, is_off]).astype(float)
    # ---------------- fumbles lost on designed runs and scrambles
    R = S[S.cls == "run"]
    wr = decay_w(R.game_date.values, cutoff, half_life)
    P.fum = fit_mlogit(np.ones((len(R), 1)), (R.fumble_lost.fillna(0) == 1).astype(int).values, 2,
                       [make_group("off", (R.posteam.astype(str) + "_" + R.season.astype(str)).values, (1,), 400.0)], wr)
    # defensive run-yard factor (Eq E): ridge on winsorised designed-run gains, offense + defense
    yy = np.clip(R.yards.values, -10, 40)
    gr = [make_group("off", (R.posteam.astype(str) + "_" + R.season.astype(str)).values, (0,), 300.0),
          make_group("def", (R.defteam.astype(str) + "_" + R.season.astype(str)).values, (0,), 300.0)]
    mu, eff = ridge_effects(yy, gr, wr, lam=300.0)
    P.ypc_league = float(mu)
    if use_def:
        P.run_def = {l: float(np.exp(np.clip(v / max(mu, 1.0), -0.35, 0.35))) for l, v in zip(*eff["def"])}
    P.run_off = {l: float(v) for l, v in zip(*eff["off"])}
    # ---------------- sacks / kneels yards
    P.sack_yds = S.loc[S.is_sack, "yards"].values.astype(float)
    P.kneel_yds = S.loc[S.cls == "kneel", "yards"].values.astype(float)
    # ---------------- A: clock pools
    pl = Pl.copy()
    kind = np.full(len(pl), -1)
    scoring = ((pl.touchdown.fillna(0) == 1) | (pl.field_goal_result == "made")).values
    tov = ((pl.interception.fillna(0) == 1) | (pl.fumble_lost.fillna(0) == 1)).values
    kind[(pl.cls == "run").values] = KIND["run"]
    kind[((pl.dbout == "target") & (pl.complete_pass == 1)).values] = KIND["complete"]
    kind[((pl.dbout.isin(["target", "untargeted"])) & (pl.complete_pass != 1)).values] = KIND["incomplete"]
    kind[(pl.dbout == "sack").values] = KIND["sack"]
    kind[(pl.dbout == "scramble").values] = KIND["scramble"]
    for k in ("kneel", "spike", "nplay", "punt", "fg"):
        kind[(pl.cls == k).values] = KIND[k]
    kind[scoring & (kind >= 0)] = KIND["score"]
    kind[tov & (kind >= 0)] = KIND["turnover"]
    pl["kind"] = kind
    pl = pl[pl.kind >= 0]
    for (k, r), g in pl.groupby(["kind", "regime"]):
        P.clock[(int(k), int(r))] = g.elapsed.values.astype(np.float32)
    for k in range(len(KINDS)):
        for r in range(NREG):
            if (k, r) not in P.clock or len(P.clock[(k, r)]) < 30:
                P.clock[(k, r)] = pl.loc[pl.kind == k, "elapsed"].values.astype(np.float32)
    # team tempo (regime 0, run/complete plays): shrunk log ratio vs league
    base = pl[(pl.regime == 0) & pl.kind.isin([KIND["run"], KIND["complete"]])]
    # centred on the league mean of the LOG elapsed (not log of the mean elapsed: by Jensen that is negative
    # for every team and made every team play ~1.5 snaps/game too fast; found on the 2025 development block)
    lel = np.log(np.clip(base.elapsed, 3, 60))
    base = base.assign(r=lel - lel.groupby(base.kind).transform("mean"))
    lab = _group_labels(base, "coach" if coach_mode == "coach" else "team")
    tt = pd.DataFrame({"g": lab, "r": base.r.values}).groupby("g").r.agg(["sum", "count"])
    P.tempo = (tt["sum"] / (tt["count"] + 150.0)).to_dict()
    P.tempo_mode = "coach" if coach_mode == "coach" else "team"
    # ---------------- B: special teams and possession transitions
    _special(P, Pl, cutoff, since)
    P.meta = dict(n_scrimmage=int(len(S)), since=since, half_life=half_life, coach_mode=coach_mode,
                  lam=dict(off=lam_off, deff=lam_def, qb=lam_qb), use_def=use_def, use_personnel=use_personnel)
    return P


def _bucket(yl):
    return np.minimum((np.asarray(yl, float) // 10).astype(int), 9)


def _special(P: Params, Pl, cutoff, since):
    p = D.plays()
    p = p[(p.game_date < cutoff) & (p.game_date >= since)]
    scr = p[p.cls.isin(D.CLASSES) & p.posteam.notna()]
    # next scrimmage snap by the other team, within the game
    s = scr[["game_id", "play_id", "posteam", "yardline_100", "game_half"]].reset_index(drop=True)
    first = s.groupby(["game_id", "posteam", "game_half"]).head(1)
    # kickoff receiving starts: first snap of drives whose start transition is KICKOFF (recent rules era)
    ko = scr[(scr.drive_start_transition == "KICKOFF")].groupby(["game_id", "fixed_drive"]).yardline_100.first()
    P.ko_start = ko.values.astype(float)
    # pools from possession-ending plays
    p2 = p[p.posteam.notna()].reset_index(drop=True)
    gid = s.game_id.values
    pos = s.posteam.values
    pid = s.play_id.values
    order = {g: i for i, g in enumerate(pd.unique(gid))}

    def next_start(rows):
        out = []
        for r in rows.itertuples(index=False):
            m = (s.game_id.values == r.game_id) & (s.play_id.values > r.play_id) & (s.posteam.values == r.defteam)
            j = np.flatnonzero(m)
            out.append(float(s.yardline_100.values[j[0]]) if len(j) else np.nan)
        return np.array(out)

    # vectorised next-start via merge_asof on play_id per (game, team)
    s2 = s.rename(columns={"posteam": "defteam", "yardline_100": "next_yl", "play_id": "next_pid"})[
        ["game_id", "defteam", "next_pid", "next_yl"]].sort_values("next_pid")

    def attach(rows):
        rows = rows[["game_id", "play_id", "defteam", "yardline_100", "return_touchdown", "td_team", "posteam",
                     "kick_distance"]].copy().sort_values("play_id")
        rows["play_id"] = rows.play_id.astype(float)
        s3 = s2.copy()
        s3["next_pid"] = s3.next_pid.astype(float)
        m = pd.merge_asof(rows, s3, left_on="play_id", right_on="next_pid", by=["game_id", "defteam"],
                          direction="forward")
        m["ret_td"] = ((m.return_touchdown.fillna(0) == 1) | ((m.td_team.notna()) & (m.td_team == m.defteam))).astype(float)
        return m

    pu = attach(p2[p2.cls == "punt"])
    pu = pu[pu.next_yl.notna() | (pu.ret_td == 1)]
    pu["next_yl"] = pu.next_yl.fillna(0)
    for b, g in pu.groupby(_bucket(pu.yardline_100.values)):
        P.punt_pool[int(b)] = g[["next_yl", "ret_td"]].values.astype(float)
    allp = pu[["next_yl", "ret_td"]].values
    for b in range(10):
        if b not in P.punt_pool or len(P.punt_pool[b]) < 20:
            P.punt_pool[b] = allp
    for nm, msk in (("int", p2.interception.fillna(0) == 1), ("fum", (p2.fumble_lost.fillna(0) == 1) & p2.off_play)):
        t = attach(p2[msk])
        t = t[t.next_yl.notna() | (t.ret_td == 1)]
        t["next_yl"] = t.next_yl.fillna(0)
        # store opp start relative to the turnover spot: rel = next_yl - (100 - yl)
        t["rel"] = t.next_yl - (100 - t.yardline_100)
        for b, g in t.groupby(_bucket(t.yardline_100.values)):
            P.to_pool[(nm, int(b))] = g[["rel", "ret_td"]].values.astype(float)
        a = t[["rel", "ret_td"]].values
        for b in range(10):
            if (nm, b) not in P.to_pool or len(P.to_pool[(nm, b)]) < 20:
                P.to_pool[(nm, b)] = a
    # field goals: make probability vs kick distance (logistic, league)
    f = p[(p.field_goal_attempt.fillna(0) == 1) & p.kick_distance.notna()]
    X = np.column_stack([np.ones(len(f)), f.kick_distance.values / 10.0, (f.kick_distance.values / 10.0) ** 2])
    yv = (f.field_goal_result == "made").astype(int).values
    m = fit_mlogit(X, yv, 2, w=decay_w(f.game_date.values, cutoff, 365.0), lam_dense=1e-3)
    P.fg_coef = m.W[1]
    xp = p[p.extra_point_attempt.fillna(0) == 1]
    P.xp_make = float(((xp.extra_point_result == "good").sum() + 10) / (len(xp) + 11))
    two = p[p.two_point_attempt.fillna(0) == 1]
    P.two_succ = float(((two.two_point_conv_result == "success").sum() + 5) / (len(two) + 10))
    # P(go for two | margin after the TD before the try), by margin bucket, shrunk to the league rate
    tries = pd.concat([xp.assign(two=0), two.assign(two=1)])
    mg = tries.score_differential.fillna(0).values  # posteam margin at the try (TD already counted)
    tries = tries.assign(b=np.clip(mg, -21, 21).astype(int))
    lg = tries.two.mean()
    rr = tries.groupby("b").two.agg(["sum", "count"])
    P.two_rate = ((rr["sum"] + 10 * lg) / (rr["count"] + 10)).to_dict()
    P.two_rate["_league"] = float(lg)


# --------------------------------------------------------------------------------- Eq F: latent covariance
LATENT = ("pace", "pass", "rush_eff", "accuracy", "disruption")


def latent_cov(cutoff: str, P: Params, shrink=0.5, window_days=800) -> dict:
    """Team-game residual effects relative to each fitted model, then method-of-moments variances net of
    within-game sampling noise; correlations from the residual correlation, shrunk toward 0 by `shrink`.

    pace       log(mean elapsed regime-0 run/complete snaps / league)                  (seconds scale)
    pass       logit(observed dropback rate) - logit(mean model P(pass | state, team))  on run/pass snaps
    rush_eff   log(mean designed-run gain + 6) - log(model mean + 6)
    accuracy   logit(completion rate on targets) - logit(league target completion)     (team-game)
    disruption logit(sack rate per dropback) - logit(model sack rate)
    Training rows are games before cutoff; models were fitted on the same window (in-sample residuals inflate
    nothing here because the group effects absorb team means; residual = within-team game-to-game variation)."""
    since = (pd.Timestamp(cutoff) - pd.Timedelta(days=window_days)).strftime("%Y-%m-%d")
    S = D.scrimmage(cutoff, since)
    S = S[S.cls.isin(["run", "pass"])].copy()
    X = feat_select(S.down, S.ydstogo, S.yardline_100, S.margin, S.game_seconds_remaining, S.half_seconds_remaining, S.qtr)
    gidx = {}
    if "off_pass" in P.select.groups_meta:
        gidx["off_pass"] = P.select.level_index("off_pass", _group_labels(S, P.coach_mode))
    if "def_pass" in P.select.groups_meta:
        gidx["def_pass"] = P.select.level_index("def_pass", (S.defteam.astype(str) + "_" + S.season.astype(str)).values)
    pr = P.select.proba(X, gidx)
    S["p_pass"] = pr[:, 1] / np.clip(pr[:, 0] + pr[:, 1], 1e-9, None)
    S["db"] = (S.cls == "pass").astype(float)
    B = S[S.is_db].copy()
    Xb = feat_db(B.down, B.ydstogo, B.yardline_100, B.margin, B.game_seconds_remaining, B.half_seconds_remaining, B.qtr)
    gb = {"qb": P.dbout.level_index("qb", B.passer_player_id.fillna(B.rusher_player_id).astype(str).values),
          "off": P.dbout.level_index("off", (B.posteam.astype(str) + "_" + B.season.astype(str)).values)}
    if "def" in P.dbout.groups_meta:
        gb["def"] = P.dbout.level_index("def", (B.defteam.astype(str) + "_" + B.season.astype(str)).values)
    B["p_sack"] = P.dbout.proba(Xb, gb)[:, 2]
    B["sack"] = B.is_sack.astype(float)
    T = B[B.is_tgt]
    lgc = float((T.complete_pass == 1).mean())
    R = S[S.cls == "run"]
    key = ["game_id", "posteam"]
    a = S.groupby(key).agg(n=("db", "size"), o=("db", "mean"), e=("p_pass", "mean"))
    b = B.groupby(key).agg(nb=("sack", "size"), so=("sack", "mean"), se=("p_sack", "mean"))
    c = T.groupby(key).agg(nt=("complete_pass", "size"), co=("complete_pass", "mean"))
    d = R.groupby(key).agg(nr=("yards", "size"), ro=("yards", "mean"), rv=("yards", "var"))
    pl = D.plays()
    pl = pl[(pl.game_date < cutoff) & (pl.game_date >= since) & (pl.regime == 0) & pl.cls.isin(["run"]) ]
    e = pl.groupby(key).agg(n_e=("elapsed", "size"), eo=("elapsed", "mean"), ev=("elapsed", "var"))
    df = a.join(b).join(c).join(d).join(e).dropna()
    lg_e = float(pl.elapsed.mean())
    lgt = lambda x: np.log(np.clip(x, 1e-3, 1 - 1e-3) / (1 - np.clip(x, 1e-3, 1 - 1e-3)))
    res = pd.DataFrame({
        "pace": np.log(df.eo / lg_e),
        "pass": lgt(df.o) - lgt(df.e),
        "rush_eff": np.log(df.ro + 6) - np.log(P.ypc_league + 6),
        "accuracy": lgt(df.co) - lgt(lgc),
        "disruption": lgt(df.so.clip(0.005)) - lgt(df.se),
    })
    # remove team-season means (persistent effects are carried by the group effects, not the game shock)
    tm = df.index.get_level_values(1)
    res = res - res.groupby(tm).transform("mean")
    # sampling-noise variance on each scale (delta method), averaged
    noise = {
        "pace": float(np.nanmean(df.ev / df.n_e / lg_e ** 2)),
        "pass": float(np.nanmean(1.0 / (df.n * df.e * (1 - df.e)))),
        "rush_eff": float(np.nanmean(df.rv / df.nr / (P.ypc_league + 6) ** 2)),
        "accuracy": float(np.nanmean(1.0 / (df.nt * lgc * (1 - lgc)))),
        "disruption": float(np.nanmean(1.0 / (df.nb * df.se.clip(0.02) * (1 - df.se.clip(0.02))))),
    }
    var = {k: float(max(res[k].var() - noise[k], 1e-4)) for k in LATENT}
    sd = np.sqrt([var[k] for k in LATENT])
    C = res[list(LATENT)].corr().values
    C = (1 - shrink) * C + shrink * np.eye(len(LATENT))
    Sig = C * np.outer(sd, sd)
    w, V = np.linalg.eigh(Sig)
    Sig = (V * np.clip(w, 1e-6, None)) @ V.T
    return {"names": list(LATENT), "Sigma": Sig.tolist(), "sd": dict(zip(LATENT, sd.tolist())),
            "raw_var": {k: float(res[k].var()) for k in LATENT}, "noise_var": noise,
            "corr_unshrunk": res[list(LATENT)].corr().round(3).values.tolist(), "n_team_games": int(len(res)),
            "shrink": shrink}

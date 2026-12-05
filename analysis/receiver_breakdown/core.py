"""Per-game receiver / TE breakdown, strictly walk-forward.

"Prior" = regular-season games with week < the game's week AND gameday < cutoff. Every rank, tier, rate and
league average below is computed from prior games only. Projection math is the frozen backtest math in
config.py (plain median -> tier x defense-rank factor). The call column is research only.
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from . import config as K
from engines.spatial import zones as SZ

ET = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
NOT_FREE = "not in free data / repo"
NULL_REASONS = {
    "route_tree_2026": "No 2026 play-level route data (nflverse participation_2026 not published; engines/sim_v7/ngs_route_matchups.py: "
                       "licensed NGS route stream not in repo). Player route tree comes from 2023-25 FTN participation (hist_* columns, "
                       "targeted routes only) and the 2026 target-location zones (zone_* columns).",
    "alignment_slot_rate": "No alignment data in the repo or free data for any season used here (participation has no receiver alignment; "
                           "Sharp slot/outside file is only on unmerged PR #143). Not derivable without leakage.",
    "coverage_play_level_2026": "Per-play 2026 man/zone and shell are not public. Defense side uses 2026 Sharp team tendencies (snapshot dated "
                                "before cutoff) and Sharp per-team-game man faced (Weeks 1-10 package); receiver side uses 2023-25 splits.",
}
TIER_DEFINITION = ("Volume index = mean of (target share / ref, rec yds per game / ref, offense snap share / ref) over the last <=6 prior "
                   "2026 games, each capped at 1.5x; refs WR 20% / 60 yds / 85%, TE 15% / 40 yds / 70%. A >= 1.00, B 0.60-1.00, C < 0.60.")
DEF_RANK_BASIS = ("Raw 2026 yards allowed per game to the position (WR or TE), prior games only, shrunk 4 pseudo-games toward the league "
                  "mean; rank 1 = allows the most. NOT opponent-adjusted (opponent-adjusted values exist only on unmerged PR #144).")
PRESSURE_LABEL = ("PROXY. QB card: pressure = QB hit or sack (nflverse pbp; no 2026 play-level was_pressure). Defense: PFR charted "
                  "pressures / pbp dropbacks (def_pressure_rate) and hit-or-sack rate (def_pressure_proxy_rate).")
ROW_CAVEAT = "research only, not a pick; FanDuel line beat this model in the Wk6-12 backtest; ranges overconfident; edge not proven"
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                         "september", "october", "november", "december"], 1)}


def norm_name(s) -> str:
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s.replace("'", " ").replace(".", " ").replace("-", " "))
    t = s.split()
    while t and t[-1] in ("jr", "sr", "ii", "iii", "iv", "v"):
        t = t[:-1]
    out = []
    for w in t:                      # "d j moore" -> "dj moore"
        if len(w) == 1 and out and len(out[-1]) <= 2 and out[-1].isalpha() and all(len(x) == 1 for x in out[-1]):
            out[-1] += w
        else:
            out.append(w)
    return " ".join(out)


def alt_key(n: str) -> str:
    """first initial + last name, used only as a fallback line match ("joshua palmer" ~ "josh palmer")."""
    t = n.split()
    return f"{t[0][0]} {t[-1]}" if len(t) >= 2 else n


def line_for(lines: dict, name: str):
    n = norm_name(name)
    if n in lines:
        return lines[n]
    cands = [v for k, v in lines.items() if alt_key(k) == alt_key(n)]
    return cands[0] if len(cands) == 1 else None


def r_(x, n=3):
    if x is None:
        return None
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return round(x, n) if math.isfinite(x) else None


def _rank(d: dict, desc=True) -> dict:
    items = [(k, v) for k, v in d.items() if v is not None and np.isfinite(v)]
    items.sort(key=lambda kv: (-kv[1] if desc else kv[1], kv[0]))
    return {k: i + 1 for i, (k, _) in enumerate(items)}


def parse_game_id(gid: str):
    m = re.fullmatch(r"(\d{4})_(\d{2})_([A-Z]{2,3})_([A-Z]{2,3})", gid)
    if not m:
        raise ValueError(f"bad game_id {gid!r}; expected like 2026_13_SF_NYG")
    return int(m.group(1)), int(m.group(2)), m.group(3), m.group(4)


# ----------------------------------------------------------------------------------------------- context
class Context:
    """All prior-only tables for one (season, week, cutoff)."""

    def __init__(self, src: dict, season: int, week: int, cutoff: date):
        self.src, self.season, self.week, self.cutoff = src, season, week, cutoff
        g = src["games"]
        g = g[(g.season == season) & (g.game_type == "REG")].copy()
        g["gd"] = pd.to_datetime(g.gameday).dt.date
        self.games = g
        prior = g[(g.week < week) & (g.gd < cutoff)]
        self.prior_ids = set(prior.game_id)
        self.prior_weeks_max = int(prior.week.max()) if len(prior) else None

        st = src["stats"]
        st = st[(st.season == season) & (st.season_type == "REG") & st.game_id.isin(self.prior_ids)].copy()
        st["norm"] = st.player_display_name.map(norm_name)
        sn = src.get("snaps")
        self.snaps = None
        if sn is not None:
            sn = sn[(sn.season == season) & (sn.game_type == "REG") & sn.game_id.isin(self.prior_ids)].copy()
            sn["norm"] = sn.player.map(norm_name)
            self.snaps = sn
            smap = sn.groupby(["norm", "team", "week"]).offense_pct.max().to_dict()
            st["snap_pct"] = [smap.get((n, t, int(w)), np.nan) for n, t, w in zip(st.norm, st.team, st.week)]
        else:
            st["snap_pct"] = np.nan
        self.stats = st
        self.by_pl = {pid: d.sort_values("week") for pid, d in st.groupby("player_id")}
        self.def_teams = sorted(set(g.home_team) | set(g.away_team))

        p = src["pbp"]
        p = p[(p.season_type == "REG") & p.game_id.isin(self.prior_ids)].copy()
        f = src.get("ftn")
        if f is not None:
            f = f[["nflverse_game_id", "nflverse_play_id", "is_play_action", "is_screen_pass", "n_blitzers"]].drop_duplicates(
                ["nflverse_game_id", "nflverse_play_id"])
            p = p.merge(f, left_on=["game_id", "play_id"], right_on=["nflverse_game_id", "nflverse_play_id"], how="left")
            p["ftn_charted"] = p.nflverse_play_id.notna()
        else:
            p["ftn_charted"] = False
            p["is_play_action"] = np.nan; p["is_screen_pass"] = np.nan; p["n_blitzers"] = np.nan
        self.pbp = p
        db = p[(p.qb_dropback == 1) & p.passer_player_id.notna()].copy()
        db["press"] = ((db.qb_hit == 1) | (db.sack == 1)).astype(int)
        db["att"] = ((db.pass_attempt == 1) & (db.sack != 1)).astype(int)
        self.db = db
        tg = p[(p.pass_attempt == 1) & (p.sack != 1) & p.receiver_player_id.notna()].copy()
        tg["yds"] = tg.receiving_yards.fillna(0)
        tg["zone"] = [SZ.ZONES[i] for i in SZ.zone_index(tg.pass_location.values, tg.air_yards.values)]
        self.tg = tg
        self._def_rank = {}
        hp = HERE / "history_route_coverage_2023_25.csv"
        self.hist = pd.read_csv(hp).set_index("gsis_id") if hp.is_file() else None
        self._build_defense()
        self._build_coverage()
        self._build_qb()
        self._build_pos_disp()

    # ---- defense tables
    def _build_defense(self):
        st, p = self.stats, self.pbp
        self.ya = {}
        for pos in ("WR", "TE"):
            s = st[st.position == pos].groupby(["opponent_team", "week"]).receiving_yards.sum()
            for (d, w), v in s.items():
                self.ya[(d, int(w), pos)] = float(v)
        self.played = {}
        for (d, w) in st.groupby(["opponent_team", "week"]).size().index:
            self.played.setdefault(d, set()).add(int(w))
        dbf = self.db.groupby("defteam").size().to_dict()
        self.def_db = dbf
        # PFR charted pressures per dropback faced (team level)
        self.press, self.press_rank = {}, {}
        pf = self.src.get("pfr_def")
        if pf is not None:
            pf = pf[(pf.season == self.season) & (pf.game_type == "REG") & pf.game_id.isin(self.prior_ids)]
            self.pfr = pf
            num = pf.groupby("team").def_pressures.sum().to_dict()
            self.press = {t: (num.get(t, 0) / dbf[t]) if dbf.get(t) else None for t in self.def_teams}
            self.press_rank = _rank(self.press)
        else:
            self.pfr = None
        prox = self.db.groupby("defteam").press.mean().to_dict()
        self.press_proxy = {t: prox.get(t) for t in self.def_teams}
        self.press_proxy_rank = _rank(self.press_proxy)
        ch = self.db[self.db.ftn_charted]
        bl = ch.assign(b=(ch.n_blitzers >= 1).astype(float)).groupby("defteam").b.mean().to_dict() if len(ch) else {}
        self.blitz = {t: bl.get(t) for t in self.def_teams}
        self.blitz_rank = _rank(self.blitz)
        # target zones allowed (engines/spatial/zones.py: L/M/R x depth band 0 behind LOS, 1 0-9, 2 10-19, 3 20+)
        z = self.tg[self.tg.zone != "UNK"]
        g = z.groupby(["defteam", "zone"]).yds.agg(["size", "sum"])
        self.zone_def_ypa = {}
        for (d, zn), v in g.iterrows():
            if v["size"] >= 5:
                self.zone_def_ypa.setdefault(d, {})[zn] = float(v["sum"] / v["size"])
        lg = z.groupby("zone").yds.agg(["size", "sum"])
        self.zone_lg_ypa = {zn: float(v["sum"] / v["size"]) for zn, v in lg.iterrows() if v["size"]}

    def def_rank(self, pos):
        if pos in self._def_rank:
            return self._def_rank[pos]
        vals, tot, ng = {}, 0.0, 0
        for d in self.def_teams:
            wk = [x for x in self.played.get(d, ()) if x < self.week]
            vals[d] = (sum(self.ya.get((d, x, pos), 0.0) for x in wk), len(wk))
            tot += vals[d][0]; ng += len(wk)
        lg = tot / ng if ng else float("nan")
        shr = {d: (s + K.PSEUDO_G * lg) / (g + K.PSEUDO_G) for d, (s, g) in vals.items()}
        order = sorted(self.def_teams, key=lambda d: (-shr[d], d))
        out = {d: dict(rank=i + 1, shr=shr[d], raw_pg=(vals[d][0] / vals[d][1] if vals[d][1] else None), g=vals[d][1], lg=lg)
               for i, d in enumerate(order)}
        self._def_rank[pos] = out
        return out

    # ---- coverage / shell
    def _build_coverage(self):
        snaps = []
        f = HERE / "coverage_snapshots.csv"
        if f.is_file():
            c = pd.read_csv(f)
            for sd, grp in c.groupby("source_date"):
                snaps.append((date.fromisoformat(sd), grp, f"{grp.source_file.iloc[0]} @ {grp.source_commit.iloc[0]}"))
        live = ROOT / "data" / "coverage" / "sharp_coverage_2026.csv"
        if live.is_file():
            c = pd.read_csv(live)
            try:
                mon, day = str(c.source_updated.iloc[0]).strip().lower().split()
                sd = date(int(c.season.iloc[0]), MONTHS[mon], int(day))
                snaps.append((sd, c, f"data/coverage/sharp_coverage_2026.csv (page 'Updated {c.source_updated.iloc[0]}', pulled {c.pulled_utc.iloc[0]})"))
            except Exception:  # noqa: BLE001
                pass
        ok = [s for s in snaps if s[0] < self.cutoff]
        self.shell = {}
        self.shell_src = None
        if ok:
            sd, c, label = max(ok, key=lambda s: s[0])
            c = c.copy(); c["team"] = c.team.replace({"LAR": "LA"})
            self.shell = {r.team: dict(man=r.man_pct, zone=r.zone_pct, mofc=r.mofc_pct, mofo=r.mofo_pct) for r in c.itertuples()}
            self.shell_src = f"{label}; source date {sd.isoformat()} < cutoff {self.cutoff.isoformat()}"
            self.mofc_med = float(np.nanmedian([v["mofc"] for v in self.shell.values()]))
            self.man_med_team = float(np.nanmedian([v["man"] for v in self.shell.values()]))
        self.shell_rank_mofc = _rank({t: v["mofc"] for t, v in self.shell.items()})
        self.shell_rank_man = _rank({t: v["man"] for t, v in self.shell.items()})
        # Sharp per-team-game man coverage faced (offense rows), Weeks 1-10 package
        tgp = ROOT / "data_packages" / "sharp_advanced_2026_w1_10" / "team_games.jsonl"
        self.sharp_game = {}
        if tgp.is_file():
            for line in tgp.read_text().splitlines():
                j = json.loads(line)
                gid = j["source_game_id"]
                if gid not in self.prior_ids:
                    continue
                m = j["metrics"]; team = "LA" if j["team"] == "LAR" else j["team"]
                opp = "LA" if j["opponent"] == "LAR" else j["opponent"]
                self.sharp_game[(team, int(j["week"]))] = dict(opp=opp, man=m.get("man"), cov=m.get("cov"), pa=m.get("pa"), db=m.get("db"),
                                                              shotgun=m.get("shotgun"), sg_n=m.get("sg_n"), prsr=m.get("prsr"), blitz=m.get("blitz"))

        rates = [v["man"] / v["cov"] for v in self.sharp_game.values() if v.get("cov")]
        self.game_man_med = float(np.median(rates)) if rates else None
        self.sharp_max_week = max((w for _, w in self.sharp_game), default=None)
        # walk-forward defense man rate = man faced by its opponents' offense rows vs this defense
        agg = {}
        for (team, w), v in self.sharp_game.items():
            if v.get("cov"):
                a = agg.setdefault(v["opp"], [0, 0, 0]); a[0] += v["man"] or 0; a[1] += v["cov"]; a[2] += 1
        self.def_man_wf = {d: (a[0] / a[1], a[2]) for d, a in agg.items() if a[1]}

    def lineup(self, team):
        """Defensive starters (CB/S/LB/DB) in the team's last prior game, from the official gamebook lineups."""
        g = self.games[self.games.game_id.isin(self.prior_ids) & ((self.games.home_team == team) | (self.games.away_team == team))]
        if g.empty:
            return None
        last = g.sort_values(["week"]).iloc[-1]
        p = ROOT / "data" / "gamebooks" / str(self.season) / f"wk{int(last.week):02d}" / last.game_id / "parsed" / "lineups.csv"
        if not p.is_file():
            return {"game_id": last.game_id, "players": None, "note": f"gamebook lineups missing ({p.relative_to(ROOT)})"}
        L = pd.read_csv(p)
        L = L[(L.team_abbr == team) & (L.unit == "defense") & L.position.isin(["CB", "S", "FS", "SS", "DB", "LB", "ILB", "OLB", "MLB", "NB"])]
        return {"game_id": last.game_id, "players": [f"{r.player} {r.position}" for r in L.itertuples()],
                "source": str(p.relative_to(ROOT)), "note": "starters only (gamebook); substitutions not listed"}

    # ---- QB
    def _build_qb(self):
        db = self.db
        rows = {}
        for (pid, name), d in db.groupby(["passer_player_id", "passer_player_name"]):
            rows[pid] = self._qb_line(d, name)
        self.qb = rows
        drop = {pid: v["epa_db_drop"] for pid, v in rows.items() if v["dropbacks"] >= K.QB_RANK_MIN_DB and v["epa_db_drop"] is not None}
        self.qb_drop_rank = _rank(drop, desc=False)   # 1 = smallest EPA drop under pressure
        self.qb_rank_pool = len(drop)

    @staticmethod
    def _qb_line(d, name):
        cl, pr = d[d.press == 0], d[d.press == 1]
        a_cl = d[(d.att == 1) & (d.qb_hit != 1)]; a_pr = d[(d.att == 1) & (d.qb_hit == 1)]
        ch = d[d.ftn_charted]
        bz, nb = ch[ch.n_blitzers >= 1], ch[ch.n_blitzers < 1]
        e = lambda x: r_(x.epa.mean()) if len(x) else None  # noqa: E731
        cmpr = lambda x: r_(x.complete_pass.mean()) if len(x) else None  # noqa: E731
        ypa = lambda x: r_(x.passing_yards.fillna(0).sum() / len(x), 2) if len(x) else None  # noqa: E731
        ec, ep = e(cl), e(pr)
        return dict(name=name, dropbacks=int(len(d)), pressured_db=int(len(pr)), pressure_rate=r_(d.press.mean()),
                    epa_db_clean=ec, epa_db_pressured=ep, epa_db_drop=(r_(ec - ep) if ec is not None and ep is not None else None),
                    cmp_clean=cmpr(a_cl), cmp_pressured=cmpr(a_pr), ypa_clean=ypa(a_cl), ypa_pressured=ypa(a_pr), n_att_pressured=int(len(a_pr)),
                    epa_db_blitzed=e(bz), epa_db_not_blitzed=e(nb), n_blitzed=int(len(bz)))

    def _build_pos_disp(self):
        self.disp = {}
        for pos in ("WR", "TE"):
            offs = []
            for pid, d in self.by_pl.items():
                if d.position.iloc[-1] != pos:
                    continue
                y = d.receiving_yards.values.astype(float)
                if len(y) >= K.MIN_FULL:
                    med = np.median(y)
                    offs.extend(((y - med) / (med + K.DISP_CONST)).tolist())
            self.disp[pos] = (float(np.percentile(offs, K.Q_LO)), float(np.percentile(offs, K.Q_HI))) if offs else (np.nan, np.nan)


# ----------------------------------------------------------------------------------------------- lines
def load_fd_lines(game_id: str, lines_csv: str | None = None, week: int | None = None):
    """Return ({norm_name: dict(line, over, under, alt=[(line, american)])}, source_note)."""
    out = {}
    if lines_csv:
        df = pd.read_csv(lines_csv)
        if week is not None and "week" in df:
            df = df[df.week == week]
        if "book" in df:
            df = df[df.book.str.lower() == "fanduel"]
        _, _, a, h = parse_game_id(game_id)
        df = df[df.team.isin([a, h])] if "team" in df else df
        for r in df.itertuples():
            out[norm_name(r.player)] = dict(line=float(r.rec_yds_line), team=getattr(r, "team", None), over=getattr(r, "rec_yds_over_price", None),
                                            under=getattr(r, "rec_yds_under_price", None), alt=[], pulled=getattr(r, "pulled_at_et", None))
        return out, f"{lines_csv} (FanDuel rows, week {week})"
    p = ROOT / "pregame" / "direct_lines" / f"{game_id}.json"
    if not p.is_file():
        return out, f"no FanDuel lines file ({p.relative_to(ROOT)} missing)"
    j = json.loads(p.read_text())
    for r in j.get("rows", []):
        if r.get("book") != "fanduel" or not r.get("player") or "Drive" in str(r.get("player")):
            continue
        k = norm_name(r["player"])
        if r.get("market") == "receiving_yards":
            e = out.setdefault(k, dict(line=None, over=None, under=None, alt=[], pulled=j.get("retrieved_utc")))
            e["line"] = float(r["line"])
            e["over" if r.get("side") == "Over" else "under"] = r.get("american")
        elif r.get("market") == "alt_receiving_yards" and r.get("side") == "Over":
            e = out.setdefault(k, dict(line=None, over=None, under=None, alt=[], pulled=j.get("retrieved_utc")))
            e["alt"].append((float(r["line"]), r.get("american")))
    return out, f"pregame/direct_lines/{game_id}.json retrieved_utc {j.get('retrieved_utc')}"


# ----------------------------------------------------------------------------------------------- rows
def _split(y_by_week: dict, weeks: list) -> tuple:
    v = [y_by_week[w] for w in weeks if w in y_by_week]
    return (r_(np.mean(v), 1) if v else None, len(v))


def build_game(game_id: str, cutoff: date, src: dict, lines_csv: str | None = None, ctx: Context | None = None, sim: dict | None = None):
    season, week, away, home = parse_game_id(game_id)
    ctx = ctx or Context(src, season, week, cutoff)
    g = ctx.games[ctx.games.game_id == game_id]
    if g.empty:
        raise SystemExit(f"{game_id} not in the schedule")
    lines, lines_note = load_fd_lines(game_id, lines_csv, week)
    inj = src.get("injuries")
    injmap = {}
    if inj is not None:
        i = inj[(inj.season == season) & (inj.week == week)]
        for r in i.itertuples():
            stt = r.report_status if isinstance(r.report_status, str) else None
            injmap[(norm_name(r.full_name), r.team)] = stt
            injmap[r.gsis_id] = stt
    pulled = datetime.now(ET).strftime("%Y-%m-%d %I:%M %p ET")
    gctx = _game_context(ctx, game_id, g.iloc[0], lines_note)
    rows = []
    for team, opp in ((away, home), (home, away)):
        tr = _team_rows(ctx, game_id, team, opp, lines, injmap, pulled)
        for r in tr:
            _finish_row(r, gctx, sim, lines_note)
        rows.extend(tr)
    meta = dict(schema="receiver-breakdown/1", game_id=game_id, cutoff=cutoff.isoformat(), season=season, week=week,
                prior_games=len(ctx.prior_ids), prior_weeks_max=ctx.prior_weeks_max, generated_et=pulled,
                label="RESEARCH ONLY - NOT A PICK", projection_ready=False, caveat=K.BACKTEST_CAVEAT,
                fd_lines_source=lines_note, shell_source=ctx.shell_src,
                sharp_game_level_source=(f"data_packages/sharp_advanced_2026_w1_10/team_games.jsonl (prior games through week {ctx.sharp_max_week})"
                                         if ctx.sharp_max_week else "none before cutoff"),
                null_reasons=NULL_REASONS, data_sources=src.get("_sources", {}), tier_definition=TIER_DEFINITION,
                def_rank_basis=DEF_RANK_BASIS, pressure_label=PRESSURE_LABEL, game_context=gctx,
                sim_source=(sim or {}).get("source"),
                frozen_params_from="analysis/receiver_breakdown/config.py (copied from run_tiered_backtest.py / run_defense_range_backtest.py)")
    return rows, meta


def _team_rows(ctx: Context, gid, team, opp, lines, injmap, pulled):
    st = ctx.stats
    tw = sorted(st[st.team == team].week.unique())
    recent = tw[-2:]
    cand = st[(st.team == team) & st.week.isin(recent) & st.position.isin(["WR", "TE"]) &
              ((st.targets.fillna(0) >= 1) | (st.snap_pct.fillna(0) >= 0.2))]
    pids = list(dict.fromkeys(cand.sort_values("targets", ascending=False).player_id))
    # add any FanDuel-lined WR/TE on this team not already in
    for pid, d in ctx.by_pl.items():
        if pid in pids or d.position.iloc[-1] in ("RB", "FB", "QB", "HB"):   # WR/TE, or a two-way player lined as a receiver
            continue
        ln = line_for(lines, d.player_display_name.iloc[-1])
        if ln is None:
            continue
        lt = ln.get("team")
        if lt == team or (lt is None and d.team.iloc[-1] == team):   # lines CSV carries the team, so traded players match
            pids.append(pid)
    qb = _qb_card(ctx, team, injmap)
    defenders = _defenders(ctx, opp, injmap)
    scheme = _team_scheme(ctx, team)
    out = []
    for pid in pids:
        out.append(_player_row(ctx, gid, team, opp, pid, lines, injmap, qb, defenders, scheme, pulled))
    out.sort(key=lambda r: -(r["proj_tiered_median"] or -1))
    return out


def _qb_card(ctx, team, injmap=None):
    d = ctx.db[ctx.db.posteam == team]
    if d.empty:
        return dict(qb_starter=None, qb_flag="no prior dropbacks")
    last_w = d.week.max()
    pid = d[d.week == last_w].groupby("passer_player_id").size().idxmax()
    q = dict(ctx.qb[pid])
    lead = d.groupby("passer_player_id").size().idxmax()
    alt = None
    if lead != pid:
        a = ctx.qb[lead]
        alt = f"{a['name']} ({a['dropbacks']} db, EPA/db clean {a['epa_db_clean']} vs pressured {a['epa_db_pressured']})"
    return dict(qb_starter=q["name"], qb_starter_id=pid, qb_injury_status=(injmap or {}).get(pid), qb_season_dropback_leader_if_different=alt, qb_basis=f"dropback leader in {team}'s last prior game (week {int(last_w)}); verify inactives",
                qb_dropbacks=q["dropbacks"], qb_pressure_rate_proxy=q["pressure_rate"], qb_epa_db_clean=q["epa_db_clean"],
                qb_epa_db_pressured=q["epa_db_pressured"], qb_epa_db_drop=q["epa_db_drop"],
                qb_cmp_clean=q["cmp_clean"], qb_cmp_pressured=q["cmp_pressured"], qb_ypa_clean=q["ypa_clean"], qb_ypa_pressured=q["ypa_pressured"],
                qb_n_att_pressured=q["n_att_pressured"], qb_epa_db_blitzed=q["epa_db_blitzed"], qb_epa_db_not_blitzed=q["epa_db_not_blitzed"],
                qb_n_blitzed=q["n_blitzed"], qb_pressure_drop_rank=ctx.qb_drop_rank.get(pid), qb_rank_pool=ctx.qb_rank_pool)


def _defenders(ctx, opp, injmap):
    pf = ctx.pfr
    if pf is None:
        return dict(list=None, note="PFR weekly defense file missing")
    d = pf[pf.team == opp]
    if d.empty:
        return dict(list=None, note="no prior PFR rows")
    agg = d.groupby(["pfr_player_id", "pfr_player_name"]).agg(g=("week", "nunique"), tgt=("def_targets", "sum"),
                                                             yds=("def_yards_allowed", "sum"), cmp=("def_completions_allowed", "sum")).reset_index()
    agg = agg[agg.tgt > 0].sort_values("tgt", ascending=False).head(K.N_DEFENDERS)
    sn = ctx.snaps
    lst = []
    for r in agg.itertuples():
        pos = snap_last = None
        if sn is not None:
            s = sn[(sn.pfr_player_id == r.pfr_player_id) & (sn.team == opp)].sort_values("week")
            if len(s):
                pos = s.position.iloc[-1]
                lw = sn[sn.team == opp].week.max()
                snap_last = r_(s[s.week == lw].defense_pct.max(), 2) if (s.week == lw).any() else None  # not on last game snap list
        lst.append(dict(player=r.pfr_player_name, pos=pos, games=int(r.g), targets=int(r.tgt), yds_per_tgt=r_(r.yds / r.tgt, 1),
                        cmp_pct=r_(r.cmp / r.tgt), last_game_def_snap_pct=snap_last,
                        injury_status=injmap.get((norm_name(r.pfr_player_name), opp))))
    return dict(list=lst, note="PFR targets-in-coverage leaders (prior games) + snap share in last prior game; not a verified assignment")


def _team_scheme(ctx, team):
    p = ctx.pbp[ctx.pbp.posteam == team]
    plays = p[(p.pass_attempt == 1) | (p.rush_attempt == 1) | (p.qb_dropback == 1)]
    dbk = p[(p.qb_dropback == 1) & p.ftn_charted]
    return dict(team_play_action_rate=r_(dbk.is_play_action.astype(float).mean()) if len(dbk) else None,
                team_shotgun_rate=r_(plays.shotgun.mean()) if len(plays) else None,
                team_pass_rate=r_((plays.qb_dropback == 1).mean()) if len(plays) else None,
                team_scheme_n_plays=int(len(plays)))


def _player_row(ctx, gid, team, opp, pid, lines, injmap, qb, defenders, scheme, pulled):
    d = ctx.by_pl[pid]
    name = d.player_display_name.iloc[-1]
    pos = d.position.iloc[-1]
    flags = []
    if pos not in ("WR", "TE"):
        flags.append(f"position_{pos}_treated_as_WR (has a FanDuel receiving line)")
        pos = "WR"
    row = dict(game_id=gid, cutoff=ctx.cutoff.isoformat(), team=team, opponent=opp, player=name, player_id=pid, position=pos,
               injury_status=injmap.get(pid) or injmap.get((norm_name(name), team)))
    if row["injury_status"]:
        flags.append(f"injury:{row['injury_status']}")
    pr6 = d.tail(K.WINDOW)
    refts, refy, refs = K.REFS[pos]
    ts = float(pr6.target_share.mean()) if pr6.target_share.notna().any() else np.nan
    ypg = float(pr6.receiving_yards.mean())
    sn = float(pr6.snap_pct.mean()) if pr6.snap_pct.notna().any() else np.nan
    comps = []
    if np.isfinite(ts):
        comps.append(min(ts / refts, K.COMP_CAP))
    comps.append(min(ypg / refy, K.COMP_CAP))
    if np.isfinite(sn):
        comps.append(min(sn / refs, K.COMP_CAP))
    else:
        flags.append("snap_share_unmatched")
    idx = float(np.mean(comps))
    tier = "A" if idx >= K.TIER_A_MIN else ("B" if idx >= K.TIER_B_MIN else "C")
    row.update(tier=tier, tier_volume_index=r_(idx), tier_target_share=r_(ts), tier_yds_pg=r_(ypg, 1), tier_snap_share=r_(sn),
               tier_n_games=int(len(pr6)), n_prior_games=int(len(d)))

    # ---- defense matchup
    dr = ctx.def_rank(pos)[opp]
    nteams = len(ctx.def_teams)
    rank = dr["rank"]
    gap = 1 - 2 * (rank - 1) / (nteams - 1)
    dtier = "Weak" if rank <= K.N_WEAK else ("Strong" if rank > nteams - K.N_STRONG else "Mid")
    sh = ctx.shell.get(opp, {})
    dm = ctx.def_man_wf.get(opp)
    row.update(def_yds_allowed_pg_to_pos=r_(dr["raw_pg"], 1), def_yds_allowed_pg_shrunk=r_(dr["shr"], 1), def_yds_allowed_rank=rank,
               def_rank_note="1 = allows the most yards to this position (prior games, shrunk 4 pseudo-games)", def_tier=dtier, def_games=dr["g"],
               def_pressure_rate=r_(ctx.press.get(opp)), def_pressure_rank=ctx.press_rank.get(opp),
               def_pressure_proxy_rate=r_(ctx.press_proxy.get(opp)), def_pressure_proxy_rank=ctx.press_proxy_rank.get(opp),
               def_blitz_rate=r_(ctx.blitz.get(opp)), def_blitz_rank=ctx.blitz_rank.get(opp),
               def_man_pct=sh.get("man"), def_zone_pct=sh.get("zone"), def_man_rank=ctx.shell_rank_man.get(opp),
               def_one_high_pct=sh.get("mofc"), def_two_high_pct=sh.get("mofo"), def_one_high_rank=ctx.shell_rank_mofc.get(opp),
               def_man_rate_wf_game_level=r_(dm[0]) if dm else None, def_man_rate_wf_n_games=dm[1] if dm else None)
    if not sh:
        flags.append("no_shell_snapshot_before_cutoff" if ctx.shell_src is None else "team_missing_from_shell_snapshot")
    row["defenders_primary"] = defenders["list"]
    row["defenders_note"] = defenders["note"]

    # ---- strengths / weaknesses vs defense types (descriptive; prior games)
    y = {int(r.week): float(r.receiving_yards) for r in d.itertuples()}
    oppw = {int(r.week): r.opponent_team for r in d.itertuples()}
    teamw = {int(r.week): r.team for r in d.itertuples()}
    allm = r_(np.mean(list(y.values())), 1)
    n_top = K.SPLIT_TOP_N

    def by_rank(rk: dict, top=True):
        if not rk:
            return []
        n = len(rk)
        sel = {t for t, v in rk.items() if (v <= n_top if top else v > n - n_top)}
        return [w for w, o in oppw.items() if o in sel]
    sp = {}
    yr = {t: v["rank"] for t, v in ctx.def_rank(pos).items()}
    sp["vs_weak_yds_def"] = _split(y, by_rank(yr, True))
    sp["vs_strong_yds_def"] = _split(y, by_rank(yr, False))
    sp["vs_pressure_heavy"] = _split(y, by_rank(ctx.press_rank, True))
    sp["vs_pressure_light"] = _split(y, by_rank(ctx.press_rank, False))
    sp["vs_blitz_heavy"] = _split(y, by_rank(ctx.blitz_rank, True))
    sp["vs_blitz_light"] = _split(y, by_rank(ctx.blitz_rank, False))
    if ctx.shell:
        one = [w for w, o in oppw.items() if o in ctx.shell and ctx.shell[o]["mofc"] >= ctx.mofc_med]
        two = [w for w, o in oppw.items() if o in ctx.shell and ctx.shell[o]["mofc"] < ctx.mofc_med]
        sp["vs_one_high_lean_def"] = _split(y, one)
        sp["vs_two_high_lean_def"] = _split(y, two)
        mz = [w for w, o in oppw.items() if o in ctx.shell and ctx.shell[o]["man"] >= ctx.man_med_team]
        zz = [w for w, o in oppw.items() if o in ctx.shell and ctx.shell[o]["man"] < ctx.man_med_team]
        sp["vs_man_lean_def"] = _split(y, mz)
        sp["vs_zone_lean_def"] = _split(y, zz)
    else:
        for k in ("vs_one_high_lean_def", "vs_two_high_lean_def", "vs_man_lean_def", "vs_zone_lean_def"):
            sp[k] = (None, 0)
    if ctx.game_man_med is not None:
        hm, lm = [], []
        for w in y:
            v = ctx.sharp_game.get((teamw[w], w))
            if v and v.get("cov"):
                (hm if v["man"] / v["cov"] >= ctx.game_man_med else lm).append(w)
        sp["in_high_man_games"] = _split(y, hm)
        sp["in_low_man_games"] = _split(y, lm)
    else:
        sp["in_high_man_games"] = sp["in_low_man_games"] = (None, 0)
    strengths, weaknesses = [], []
    for k, (m, n) in sp.items():
        row[f"split_{k}_ypg"] = m
        row[f"split_{k}_n"] = n
        if m is not None and allm and n >= K.SPLIT_MIN_N:
            rel = (m - allm) / max(allm, 1.0)
            if rel >= K.STRENGTH_DELTA:
                strengths.append(f"{k} {m:.0f} ypg (n={n})")
            elif rel <= -K.STRENGTH_DELTA:
                weaknesses.append(f"{k} {m:.0f} ypg (n={n})")
    row["split_all_ypg"] = allm
    row["strengths_vs_def_types"] = "; ".join(strengths) or None
    row["weaknesses_vs_def_types"] = "; ".join(weaknesses) or None

    # ---- scheme / usage
    t = ctx.tg[ctx.tg.receiver_player_id == pid]
    row.update(scheme)
    row.update(player_targets_prior=int(len(t)),
               player_adot=r_(t.air_yards.mean(), 1) if t.air_yards.notna().any() else None,
               player_deep_target_share=r_((t.air_yards >= 20).mean()) if t.air_yards.notna().any() else None,
               player_behind_los_share=r_((t.air_yards < 0).mean()) if t.air_yards.notna().any() else None)
    tc = t[t.ftn_charted]
    row["player_play_action_target_share"] = r_(tc.is_play_action.astype(float).mean()) if len(tc) else None
    row["player_screen_target_share"] = r_(tc.is_screen_pass.astype(float).mean()) if len(tc) else None
    team_pa = ctx.tg[(ctx.tg.posteam == team) & ctx.tg.ftn_charted & (ctx.tg.is_play_action == 1)]
    row["player_share_of_team_pa_targets"] = r_((team_pa.receiver_player_id == pid).mean()) if len(team_pa) else None

    # ---- target location (engines/spatial/zones.py taxonomy) vs where the defense allows catches (2026, prior games)
    z = ctx.tg[(ctx.tg.receiver_player_id == pid) & (ctx.tg.zone != "UNK")]
    row.update(zone_player_tgt_share=None, zone_def_ypa_vs_league=None, zone_fit_index=None, zone_n_targets=int(len(z)), zone_note=None)
    if len(z):
        zsh = z.zone.value_counts(normalize=True)
        dz = ctx.zone_def_ypa.get(opp, {})
        fit, used, ratios = 0.0, 0.0, {}
        for zn, share in zsh.items():
            dv, lv = dz.get(zn), ctx.zone_lg_ypa.get(zn)
            if dv is not None and lv:
                ratios[zn] = round(dv / lv, 2)
                fit += share * dv / lv; used += share
        row["zone_player_tgt_share"] = {k: round(float(v), 3) for k, v in zsh.items()}
        row["zone_def_ypa_vs_league"] = ratios
        row["zone_fit_index"] = r_(fit / used) if used else None
        top = zsh.index[:2]
        row["zone_note"] = "; ".join(
            f"{zn} {zsh[zn]:.0%} of tgts, {opp} allows {dz[zn]:.1f} YPA vs lg {ctx.zone_lg_ypa[zn]:.1f}" if zn in dz else f"{zn} {zsh[zn]:.0%} of tgts, {opp} n/a"
            for zn in top)
    # NGS (prior weeks)
    ng = ctx.src.get("ngs_rec")
    sep = cush = None
    if ng is not None:
        n = ng[(ng.season == ctx.season) & (ng.week > 0) & (ng.week < ctx.week) & (ng.player_gsis_id == pid)]
        if "season_type" in n:
            n = n[n.season_type == "REG"]
        if len(n):
            sep, cush = r_(n.avg_separation.mean(), 2), r_(n.avg_cushion.mean(), 2)
    row.update(ngs_avg_separation=sep, ngs_avg_cushion=cush)
    # ---- 2023-25 history: targeted route tree + man/zone and one-high/two-high splits (receiver side)
    h = ctx.hist.loc[pid] if ctx.hist is not None and pid in ctx.hist.index else None
    hcols = ["seasons", "n_targets", "n_routes_charted", "route_tree_targeted", "ypt_all",
             "n_tgt_vs_man", "ypt_vs_man", "tgt_share_vs_man", "n_tgt_vs_zone", "ypt_vs_zone", "tgt_share_vs_zone",
             "n_tgt_vs_one_high", "ypt_vs_one_high", "tgt_share_vs_one_high", "n_tgt_vs_two_high", "ypt_vs_two_high", "tgt_share_vs_two_high",
             "man_edge_ypt", "one_high_edge_ypt"]
    for c in hcols:
        v = None if h is None else h[c]
        row[f"hist_{c}"] = (None if v is None or (isinstance(v, float) and not np.isfinite(v)) else (v.item() if hasattr(v, "item") else v))
    row["hist_source"] = ("2023-25 FTN participation via nflverse (route/defense_man_zone_type/defense_coverage_type) joined to pbp; "
                          "analysis/receiver_breakdown/history_route_coverage_2023_25.csv") if h is not None else "no 2023-25 charted targets (rookie or no history)"
    if h is None:
        flags.append("no_2023_25_route_coverage_history")
    # coverage fit (same formula as draft PR #211 features.py:coverage_fit): edges x opponent 2026 deviation from league
    if h is not None and sh and ctx.shell and np.isfinite(h["man_edge_ypt"]) and np.isfinite(h["one_high_edge_ypt"]):
        lg_man = float(np.nanmean([v["man"] for v in ctx.shell.values()])); lg_mofc = float(np.nanmean([v["mofc"] for v in ctx.shell.values()]))
        row["coverage_fit_ypt"] = r_(h["man_edge_ypt"] * (sh["man"] - lg_man) / 100 + h["one_high_edge_ypt"] * (sh["mofc"] - lg_mofc) / 100)
    else:
        row["coverage_fit_ypt"] = None
    row["coverage_fit_note"] = "yds/target, + = opponent's 2026 coverage mix suits his 2023-25 splits (descriptive; not applied to projection)"
    row["opp_defenders_on_field_last_game"] = ctx.lineup(opp)
    row.update(route_tree_2026=None, route_tree_2026_null_reason=NULL_REASONS["route_tree_2026"],
               alignment_slot_rate=None, alignment_null_reason=NULL_REASONS["alignment_slot_rate"],
               coverage_play_level_2026=None, coverage_play_level_2026_null_reason=NULL_REASONS["coverage_play_level_2026"])
    # current QB vs the QB who threw his sample targets
    cur = qb.get("qb_starter_id")
    if cur and len(t):
        share = float((t.passer_player_id == cur).mean())
        row["targets_from_current_qb_share"] = r_(share)
        if share < 0.7:
            flags.append(f"sample_qb_mismatch:{share:.0%}_of_targets_from_{qb.get('qb_starter')}")
    else:
        row["targets_from_current_qb_share"] = None
    if qb.get("qb_injury_status"):
        flags.append(f"qb_injury:{qb['qb_injury_status']}")
    row.update(qb)

    # ---- projection (frozen backtest math)
    proj = dict(proj_plain_median=None, proj_tier_factor=None, proj_tiered_median=None, range_lo=None, range_hi=None,
                range_lo_widened=None, range_hi_widened=None, range_basis=None)
    if len(d) >= K.MIN_PRIOR:
        yv = d.receiving_yards.values.astype(float)
        med = float(np.median(yv))
        emp_lo, emp_hi = np.percentile(yv, [K.Q_LO, K.Q_HI])
        lo_off, hi_off = ctx.disp.get(pos, (np.nan, np.nan))
        if len(yv) >= K.MIN_FULL or not np.isfinite(lo_off):
            lo, hi, basis = emp_lo, emp_hi, "empirical P20-P80"
        else:
            wgt = len(yv) / K.MIN_FULL
            lo = wgt * emp_lo + (1 - wgt) * (med + lo_off * (med + K.DISP_CONST))
            hi = wgt * emp_hi + (1 - wgt) * (med + hi_off * (med + K.DISP_CONST))
            basis = f"blend n/{K.MIN_FULL} with {pos} dispersion"
            flags.append("range_blended_small_n")
        lo = max(lo, 0.0); hi = max(hi, lo)
        coef = K.COEF_UP[tier] if gap > 0 else K.COEF_DN[tier]
        fac = float(np.clip(1 + coef * gap, *K.FCAP))
        p = med * fac; lt, ht = lo * fac, hi * fac
        proj.update(_proj_tier_raw=p, proj_plain_median=r_(med, 1), proj_tier_factor=r_(fac, 3), proj_tiered_median=r_(p, 1), range_lo=r_(lt, 1), range_hi=r_(ht, 1),
                    range_lo_widened=r_(max(p - K.WIDEN * (p - lt), 0.0), 1), range_hi_widened=r_(p + K.WIDEN * (ht - p), 1), range_basis=basis)
    else:
        flags.append(f"n_prior<{K.MIN_PRIOR}_no_projection")
    row.update({k: v for k, v in proj.items() if k != "_proj_tier_raw"})

    # ---- line + call
    ln = line_for(lines, name)
    if d.team.iloc[-1] != team:
        flags.append(f"team_changed:last_prior_team_{d.team.iloc[-1]}")
    fd = ln.get("line") if ln else None
    row.update(fd_line=fd, fd_over_price=ln.get("over") if ln else None, fd_under_price=ln.get("under") if ln else None,
               fd_pulled=ln.get("pulled") if ln else None)
    if fd is None:
        flags.append("no_fd_yards_line")
    pt = proj.pop("_proj_tier_raw", None)
    if fd is not None and pt is not None:
        gp = pt - fd                 # unrounded, as in the backtest
        call = "higher_alt" if gp >= K.GAP_YDS else ("lower_alt" if gp <= -K.GAP_YDS else "agree")
        row.update(gap_vs_line=r_(gp, 1), call_research_only=call)
        alt = sorted(a for a in (ln.get("alt") or []) if a[0] >= fd + K.GAP_YDS)
        row["fd_alt_rung_line"], row["fd_alt_rung_price"] = (alt[0] if alt else (None, None)) if call == "higher_alt" else (None, None)
    else:
        row.update(gap_vs_line=None, call_research_only=None, fd_alt_rung_line=None, fd_alt_rung_price=None)
    row["call_label"] = "research_only_not_a_pick"
    row["data_flags"] = flags
    row["sources"] = "nflverse stats_player_week/pbp/snap_counts/ftn_charting/pfr_advstats_def/injuries/ngs_receiving (prior games); " \
                     "Sharp shell snapshot + Sharp team-game man (repo); FanDuel lines from pregame/direct_lines"
    row["pulled_at_et"] = pulled
    return row


# ----------------------------------------------------------------------------------------------- game context + finishing
def _game_context(ctx, game_id, g, lines_note):
    out = {"weather_flags": None, "weather_source": None, "spread_line_home": None, "spread_source": None, "stale": []}
    pk = ROOT / "pregame" / "packets" / game_id / "packet.json"
    if pk.is_file():
        try:
            w = json.loads(pk.read_text()).get("weather") or {}
            out["weather_flags"] = w.get("flags")
            out["weather_source"] = f"pregame/packets/{game_id}/packet.json weather ({w.get('source')}, retrieved {w.get('retrieved_utc')})"
        except Exception:  # noqa: BLE001
            pass
    if "spread_line" in g and pd.notna(g.get("spread_line")):
        out["spread_line_home"] = float(g["spread_line"])
        out["spread_source"] = "nflverse schedule spread_line (home favored by, + = home favorite)"
    if ctx.prior_weeks_max is not None and ctx.prior_weeks_max < ctx.week - 1:
        out["stale"].append(f"latest prior week {ctx.prior_weeks_max} < week {ctx.week - 1}")
    m = re.search(r"retrieved_utc (\S+)", lines_note or "")
    if m:
        try:
            ru = datetime.fromisoformat(m.group(1))
            kick = datetime.fromisoformat(f"{g['gameday']}T{g.get('gametime') or '13:00'}").replace(tzinfo=ET)
            hrs = (kick - ru).total_seconds() / 3600
            out["fd_lines_hours_before_kickoff"] = round(hrs, 1)
            if hrs > 36:
                out["stale"].append(f"FanDuel lines pulled {hrs:.0f}h before kickoff")
        except Exception:  # noqa: BLE001
            pass
    return out


def _norm_cdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _finish_row(row, gctx, sim, lines_note):
    flags = row["data_flags"]
    if gctx.get("weather_flags"):
        flags.append("weather:" + ",".join(map(str, gctx["weather_flags"])))
    sp = gctx.get("spread_line_home")
    _, _, _, home = parse_game_id(row["game_id"])
    if sp is not None:
        team_fav = sp if row["team"] == home else -sp
        row["team_spread_fav_by"] = team_fav
        if team_fav < 0:
            flags.append(f"underdog:{-team_fav:+.1f}")
    else:
        row["team_spread_fav_by"] = None
    for st in gctx.get("stale", []):
        flags.append("stale:" + st)
    row["fd_line_source"] = lines_note if row.get("fd_line") is not None else None
    # distribution: sim draws when the caller passes a sim_v7 doc, else the widened range as a normal (labelled approximation)
    L = row.get("fd_line")
    s = (sim or {}).get("by_player", {}).get(row["player_id"])
    row.update(dist_p10=None, dist_p50=None, dist_p90=None, p_over_line=None, p_over_line_plus10=None, p_over_line_plus20=None,
               p_over_line_plus30=None, dist_source=None)
    if s:
        d = s.get("distribution") or {}
        row.update(dist_p10=d.get("p10"), dist_p50=d.get("median"), dist_p90=d.get("p90"),
                   dist_source=f"sim_v7 unconditional {s.get('method')} draws ({s.get('trial_count')} trials, {s.get('calibration_status')})")
        lp = {float(x.get("line")): x for x in (s.get("line_probabilities") or []) if x.get("line") is not None}
        if L is not None:
            for k, col in ((0, "p_over_line"), (10, "p_over_line_plus10"), (20, "p_over_line_plus20"), (30, "p_over_line_plus30")):
                x = lp.get(float(L + k))
                if x:
                    row[col] = r_(x.get("p_over") or x.get("over"))
        if L is not None and row["p_over_line"] is None:
            flags.append("sim_has_no_draw_probabilities_at_these_lines")
    elif row.get("proj_tiered_median") is not None and row.get("range_hi_widened") is not None:
        mu = row["proj_tiered_median"]
        sig = max((row["range_hi_widened"] - row["range_lo_widened"]) / (2 * 0.8416212335729143), 3.0)
        row.update(dist_p10=r_(max(mu - 1.2815515655446004 * sig, 0.0), 1), dist_p50=mu, dist_p90=r_(mu + 1.2815515655446004 * sig, 1),
                   dist_source="APPROX: normal fitted so the 1.5x-widened range is the middle 60% (no sim draws passed). "
                               "Backtest: unwidened range probabilities scored worse than the base rate (Brier).")
        if L is not None:
            for k, col in ((0, "p_over_line"), (10, "p_over_line_plus10"), (20, "p_over_line_plus20"), (30, "p_over_line_plus30")):
                row[col] = r_(1 - _norm_cdf((L + k - mu) / sig))
    row.update(tier_definition=TIER_DEFINITION, def_rank_basis=DEF_RANK_BASIS, pressure_label=PRESSURE_LABEL, caveat=ROW_CAVEAT)

"""Out-of-sample re-grade of the locked receiver layers on final 2026 games (Rico t1249u). Research only.

Rules are exactly those of PREREGISTRATION.md (commit d7983ea4) and the frozen layer code in run.py / features.py
(PR #216): no refits, no tweaks. Only games whose nflverse score is posted ("final") and whose stats are published are graded.
FanDuel lines must have been captured before kickoff (latest version of pregame/direct_lines/<game>.json in git history
with retrieved_utc < kickoff); a game without one is reported as MISSING, never substituted.

Re-run (after MNF Week 13, and each week after; always re-grades every final game in the range, cumulative):

    git fetch origin && python -m analysis.receiver_layers.regrade_oos --weeks 13 99

Outputs go to analysis/receiver_layers/oos/<YYYY-MM-DD_HHMM>ET_weeks<lo>-<hi>/ (rows.csv, grades.csv, lines_used.csv,
games.csv, meta.json, SUMMARY.md). Free downloads only (nflverse); no paid calls. Use --selftest to check that the frozen
tier code here reproduces the 817 backtest rows.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import unicodedata
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from . import features as F
from . import ngs_pull
from . import run as R

ET = ZoneInfo("America/New_York")
HERE = Path(__file__).resolve().parent
NVREL = "https://github.com/nflverse/nflverse-data/releases/download"
NV_FILES = {"games.csv": "schedules/games.csv", "stats_player_week_2026.csv": "stats_player/stats_player_week_2026.csv",
            "snap_counts_2026.csv": "snap_counts/snap_counts_2026.csv", "play_by_play_2026.csv.gz": "pbp/play_by_play_2026.csv.gz",
            "injuries_2026.csv": "injuries/injuries_2026.csv"}

# ---- frozen constants (run_tiered_backtest.py / run_defense_range_backtest.py; same values as analysis/receiver_breakdown/config.py)
WINDOW, MIN_PRIOR, MIN_FULL = 6, 2, 5
REFS = {"WR": (0.20, 60.0, 0.85), "TE": (0.15, 40.0, 0.70)}
COMP_CAP, TIER_A_MIN, TIER_B_MIN, PSEUDO_G = 1.5, 1.00, 0.60, 4
COEF_UP = {"A": 0.20, "B": 0.10, "C": 0.05}
COEF_DN = {"A": 0.10, "B": 0.05, "C": 0.00}
FCAP = (0.85, 1.20)
Q_LO, Q_HI, DISP_CONST = 20, 80, 10.0


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s.replace("'", " ").replace(".", " ").replace("-", " "))
    t = s.split()
    while t and t[-1] in ("jr", "sr", "ii", "iii", "iv", "v"):
        t = t[:-1]
    return " ".join(t)


# ----------------------------------------------------------------------------------------------- data refresh
def refresh_nflverse(dest: Path) -> dict:
    dest.mkdir(parents=True, exist_ok=True)
    man = {}
    for fn, rel in NV_FILES.items():
        req = urllib.request.Request(f"{NVREL}/{rel}", headers={"User-Agent": "receiver-layers-oos/1 (research)"})
        raw = urllib.request.urlopen(req, timeout=180).read()
        (dest / fn).write_bytes(raw)
        man[fn] = {"url": f"{NVREL}/{rel}", "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
                   "pulled_at_et": datetime.now(ET).strftime("%Y-%m-%d %I:%M %p ET")}
    return man


# ----------------------------------------------------------------------------------------------- git-history pregame captures
def git(*a, cwd=None):
    return subprocess.run(["git", *a], cwd=cwd or F.ROOT, capture_output=True, text=True, check=False).stdout


def pre_kick_versions(ref, rel_path, kick_utc, kind):
    """Latest version of rel_path in git history of `ref` captured before kickoff (kind: lines|packet). -> (json, sha, ts) or None."""
    for sha in git("log", "--format=%H", ref, "--", rel_path).split():
        txt = git("show", f"{sha}:{rel_path}")
        try:
            j = json.loads(txt)
        except Exception:  # noqa: BLE001
            continue
        ts = j.get("retrieved_utc") if kind == "lines" else (j.get("weather") or {}).get("retrieved_utc")
        if ts and pd.Timestamp(ts) < kick_utc:
            return j, sha, ts
    return None


# ----------------------------------------------------------------------------------------------- frozen tier (re-implementation of run_tiered_backtest.py math)
class Frozen:
    def __init__(self, stats, snaps_by_gsis):
        self.stats = stats.copy()
        self.stats["snap_pct"] = [snaps_by_gsis.get((p, int(w)), np.nan) for p, w in zip(stats.player_id, stats.week)]
        self.by_pl = {pid: d.sort_values("week") for pid, d in self.stats.groupby("player_id")}
        self.def_teams = sorted(self.stats.team.unique())
        self.ya = {}
        for pos in ("WR", "TE"):
            s = self.stats[self.stats.position == pos].groupby(["opponent_team", "week"]).receiving_yards.sum()
            for (d, w), v in s.items():
                self.ya[(d, int(w), pos)] = float(v)
        self.played = {}
        for (d, w) in self.stats.groupby(["opponent_team", "week"]).size().index:
            self.played.setdefault(d, set()).add(int(w))
        self._rank, self._disp = {}, {}

    def def_rank(self, w, pos):
        if (w, pos) in self._rank:
            return self._rank[(w, pos)]
        vals, tot, ng = {}, 0.0, 0
        for d in self.def_teams:
            wk = [x for x in self.played.get(d, ()) if x < w]
            vals[d] = (sum(self.ya.get((d, x, pos), 0.0) for x in wk), len(wk))
            tot += vals[d][0]
            ng += len(wk)
        lg = tot / ng
        shr = {d: (s + PSEUDO_G * lg) / (g + PSEUDO_G) for d, (s, g) in vals.items()}
        order = sorted(self.def_teams, key=lambda d: (-shr[d], d))
        out = {d: dict(rank=i + 1, shr=shr[d], raw_pg=(vals[d][0] / vals[d][1] if vals[d][1] else np.nan), g=vals[d][1])
               for i, d in enumerate(order)}
        self._rank[(w, pos)] = out
        return out

    def pos_disp(self, pos, w):
        if (pos, w) in self._disp:
            return self._disp[(pos, w)]
        offs = []
        for pid, d in self.by_pl.items():
            if d.position.iloc[-1] != pos:
                continue
            y = d[d.week < w].receiving_yards.values.astype(float)
            if len(y) >= MIN_FULL:
                med = np.median(y)
                offs.extend(((y - med) / (med + DISP_CONST)).tolist())
        res = (float(np.percentile(offs, Q_LO)), float(np.percentile(offs, Q_HI))) if offs else (np.nan, np.nan)
        self._disp[(pos, w)] = res
        return res

    def row(self, pid, w, opponent, pos_hint):
        d = self.by_pl.get(pid)
        if d is None:
            return None
        pr_all = d[d.week < w]
        if len(pr_all) < MIN_PRIOR:
            return {"n_prior": len(pr_all)}
        pos = pr_all.position.iloc[-1] if pr_all.position.iloc[-1] in ("WR", "TE") else pos_hint
        pr = pr_all.tail(WINDOW)
        refts, refy, refs = REFS[pos]
        ts, ypg = float(pr.target_share.mean()), float(pr.receiving_yards.mean())
        sn = float(pr.snap_pct.mean()) if pr.snap_pct.notna().any() else np.nan
        comps = [min(ts / refts, COMP_CAP), min(ypg / refy, COMP_CAP)]
        if np.isfinite(sn):
            comps.append(min(sn / refs, COMP_CAP))
        idx = float(np.mean(comps))
        tier = "A" if idx >= TIER_A_MIN else ("B" if idx >= TIER_B_MIN else "C")
        dr = self.def_rank(w, pos)[opponent]
        gap = 1 - 2 * (dr["rank"] - 1) / (len(self.def_teams) - 1)
        fac = float(np.clip(1 + (COEF_UP[tier] if gap > 0 else COEF_DN[tier]) * gap, *FCAP))
        med = float(np.median(pr_all.receiving_yards.values.astype(float)))
        return dict(n_prior=len(pr_all), position=pos, feat_tgt_share=ts, feat_ypg=ypg, feat_snap_pct=sn, feat_n_games_used=len(pr),
                    tier_idx=idx, tier=tier, def_rank_pos=dr["rank"], adj_factor=fac, proj_median=med, proj_tier=med * fac,
                    snap_components_used=len(comps))


def snaps_map(nv: Path):
    sn = pd.read_csv(nv / "snap_counts_2026.csv")
    sn = sn[sn.game_type == "REG"]
    ro = pd.read_parquet(F.ROOT / "data/historical/nflverse/roster_weekly_2026.parquet", columns=["pfr_id", "gsis_id"]).dropna()
    mp = ro.drop_duplicates("pfr_id")
    fx = F.ROOT / "fixtures/players.parquet"
    if fx.exists():   # fallback id map for players newer than the roster file
        pl = pd.read_parquet(fx, columns=["pfr_id", "gsis_id"]).dropna()
        mp = pd.concat([mp, pl[~pl.pfr_id.isin(mp.pfr_id)]]).drop_duplicates("pfr_id")
    sn = sn.merge(mp, left_on="pfr_player_id", right_on="pfr_id", how="left").dropna(subset=["gsis_id"])
    return sn.groupby(["gsis_id", "week"]).offense_pct.max().to_dict(), int(sn.pfr_player_id.nunique())


# ----------------------------------------------------------------------------------------------- selftest
def selftest():
    st, g = F.stats(), F.games()
    sm, _ = snaps_map(F.NV)
    fz = Frozen(st, sm)
    t = pd.read_csv(F.BOX / "tiered_rows.csv")
    got = []
    for r in t.itertuples():
        x = fz.row(r.player_id, int(r.week), r.opponent, r.position)
        got.append(x.get("proj_tier") if x else np.nan)
    t["mine"] = got
    d = (t.mine - t.proj_tier).abs()
    out = {"n": len(t), "exact(<1e-6)": int((d < 1e-6).sum()), "within 0.5 yd": int((d < 0.5).sum()), "missing": int(t.mine.isna().sum()),
           "tier_agree": None, "max_abs_diff": float(d.max())}
    print(json.dumps(out, indent=1))
    return out


# ----------------------------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weeks", nargs=2, type=int, default=[13, 99], metavar=("LO", "HI"))
    ap.add_argument("--git-ref", default="origin/main", help="ref whose history holds the pregame captures")
    ap.add_argument("--out-root", default=str(HERE / "oos"))
    ap.add_argument("--cache-root", default="/workspace/rcv-oos-cache")
    ap.add_argument("--no-refresh", action="store_true", help="reuse newest cache dir (debug only; final-game detection may be stale)")
    ap.add_argument("--no-ngs-pull", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    lo, hi = a.weeks
    now = datetime.now(ET)
    stamp = f"{now:%Y-%m-%d_%H%M}ET"
    git("fetch", "-q", "origin")
    cache = Path(a.cache_root) / stamp
    if a.no_refresh:
        cache = sorted(Path(a.cache_root).glob("20*ET"))[-1]
        nv_manifest = json.loads((cache / "manifest.json").read_text())
    else:
        nv_manifest = refresh_nflverse(cache / "nflverse")
        (cache / "manifest.json").write_text(json.dumps(nv_manifest, indent=1))
    F.NV = cache / "nflverse" if (cache / "nflverse").exists() else cache
    ngs_info = {}
    if not a.no_ngs_pull:
        try:
            ngs_pull.pull(skip_if_unchanged=True)
        except (Exception, SystemExit) as e:  # noqa: BLE001
            ngs_info["pull_error"] = repr(e)
    snap = ngs_pull.snapshots()[-1]
    ngs_all = pd.read_parquet(snap["_path"])
    ngs_all = ngs_all[(ngs_all.season == 2026) & (ngs_all.season_type == "REG") & (ngs_all.week >= 1)]
    F.ngs_weekly = lambda: ngs_all           # same filter as features.ngs_weekly (2026 REG, never week 0)
    ngs_info.update(snapshot=snap["pulled_at_et"], file=snap["file"], max_week=int(ngs_all.week.max()))

    g = F.games()
    g["final"] = g.home_score.notna() & g.away_score.notna()
    st = F.stats()
    have_stats = set(st.game_id)
    sel = g[g.week.between(lo, hi)].copy()
    sel["has_stats"] = sel.game_id.isin(have_stats)
    sel["graded_game"] = sel.final & sel.has_stats
    out = Path(a.out_root) / f"{stamp}_weeks{lo}-{hi}"
    out.mkdir(parents=True, exist_ok=True)

    # ---- pregame FanDuel lines + weather packets from git history (before kickoff only)
    overlay = cache / "pregame_overlay"
    (overlay / "direct_lines").mkdir(parents=True, exist_ok=True)
    (overlay / "packets").mkdir(exist_ok=True)
    if not (overlay / "line_history").exists():
        (overlay / "line_history").symlink_to(F.ROOT / "pregame/line_history")
    glog, lines_used, lrows = [], {}, []
    for r in sel.itertuples():
        kick = r.kick_et.tz_convert("UTC")
        gl = {"game_id": r.game_id, "kick_et": r.kick_et.strftime("%Y-%m-%d %I:%M %p ET"), "final": bool(r.final),
              "has_stats": bool(r.has_stats), "graded": bool(r.graded_game), "line_commit": None, "line_retrieved_utc": None,
              "mins_before_kick": None, "n_fd_yds_lines": 0, "status": None}
        if not r.graded_game:
            gl["status"] = "not final" if not r.final else "final but stats not yet published"
            glog.append(gl)
            continue
        v = pre_kick_versions(a.git_ref, f"pregame/direct_lines/{r.game_id}.json", kick, "lines")
        pv = pre_kick_versions(a.git_ref, f"pregame/packets/{r.game_id}/packet.json", kick, "packet")
        if pv:
            (overlay / "packets" / r.game_id).mkdir(parents=True, exist_ok=True)
            (overlay / "packets" / r.game_id / "packet.json").write_text(json.dumps(pv[0]))
        if not v:
            gl["status"] = "MISSING: no FanDuel capture before kickoff in git history"
            glog.append(gl)
            continue
        j, sha, ts = v
        (overlay / "direct_lines" / f"{r.game_id}.json").write_text(json.dumps(j))
        fd = [x for x in j["rows"] if x.get("book") == "fanduel" and x.get("market") == "receiving_yards" and x.get("player")]
        for x in fd:
            if x["side"] == "Over":
                u = next((y for y in fd if y["player"] == x["player"] and y["side"] == "Under"), {})
                lrows.append({"game_id": r.game_id, "player": x["player"], "line": float(x["line"]), "over": x.get("american"),
                              "under": u.get("american"), "retrieved_utc": ts, "git_commit": sha})
                lines_used.setdefault(r.game_id, {})[norm_name(x["player"])] = (x["player"], float(x["line"]))
        gl.update(line_commit=sha[:8], line_retrieved_utc=ts, n_fd_yds_lines=len(lines_used.get(r.game_id, {})),
                  mins_before_kick=round((kick - pd.Timestamp(ts)).total_seconds() / 60, 1),
                  weather_packet_pre_kick=bool(pv), status="graded" if lines_used.get(r.game_id) else "MISSING: capture has no FanDuel receiving_yards")
        glog.append(gl)
    F.PREGAME = overlay
    pd.DataFrame(lrows).to_csv(out / "lines_used.csv", index=False)
    G = pd.DataFrame(glog)
    G.to_csv(out / "games.csv", index=False)

    # ---- eligible rows (frozen tier math)
    sm, _ = snaps_map(F.NV)
    fz = Frozen(st, sm)
    rows, drops = [], []
    gi = g.set_index("game_id")
    for gid, lines in lines_used.items():
        w = int(gi.loc[gid].week)
        away, home = gi.loc[gid].away_team, gi.loc[gid].home_team
        cur = st[(st.game_id == gid)]
        by_name = {norm_name(n): (p, t, pos) for n, p, t, pos in zip(cur.player_display_name, cur.player_id, cur.team, cur.position)}
        for nk, (nm, line) in lines.items():
            if nk not in by_name:
                drops.append({"game_id": gid, "player": nm, "reason": "no week stats row (DNP or name mismatch; unknown which)"})
                continue
            pid, team, pos = by_name[nk]
            if pos not in ("WR", "TE"):
                drops.append({"game_id": gid, "player": nm, "reason": f"position {pos} (not WR/TE)"})
                continue
            opp = home if team == away else away
            x = fz.row(pid, w, opp, pos)
            if not x or "proj_tier" not in x:
                drops.append({"game_id": gid, "player": nm, "reason": f"fewer than {MIN_PRIOR} prior games"})
                continue
            act = float(cur[cur.player_id == pid].receiving_yards.iloc[0])
            rows.append(dict(player=nm, player_id=pid, team=team, week=w, game=f"{away}@{home}", opponent=opp,
                             rec_yds_line=line, line_type="pregame", actual=act, game_id=gid, **x))
    t = pd.DataFrame(rows)
    pd.DataFrame(drops).to_csv(out / "dropped_lines.csv", index=False)
    meta = {"run_et": now.strftime("%Y-%m-%d %I:%M %p ET"), "weeks": [lo, hi], "git_ref": a.git_ref,
            "git_ref_sha": git("rev-parse", a.git_ref).strip(), "nflverse_pull": nv_manifest, "ngs": ngs_info,
            "games_in_range": len(G), "games_graded": int(G.graded.sum()) if len(G) else 0,
            "games_missing_lines": int(G.status.fillna("").str.startswith("MISSING").sum()) if len(G) else 0,
            "lines_total": len(lrows), "rows_graded": len(t), "lines_dropped": len(drops)}
    if t.empty:
        meta["note"] = "no eligible rows yet"
        json.dump(meta, open(out / "meta.json", "w"), indent=1, default=str)
        (out / "SUMMARY.md").write_text(f"# OOS re-grade weeks {lo}-{hi}, run {meta['run_et']}\n\nNo final games with a pre-kickoff FanDuel capture yet.\n")
        print("no eligible rows")
        return
    t = t.reset_index(drop=True)
    t["proj_line"] = t.rec_yds_line
    R.L2_WEEKS = range(min(6, lo), int(t.week.max()) + 1)
    t = R.layer1(t, g)
    t, cf = R.layer2(t, g, st, F.pbp())
    t = R.layer3(t, g, st, F.pbp())
    res, up, dn = R.grade_all(t, sharp_windows=((f"W{lo}+", (lo, hi)),))
    res.to_csv(out / "grades.csv", index=False)
    t.to_csv(out / "rows.csv", index=False)
    meta["coverage"] = R.coverage_meta(t, up, dn)
    meta["dropped_by_reason"] = pd.DataFrame(drops).reason.value_counts().to_dict() if drops else {}
    meta["snap_component_missing_rows"] = int((t.snap_components_used < 3).sum())
    json.dump(meta, open(out / "meta.json", "w"), indent=1, default=str)
    write_summary(out, meta, res, t, G)
    print((out / "SUMMARY.md").read_text())


def write_summary(out, meta, res, t, G):
    cols = ["label", "n", "mae", "med_ae", "line_mae_same_rows", "mae_diff_vs_ref", "mae_diff_ci_lo", "mae_diff_ci_hi", "hi_alt_n",
            "hi_alt_hits", "hi_alt_rate", "hi_alt_ci_lo", "hi_alt_ci_hi", "base_rate_same_rows", "roi_hi_alt_+140",
            "roi_hi_alt_+160", "roi_hi_alt_+180"]
    r = res[cols].copy()
    for c in cols[10:]:
        r[c] = (r[c] * 100).round(1)
    n = len(t)
    Gshow = G[G.status != 'not final']
    n_notfinal = int((G.status == 'not final').sum())
    cal = ("**Too small to judge.** " if n < 200 else "") + (
        f"n = {n} graded player-games from {meta['games_graded']} final game(s); every interval below is wide and spans the "
        "baselines. Nothing here supports or rejects a layer.")
    md = f"""# Out-of-sample re-grade, weeks {meta['weeks'][0]}-{meta['weeks'][1]} (run {meta['run_et']})

Locked rules only (PREREGISTRATION.md d7983ea4; frozen layer code on PR #216): no refits, no tweaks. Research only.

{cal}

* Games in range: {meta['games_in_range']}; final with published stats and a pre-kickoff FanDuel capture: {meta['games_graded']}; missing lines: {meta['games_missing_lines']}.
* FanDuel receiving-yards lines captured pregame: {meta['lines_total']}; graded rows (WR/TE, >= 2 prior games, played): {meta['rows_graded']}; dropped lines: {meta['lines_dropped']} (`dropped_lines.csv`).
* Lines come from the latest `pregame/direct_lines/<game>.json` version in git history of `{meta['git_ref']}` ({meta['git_ref_sha'][:8]}) with retrieved_utc before kickoff (`games.csv`, `lines_used.csv`).
* nflverse files pulled {meta['run_et']} (sha256 in meta.json). NGS snapshot {meta['ngs'].get('snapshot')} (weekly rows through week {meta['ngs'].get('max_week')}; used rows week < game week only).
* MAE diff = projection minus comparison on the same rows (paired bootstrap 95% CI); hit = actual >= line+10, Wilson 95% CI; ROI per unit at +140/+160/+180.

## Games
{Gshow[['game_id','kick_et','status','line_commit','mins_before_kick','n_fd_yds_lines']].to_markdown(index=False)}

({n_notfinal} later games not final yet; full list in `games.csv`.)

## Grades
{r.round(2).to_markdown(index=False)}
"""
    (out / "SUMMARY.md").write_text(md)


if __name__ == "__main__":
    main()

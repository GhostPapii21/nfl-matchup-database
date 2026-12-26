"""Grade every finished game, the same night: log its plays, check the pre-game reads and projections against what
happened, say why each read hit or missed, and save the lessons for the learning loop.

    python -m postgame_review.game_review --week 13                 # every final game of the week not reviewed yet
    python -m postgame_review.game_review --week 13 --games 2026_13_LAC_TB --redo

Per game it:
 1. logs the play-by-play (pbp_log: nflverse when posted, else the ESPN play log, raw kept)
 2. runs the packet grader (python -m grading.grade --actuals espn --write) for the packet's projections and markets
 3. grades the learning loop's own live reads (live_reads_<season>_w<NN>.csv) and the Sunday card flags, using
    ESPN's official box score for the stat and the play-by-play for the "why"
 4. explains each result with attribute.explain (volume vs efficiency, game script, in-game state, garbage time,
    target/carry share vs the player's prior 3 games, defense allowed vs its norm, big play, QB change, weather)
 5. writes research/game_reviews/<season>_wk<NN>/<game_id>.md and appends graded rows to
    data/historical/postgame_lessons/<season>_wk<NN>_graded.csv (one row per read; the loop's history)

Grades are descriptive (they use the game's outcome); they never feed the same game's projection.
"""
from __future__ import annotations

import argparse
import gzip
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import attribute as A
from . import data as D
from . import pbp_log as PL

ROOT = D.ROOT
OUT = ROOT / "research/game_reviews"
LESSONS = ROOT / "data/historical/postgame_lessons"
READS = ROOT / "data/historical/pregame_reads"
PF = Path("/mnt/project-files")
LOOP_READS = ["learning_loop_live_reads", "retro_reads_pregame_inputs", "one_model_projection"]
FROZEN_MK = {"rec_yds": "rec_yds", "receptions": "receptions", "rush_yds": "rush_yds", "pass_yds": "pass_yds", "rush_rec_yds": "combined_yds"}
MK = {"rec_yds": ("receiving", "YDS"), "receptions": ("receiving", "REC"), "rush_yds": ("rushing", "YDS"),
      "pass_yds": ("passing", "YDS")}
CARD_MK = {"player_receiving_yards": "rec_yds", "player_receptions": "receptions", "player_rushing_yards": "rush_yds",
           "player_pass_yds": "pass_yds", "player_passing_yards": "pass_yds", "player_rush_rec_yards": "combined_yds"}


# ------------------------------------------------------------ pre-game read files (snapshotted into the repo)
def snapshot_reads(season: int, week: int) -> dict:
    """Copy the newest pre-game read files for the week into data/historical/pregame_reads/<season>_wk<NN>/ once."""
    d = READS / f"{season}_wk{week:02d}"
    d.mkdir(parents=True, exist_ok=True)
    found = {}
    pats = {"live_reads": f"postgame-review-*/**/live_reads_{season}_w{week}.csv",
            "card_flags": "combined-card-*/flags_*.csv"}
    for k, pat in pats.items():
        have = sorted(d.glob(f"{k}__*"), key=lambda f: f.stat().st_mtime)
        if have:
            found[k] = have[-1]; continue      # newest saved pre-game copy (a post-kickoff re-run must not replace it)
        src = sorted(PF.glob(pat), key=lambda f: f.stat().st_mtime) if PF.exists() else []
        if k == "card_flags":
            src = [f for f in src if _card_week(f) == (season, week)]
        if src:
            dst = d / f"{k}__{src[-1].parent.name}__{src[-1].name}"
            shutil.copy2(src[-1], dst)
            found[k] = dst
    retro = sorted(d.glob("retro_reads__*"), key=lambda f: f.stat().st_mtime)
    if retro:
        found["retro_reads"] = retro      # all of them: each covers the games it was run for
    return found


def _card_week(f: Path):
    try:
        g = pd.read_csv(f, usecols=["game_id"]).game_id.dropna().iloc[0]
        return int(g[:4]), int(g[5:7])
    except Exception:
        return None


# ------------------------------------------------------------ official box score from the saved ESPN summary
def espn_box(season: int, week: int, game_id: str) -> pd.DataFrame:
    f = PL.LOG / str(season) / f"wk{week:02d}" / f"{game_id}.espn.json.gz"
    if not f.exists():
        return pd.DataFrame()
    js = json.loads(gzip.decompress(f.read_bytes()))
    rows = []
    for t in js.get("boxscore", {}).get("players", []):
        team = PL.ESPN_TO_NV.get(t["team"]["abbreviation"], t["team"]["abbreviation"])
        for st in t.get("statistics", []):
            labels = st.get("labels", [])
            for a in st.get("athletes", []):
                vals = dict(zip(labels, a.get("stats", [])))
                rows.append(dict(team=team, player=a["athlete"].get("displayName"), cat=st["name"], **vals))
    b = pd.DataFrame(rows)
    if b.empty:
        return b
    b["nkey"] = b.player.map(D.norm_name)
    return b


def box_value(box: pd.DataFrame, nkey: str, mk: str):
    if box.empty:
        return np.nan
    def g(cat, lab):
        x = box[(box.nkey == nkey) & (box.cat == cat)]
        if x.empty or lab not in x:
            return 0.0 if not box[box.nkey == nkey].empty else np.nan
        v = str(x[lab].iloc[0]).split("/")[0]
        return float(v) if v.lstrip("-").replace(".", "").isdigit() else np.nan
    if mk == "combined_yds":
        a, b = g("receiving", "YDS"), g("rushing", "YDS")
        return np.nan if np.isnan(a) and np.isnan(b) else np.nansum([a, b])
    if mk == "anytime_td":
        a, b = g("receiving", "TD"), g("rushing", "TD")
        return np.nan if np.isnan(a) and np.isnan(b) else float(np.nansum([a, b]) > 0)
    return g(*MK[mk]) if mk in MK else np.nan


# ------------------------------------------------------------ grading
def frozen_reads(games) -> list[dict]:
    """The one-model projection saved before kickoff (research/learning_state/brain/frozen), one row per player-market with a box-score stat."""
    rows = []
    for gid in games:
        f = ROOT / "research/learning_state/brain/frozen" / f"{gid}.json"
        if not f.exists():
            continue
        d = json.loads(f.read_text())
        if d["made_at"] >= d["kickoff_utc"].replace("Z", "+00:00"):
            print(f"PROJECTION_INPUT_REJECTED path={f.relative_to(ROOT)} reason=made_after_kickoff")
            continue
        away, home = gid.split("_")[2:]
        for r in d["players"]:
            if r["market"] in FROZEN_MK and r.get("player"):
                line = r.get("line")
                rows.append(dict(source="one_model_projection", game_id=gid, team=r["team"], opp=home if r["team"] == away else away, player=r["player"], market=FROZEN_MK[r["market"]],
                                 line=np.nan if line is None else line, proj_med=r["projection"], engine_med=r["projection"], action=r.get("read") or "NO_ACTION",
                                 side=str(r["side"]).lower() if r.get("read") == "VALUE" else None, bet_line=line if r.get("read") == "VALUE" else np.nan, american=np.nan, p_model=r.get("chance"), lean=""))
    return rows


def _side_hit(side, line, actual):
    if actual != actual or line != line:
        return np.nan
    if actual == line:
        return np.nan
    return float(actual > line) if side == "over" else float(actual < line)


def graded_reads(season, week, games, files) -> pd.DataFrame:
    rows = []
    live = pd.DataFrame(columns=["game_id"])
    if "live_reads" in files:
        candidate = pd.read_csv(files["live_reads"])
        if "game_id" in candidate.columns:
            live = candidate.assign(src_kind="learning_loop_live_reads")
        else:
            print(f"PROJECTION_INPUT_REJECTED path={files['live_reads']} reason=missing_game_id columns={list(candidate.columns)}")

    # games the pre-game run did not cover (no engine feed before kickoff): engines re-run after the game from
    # pre-game inputs only (POSTGAME_ASOF hides that day's plays). Labeled retro everywhere.
    for f in files.get("retro_reads", []):
        rr = pd.read_csv(f)
        if "game_id" not in rr.columns:
            print(f"PROJECTION_INPUT_REJECTED path={f} reason=missing_game_id columns={list(rr.columns)}")
            continue
        rr = rr[~rr.game_id.isin(set(live.game_id))]
        live = pd.concat([live, rr.assign(src_kind="retro_reads_pregame_inputs")], ignore_index=True)
    if len(live):
        lr = live[live.game_id.isin(games)]
        for r in lr.itertuples():
            act = r.final_action if isinstance(r.final_action, str) else "NO_ACTION"
            side = "over" if act in ("STEP_UP", "TAKE_OVER", "OVER") else ("under" if act in ("TAKE_UNDER", "UNDER") else None)
            rows.append(dict(source=r.src_kind, game_id=r.game_id, team=r.team, opp=r.opp, player=r.player, market=r.market,
                             line=r.line, proj_med=r.learned_med, engine_med=r.proj_med, action=act, side=side,
                             bet_line=r.bet_line if side else np.nan, american=r.american if side else np.nan, p_model=r.p_model,
                             lean=r.lean_if_not_validated if isinstance(r.lean_if_not_validated, str) else ""))
    if "card_flags" in files:
        cf = pd.read_csv(files["card_flags"])
        if "game_id" not in cf.columns:
            print(f"PROJECTION_INPUT_REJECTED path={files['card_flags']} reason=missing_game_id columns={list(cf.columns)}")
            cf = cf.iloc[0:0].copy()
        else:
            cf = cf[cf.game_id.isin(games)]
        for r in cf.itertuples():
            mk = CARD_MK.get(r.market)
            if mk is None:
                continue
            rows.append(dict(source="sunday_card_flags", game_id=r.game_id, team=None, opp=None, player=r.player, market=mk, line=r.line,
                             proj_med=r.med_mc, engine_med=r.med_mc, action=f"{r.read}" if isinstance(r.read, str) else "FLAG", side=r.selection,
                             bet_line=r.line, american=r.best_price, p_model=r.p_model, lean=""))
    rows += frozen_reads(games)
    G = pd.DataFrame(rows)
    if G.empty:
        return pd.DataFrame(columns=[
            "source", "game_id", "team", "opp", "player", "market", "line", "proj_med", "engine_med",
            "action", "side", "bet_line", "american", "p_model", "lean", "season", "week", "nkey",
            "actual", "played", "err", "over_line", "proj_side", "proj_side_right",
            "proj_closer_than_line", "read_hit", "pass_was_right", "player_id",
        ])
    G["season"], G["week"] = season, week
    G["nkey"] = G.player.map(D.norm_name)
    boxes = {g: espn_box(season, week, g) for g in G.game_id.unique()}
    G["actual"] = [box_value(boxes[g], k, m) for g, k, m in zip(G.game_id, G.nkey, G.market)]
    # a projected player with no line in the box score is void here; one_model.learn settles him on the official game book
    G = G[(G.source != "one_model_projection") | G.actual.notna()].reset_index(drop=True)
    G["played"] = G.actual.notna()
    G["err"] = G.actual - G.proj_med
    G["over_line"] = np.where(G.actual.notna(), np.where(G.actual > G.line, 1.0, np.where(G.actual < G.line, 0.0, np.nan)), np.nan)
    G["proj_side"] = np.where(G.proj_med > G.line, "over", np.where(G.proj_med < G.line, "under", "even"))
    G["proj_side_right"] = np.where(G.over_line.notna() & (G.proj_side != "even"),
                                    np.where(G.proj_side == "over", G.over_line, 1 - G.over_line), np.nan)
    G["proj_closer_than_line"] = np.where(G.actual.notna(), ((G.proj_med - G.actual).abs() < (G.line - G.actual).abs()).astype(float), np.nan)
    G["read_hit"] = [(_side_hit(s, b, a) if isinstance(s, str) else np.nan) for s, b, a in zip(G.side, G.bet_line, G.actual)]
    G["pass_was_right"] = np.where(G.action.eq("PASS") & G.over_line.notna(), 1.0, np.nan)
    # player id + team for the attribution (roster name match)
    ids = D.name_to_id()
    G["player_id"] = [ids.get((season, k)) for k in G.nkey]
    return G


EMPTY_GRADED_COLS = ["game_id", "source", "player_id", "player", "team", "opp", "market", "line", "proj", "actual",
                     "played", "side", "read_hit", "proj_side_right", "proj_closer_than_line", "provisional"]


def explain(G: pd.DataFrame) -> pd.DataFrame:
    """Attach the play-by-play "why" (attribute.attribute) to every graded read with a player id."""
    if G.empty:
        return G
    hb = A.history_box()
    one = hb[hb.game_id.isin(G.game_id.unique())][["game_id", "player_id", "team", "opp", "targets", "carries", "pass_att"]]
    H = G.merge(one, on=["game_id", "player_id"], how="left", suffixes=("", "_pb"))
    H["team"] = H.team.fillna(H.team_pb)
    H["opp"] = H.opp.fillna(H.opp_pb)
    vol = H.market.map(A.VOL)
    prior = hb.set_index(["game_id", "player_id"])
    pv = []
    for g, p, c in zip(H.game_id, H.player_id, vol):
        try:
            pv.append(float(prior.loc[(g, p), f"prior3_{c}"]) if isinstance(c, str) and f"prior3_{c}" in prior else np.nan)
        except KeyError:
            pv.append(np.nan)
    H["vol_proj"] = pv                       # player's prior-3-game volume: the pre-game expectation for the split
    base = H.drop(columns=[c for c in ("targets", "carries", "pass_att", "team_pb", "opp_pb") if c in H]).reset_index(drop=True)
    base["_rid"] = np.arange(len(base))
    ok = base.player_id.notna() & base.played
    X = A.attribute(base[ok].copy()) if ok.any() else base.iloc[0:0]
    keep = ["reasons", "component", "driver", "tgt_share", "prior3_tgt_share", "car_share", "prior3_car_share", "targets", "carries",
            "script_resid", "trail9_share", "lead9_share", "garbage_share", "garbage_opp_share", "halftime_margin", "qb_in_game_change",
            "def_collapse_z", "big_play", "weather_bad", "provisional", "margin", "exp_margin", "rec_long", "rush_long"]
    X = X[["_rid"] + [c for c in keep if c in X]].drop_duplicates("_rid")
    out = base.merge(X, on="_rid", how="left")
    out.loc[~out.played, "reasons"] = "did_not_play_or_no_stat"
    return out


# ------------------------------------------------------------ report
def letter(x):
    if x != x:
        return "n/a"
    return "A" if x >= .65 else "B" if x >= .57 else "C" if x >= .50 else "D" if x >= .43 else "F"


def game_md(gid: str, E: pd.DataFrame, packet: dict | None, gm: pd.Series | None) -> str:
    L = [f"# {gid}: post-game review", ""]
    if gm is not None:
        L.append(f"Final: {gm.away_team} {gm.away_score:g} at {gm.home_team} {gm.home_score:g}. Closing spread (home) {gm.spread_line:+g}, total {gm.total_line:g}"
                 f" (actual total {gm.away_score + gm.home_score:g}, home margin {gm.home_score - gm.away_score:+g}).")
    prov = E.provisional.max() if "provisional" in E else np.nan
    L.append(f"Play-by-play: {'ESPN same-night log (provisional, nflverse replaces it overnight)' if prov == 1 else 'nflverse'}. "
             "Stats graded from ESPN's official box score. Research only.")
    lr = E[E.source.isin(LOOP_READS)]
    if (lr.source == "retro_reads_pregame_inputs").any():
        L.append("**Retro reads:** no engine run was saved before kickoff for this game (its QB was unresolved), so the engines "
                 "and the learned reads were run after the game using only pre-game inputs (play-by-play through the day before, "
                 "saved pre-game FanDuel lines, the QB who was announced as the starter). Treat as a check, not as a read we posted.")
    gp = lr[lr.played.fillna(False).astype(bool)]  # explicit bool mask: an empty float column would select columns
    dirn = gp.proj_side_right.mean() if len(gp) else np.nan
    closer = gp.proj_closer_than_line.mean() if len(gp) else np.nan
    su = lr[lr.side.notna()]
    L += ["", "## Grade", "",
          f"**{letter(dirn)}** on projections: our number was on the right side of the book line for {int(gp.proj_side_right.sum())}/{int(gp.proj_side_right.notna().sum())} "
          f"player props ({dirn:.0%}) and closer to the result than the line for {closer:.0%}." if len(gp) else "No learning-loop reads for this game.",
          f"Step-up reads: {int(su.read_hit.sum())}/{int(su.read_hit.notna().sum())} hit." if len(su) else "Step-up reads: none fired.",
          ]
    cf = E[E.source == "sunday_card_flags"]
    if len(cf):
        L.append(f"Sunday card flags: {int(cf.read_hit.sum())}/{int(cf.read_hit.notna().sum())} hit.")
    if packet:
        L.append(f"Packet grade (grading/results/{gid}.md): {packet.get('line', '')}")
    L.append(f"Small sample: one game is {len(gp)} props. It shows what happened, not whether the model has an edge.")
    if E.empty or (gp.empty and su.empty and cf.empty):
        L += ["", "## Forecast review", "",
              "No pre-game reads were saved for this game, so there are no props to grade. "
              "No eligible pregame forecast rows were available in the archived inputs; the game result can still "
              "support statistical and mechanism research (see <game>.breakdown.md), but this is not a projection grade."]
        return "\n".join(L) + "\n"

    def tbl(x, title):
        if x.empty:
            return []
        out = ["", f"## {title}", "", "| player | market | line | our proj | actual | read | why |", "|---|---|---|---|---|---|---|"]
        for r in x.itertuples():
            rd = r.action if r.action != "PASS" else "pass"
            if isinstance(r.side, str):
                rd = f"{r.action} {r.side} {r.bet_line:g} ({'HIT' if r.read_hit == 1 else 'MISS' if r.read_hit == 0 else 'push/void'})"
            out.append(f"| {r.player} | {r.market} | {r.line:g} | {r.proj_med:.1f} | {r.actual:g} | {rd} | {str(r.reasons).replace('did_not_play', 'no touches logged (inactive or no targets)').replace(';', ', ')} |")
        return out
    good = gp[(gp.proj_side_right == 1) & ((gp.err.abs()) <= gp.line.abs().clip(lower=5) * .35)].sort_values("line", ascending=False).head(10)
    bad = gp[gp.proj_side_right == 0].assign(a=lambda x: x.err.abs()).sort_values("a", ascending=False).head(10)
    brk = gp[gp.actual >= gp.line * 1.5 + 10].sort_values("actual", ascending=False).head(8)
    sup = gp[(gp.actual <= gp.line * .5) & (gp.line >= 20)].sort_values("line", ascending=False).head(8)
    L += tbl(good, "Good reads (right side, close number)")
    L += tbl(bad, "Bad reads (wrong side of the line, biggest misses first)")
    L += tbl(brk, "Breakouts (cleared the line by 50%+)")
    L += tbl(sup, "Suppressed (half the line or less)")
    L += tbl(pd.concat([su, cf]), "Every read that was a bet (step-ups and card flags)")
    # what the game teaches
    r = gp[gp.proj_side_right == 0].reasons.fillna("").str.split(";").explode()
    r = r[~r.str.startswith(("volume_", "efficiency_", "redzone_")) & r.ne("")].value_counts().head(6)
    if len(r):
        L += ["", "## What this game says about the misses", ""] + [f"- {k.replace('_', ' ')}: {v} misses" for k, v in r.items()]
    tm = E.dropna(subset=["trail9_share"]).groupby("team")[["trail9_share", "lead9_share", "garbage_share", "halftime_margin", "qb_in_game_change"]].first()
    if len(tm):
        L += ["", "## Game flow (from the play-by-play)", "", "| team | plays trailing 9+ | plays leading 9+ | garbage-time plays | halftime margin | QB left game |", "|---|---|---|---|---|---|"]
        for t, x in tm.iterrows():
            L.append(f"| {t} | {x.trail9_share:.0%} | {x.lead9_share:.0%} | {x.garbage_share:.0%} | {x.halftime_margin:+g} | {'yes' if x.qb_in_game_change == 1 else 'no'} |")
    return "\n".join(L) + "\n"


def run_packet_grader(gid: str) -> dict | None:
    p = subprocess.run([sys.executable, "-m", "grading.grade", "--game", gid, "--actuals", "espn", "--write"], cwd=ROOT,
                       capture_output=True, text=True, timeout=600)
    s = ROOT / "grading/results" / f"{gid}.summary.json"
    if p.returncode != 0 or not s.exists():
        return {"line": f"packet grader exit {p.returncode}: {(p.stderr or p.stdout).strip().splitlines()[-1:] or ''}"}
    j = json.loads(s.read_text())
    pp = (j.get("counts") or j.get("kinds") or {}).get("player_projection", {})
    return {"line": f"{pp.get('actual_known', '?')} player projections and {(j.get('counts') or {}).get('team_projection', {}).get('actual_known', '?')} team projections graded"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--week", type=int, default=0, help="0 = the latest week with a finished game")
    ap.add_argument("--games", nargs="*")
    ap.add_argument("--redo", action="store_true")
    ap.add_argument("--no-refresh", action="store_true")
    a = ap.parse_args(argv)
    s, w = a.season, a.week
    if not a.no_refresh:
        g = PL.games(refresh=True)
        have = PL.nflverse_game_ids(s)
        for line in PL.log_espn(s, have, g):
            print(line)
        PL.coverage(current=s)
    g = PL.games()
    if not w:
        today = datetime.now(timezone.utc).date().isoformat()
        reg = g[(g.season == s) & (g.game_type == "REG") & (g.gameday.astype(str) <= today)]
        w = int(reg.week.max())
    sched = g[(g.season == s) & (g.week == w) & (g.game_type == "REG")]
    logged = PL.nflverse_game_ids(s) | {f.name.split(".")[0] for f in (PL.LOG / str(s) / f"wk{w:02d}").glob("*.espn.parquet")}
    final = [x for x in sched.game_id if x in logged]
    od = OUT / f"{s}_wk{w:02d}"
    od.mkdir(parents=True, exist_ok=True)
    todo = a.games or [x for x in final if a.redo or not (od / f"{x}.md").exists()]
    todo = [x for x in todo if x in final]
    if not todo:
        print("nothing new to review (no newly finished games)"); return 0
    files = snapshot_reads(s, w)
    print("pre-game reads:", {k: (str(v.relative_to(ROOT)) if isinstance(v, Path) else [str(x.relative_to(ROOT)) for x in v]) for k, v in files.items()})
    # boxes need the ESPN raw even for games nflverse already posted
    for gid in todo:
        r = sched[sched.game_id == gid].iloc[0]
        raw = PL.LOG / str(s) / f"wk{w:02d}" / f"{gid}.espn.json.gz"
        if not raw.exists() and pd.notna(r.espn):
            raw.write_bytes(gzip.compress(PL._get(PL.ESPN_SUMMARY.format(eid=int(r.espn)), timeout=60)))
    G = graded_reads(s, w, todo, files)
    E = explain(G)
    missing = [c for c in EMPTY_GRADED_COLS if c not in E.columns]
    if missing:
        # no learning-loop reads were saved for these games (only card flags, or nothing): still write the
        # reviews and say so, instead of failing every game at PROJECTIONS_GRADED
        if not E.source.isin(LOOP_READS).any():
            print(f"no learning-loop reads for these games; writing reviews without graded props (missing {missing})")
        E = E.assign(**{c: np.nan for c in missing})
    LESSONS.mkdir(parents=True, exist_ok=True)
    lf = LESSONS / f"{s}_wk{w:02d}_graded.csv"
    old = pd.read_csv(lf) if lf.exists() else pd.DataFrame()
    if len(old):
        old = old[~old.game_id.isin(todo)]
    E.assign(graded_utc=datetime.now(timezone.utc).isoformat(timespec="seconds")).pipe(lambda x: pd.concat([old, x], ignore_index=True)).to_csv(lf, index=False)
    for gid in todo:
        pk = run_packet_grader(gid)
        gm = sched[sched.game_id == gid].iloc[0]
        gm = gm if pd.notna(gm.home_score) else None
        game_rows = E[E.game_id == gid]
        (od / f"{gid}.md").write_text(game_md(gid, game_rows, pk, gm))
        eligible = int(len(game_rows))
        graded = int(game_rows.actual.notna().sum()) if eligible else 0
        grade_status = "NO_FORECAST_ROWS" if eligible == 0 else ("GRADED" if graded == eligible else "PARTIALLY_GRADED")
        (od / f"{gid}.grade.json").write_text(json.dumps({
            "schema": "postgame-projection-grade/1", "game_id": gid,
            "status": grade_status, "forecast_records": eligible, "graded_records": graded,
            "written_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "sources": sorted(game_rows.source.dropna().astype(str).unique().tolist()) if eligible else [],
        }, indent=2, sort_keys=True) + "\n")
        x = game_rows[game_rows.source.isin(LOOP_READS) & game_rows.played.fillna(False).astype(bool)]
        print(f"{gid}: {len(x)} props graded, right side {x.proj_side_right.mean():.0%}" if len(x) else f"{gid}: no eligible live reads")
    # week index
    idx = ["# Week reviews", "", "| game | props graded | right side of line | closer than line | step-ups hit | grade |", "|---|---|---|---|---|---|"]
    allE = pd.read_csv(lf)
    for gid, x in allE[allE.source.isin(LOOP_READS)].groupby("game_id"):
        p = x[x.played.astype(bool)]
        su = x[x.side.notna()]
        tag = " (retro)" if (x.source == "retro_reads_pregame_inputs").any() else ""
        idx.append(f"| [{gid}]({gid}.md){tag} | {len(p)} | {p.proj_side_right.mean():.0%} | {p.proj_closer_than_line.mean():.0%} | "
                   f"{int(su.read_hit.sum())}/{int(su.read_hit.notna().sum())} | {letter(p.proj_side_right.mean())} |")
    (od / "README.md").write_text("\n".join(idx) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

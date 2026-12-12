"""One summary for a game day: who got beat in coverage, who broke out, how often the pre-game reads were right, and
which lessons from today's misses survive a held-out check, applied to a later game's reads.

    python -m postgame_review.day_report --date 2026-12-06 --apply-to 2026_13_HOU_PIT

Coverage is a PROXY. Neither ESPN's play log nor nflverse names the defender in coverage. We credit the defender named
right after the play: the tackler on a completion ("... for 12 yards (T.Woolen)") or the defender listed on an
incompletion. Touchdown catches name no tackler, so TDs allowed cannot be pinned on a defender. 2026 per-play coverage
charting (nflverse pbp_participation_2026) is not published.

Lessons: candidate corrections are fit on the day's EARLY games (kickoff before 4 PM ET) and kept only if they
improve the LATE games (held out). A kept lesson is then applied to the --apply-to game's reads.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

from . import data as D
from . import game_review as GRV
from . import pbp_log as PL

ROOT = D.ROOT
DB = {"CB", "S", "FS", "SS", "DB", "SAF"}
TACK = re.compile(r"(?:yards?|no gain|incomplete[^.(\[]*?)\s*\(([^)]+)\)")


def _clean(n: str) -> str:
    return re.sub(r"^\d+-", "", n.strip())


def defenders(season: int, games: list[str]) -> pd.DataFrame:
    p = PL.load_season(season)
    p = p[p.game_id.isin(games) & (p.play_type == "pass") & (p.sack.fillna(0) == 0) & (p.pass_attempt == 1)]
    rw = PL.side_file("roster_weekly", season)
    r = pd.read_parquet(rw, columns=["team", "week", "first_name", "last_name", "full_name", "position", "depth_chart_position"])
    r = r.sort_values("week").drop_duplicates(["team", "first_name", "last_name"], keep="last")
    r["abbr"] = r.first_name.str[0] + "." + r.last_name
    pos = {(t, a): (fn, (dp if isinstance(dp, str) else ps)) for t, a, fn, ps, dp in zip(r.team, r.abbr, r.full_name, r.position, r.depth_chart_position)}
    rows = []
    for x in p.itertuples():
        m = TACK.search(str(x.desc))
        if not m:
            continue
        name = _clean(re.split(r"[;,]", m.group(1))[0])
        full, ps = pos.get((x.defteam, name), (name, None))
        comp = int(x.complete_pass == 1)
        y = float(x.yards_gained) if comp else 0.0
        rows.append(dict(game_id=x.game_id, team=x.defteam, defender=full, pos=ps, receiver=x.receiver_player_name, comp=comp, yds=y,
                         big=int(comp and y >= 20), pbu=int(not comp and not x.interception), int_=int(x.interception == 1)))
    d = pd.DataFrame(rows)
    if d.empty:
        return d
    g = d.groupby(["game_id", "team", "defender", "pos"], dropna=False).agg(
        plays=("comp", "size"), catches_allowed=("comp", "sum"), yds_allowed=("yds", "sum"), big_plays_allowed=("big", "sum"),
        pbu_or_incomplete=("pbu", "sum"), receivers=("receiver", lambda s: ", ".join(pd.Series(s).dropna().value_counts().head(3).index))).reset_index()
    return g


def lesson_test(E: pd.DataFrame, early: set) -> pd.DataFrame:
    """Fit simple corrections on early games, score on late games (held out). Metric: mean abs error vs actual, and
    right-side-of-line rate."""
    X = E[E.source.isin(["learning_loop_live_reads", "retro_reads_pregame_inputs"]) & E.played.astype(bool) & E.proj_med.notna()].copy()
    tr, te = X[X.game_id.isin(early)], X[~X.game_id.isin(early)]
    out = []

    def score(pred, d):
        side = np.where(pred > d.line, 1.0, np.where(pred < d.line, 0.0, np.nan))
        right = np.where(np.isnan(side) | d.over_line.isna(), np.nan, np.where(side == d.over_line, 1.0, 0.0))
        return np.mean(np.abs(pred - d.actual)), np.nanmean(right)

    base_tr, base_te = score(tr.proj_med.values, tr), score(te.proj_med.values, te)
    out.append(dict(lesson="none (model as posted)", param="", train_mae=base_tr[0], test_mae=base_te[0], test_right=base_te[1]))
    # 1) move the number toward the book line by weight w (the one lesson that held up in the season backtest)
    best = min(np.arange(0, 0.91, .1), key=lambda w: score(tr.line + (1 - w) * (tr.proj_med - tr.line), tr)[0])
    s = score((te.line + (1 - best) * (te.proj_med - te.line)).values, te)
    out.append(dict(lesson="move toward book line", param=f"{best:.0%} of the way", train_mae=score((tr.line + (1 - best) * (tr.proj_med - tr.line)).values, tr)[0],
                    test_mae=s[0], test_right=s[1]))
    # 2) per-market bias seen today
    b = tr.groupby("market").apply(lambda d: (d.actual - d.proj_med).median(), include_groups=False)
    pr = te.proj_med + te.market.map(b).fillna(0)
    s = score(pr.values, te)
    out.append(dict(lesson="per-market bias from today's early games", param=", ".join(f"{k} {v:+.1f}" for k, v in b.items()),
                    train_mae=np.nan, test_mae=s[0], test_right=s[1]))
    # 3) per-position-role: receivers whose team trailed big beat projections? (script lesson) -> only descriptive here
    R = pd.DataFrame(out)
    R["kept"] = (R.test_mae < base_te[0] - 0.25) & (R.test_right >= base_te[1] - 0.005)
    R.loc[0, "kept"] = False
    R["n_train"], R["n_test"] = len(tr), len(te)
    return R


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--week", type=int, default=13)
    ap.add_argument("--date", required=True)
    ap.add_argument("--apply-to", nargs="*", default=[])
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    s, w = a.season, a.week
    g = PL.games()
    day = g[(g.season == s) & (g.gameday.astype(str) == a.date)]
    lf = GRV.LESSONS / f"{s}_wk{w:02d}_graded.csv"
    E = pd.read_csv(lf)
    E = E[E.game_id.isin(day.game_id)]
    done = sorted(E.game_id.unique())
    early = set(day[day.gametime.astype(str) < "16:00"].game_id)
    od = Path(a.out or ROOT / f"research/game_reviews/{s}_wk{w:02d}")
    L = [f"# Game day {a.date}: coverage, breakouts, read accuracy, lessons", "",
         f"Games graded: {len(done)} ({', '.join(x[8:] for x in done)}). Research only; one day is a small sample.", ""]

    # 1) hit rates
    lr = E[E.source.isin(["learning_loop_live_reads", "retro_reads_pregame_inputs"]) & E.played.astype(bool)]
    L += ["## How often the pre-game reads were right", "", "| game | props | right side of line | closer than the line | step-ups hit | card AGREE hit | card DISAGREE hit |", "|---|---|---|---|---|---|---|"]
    cf = E[E.source == "sunday_card_flags"]

    def frac(x):
        x = x.dropna()
        return f"{int(x.sum())}/{len(x)}" if len(x) else "-"
    for gid in done:
        x, c = lr[lr.game_id == gid], cf[cf.game_id == gid]
        su = x[x.side.notna()]
        tag = " (retro)" if (x.source == "retro_reads_pregame_inputs").any() else ""
        L.append(f"| {gid[8:]}{tag} | {len(x)} | {x.proj_side_right.mean():.0%} | {x.proj_closer_than_line.mean():.0%} | {frac(su.read_hit)} | "
                 f"{frac(c[c.action.str.upper().str.startswith('AGREE')].read_hit)} | {frac(c[c.action.str.upper().str.startswith('DISAGREE')].read_hit)} |")
    su = lr[lr.side.notna()]
    L.append(f"| **all** | {len(lr)} | **{lr.proj_side_right.mean():.0%}** | {lr.proj_closer_than_line.mean():.0%} | {frac(su.read_hit)} | "
             f"{frac(cf[cf.action.str.upper().str.startswith('AGREE')].read_hit)} | {frac(cf[cf.action.str.upper().str.startswith('DISAGREE')].read_hit)} |")
    by = lr.groupby("market").proj_side_right.agg(["mean", "count"])
    L += ["", "By market: " + "; ".join(f"{m} {r['mean']:.0%} of {int(r['count'])}" for m, r in by.iterrows()) + ".",
          "Right side of line = our pre-game number was above the line and the player went over, or below and went under. "
          "50% is a coin flip; about 52.4% is break-even at -110."]

    # 2) breakouts
    bo = lr[lr.market.isin(["rec_yds", "rush_yds"]) & (lr.actual >= np.maximum(lr.line * 1.5, lr.line + 15))].sort_values("actual", ascending=False)
    L += ["", "## Breakout games (RB/WR/TE, cleared the line by 50%+ and 15+ yards)", "", "| game | player | market | line | our number | actual | why (play-by-play) |", "|---|---|---|---|---|---|---|"]
    for r in bo.itertuples():
        L.append(f"| {r.game_id[8:]} | {r.player} | {r.market} | {r.line:g} | {r.proj_med:.1f} | {r.actual:g} | {str(r.reasons).replace(';', ', ')} |")
    beat = lr[lr.actual > lr.proj_med]
    L.append(f"\n{len(beat)} of {len(lr)} props finished above our number; {len(bo)} were breakouts. "
             f"We had the over side on {int((bo.proj_med > bo.line).sum())} of the {len(bo)} breakouts; step-ups fired on {int(bo.side.notna().sum())}.")

    # 3) coverage proxy
    dv = defenders(s, done)
    if len(dv):
        dbs = dv[dv.pos.isin(DB)].sort_values(["yds_allowed", "big_plays_allowed"], ascending=False)
        L += ["", "## Who got beat in coverage (cornerbacks and safeties, PROXY)", "",
              "Credited to the defender named on the play (tackler on a catch, defender on an incompletion). Not the true coverage "
              "assignment: a safety who tackles after a busted coverage elsewhere gets the yards, and touchdown catches name nobody.", "",
              "| game | team | defender | pos | plays credited | catches | yards | 20+ yd catches | incompletions | receivers |", "|---|---|---|---|---|---|---|---|---|---|"]
        for r in dbs.head(15).itertuples():
            L.append(f"| {r.game_id[8:]} | {r.team} | {r.defender} | {r.pos} | {r.plays} | {int(r.catches_allowed)} | {r.yds_allowed:g} | {int(r.big_plays_allowed)} | {int(r.pbu_or_incomplete)} | {r.receivers} |")
        L += ["", "Best in coverage (most incompletions credited, fewest yards): " + "; ".join(
            f"{r.defender} ({r.team}) {int(r.pbu_or_incomplete)} inc, {r.yds_allowed:g} yds" for r in
            dv[dv.pos.isin(DB)].sort_values(["pbu_or_incomplete", "yds_allowed"], ascending=[False, True]).head(5).itertuples())]
        dv.to_csv(od / f"defenders_{a.date}.csv", index=False)

    # 4) misses and lessons
    miss = lr[lr.proj_side_right == 0].reasons.fillna("").str.split(";").explode()
    miss = miss[~miss.str.startswith(("volume_", "efficiency_", "redzone_")) & miss.ne("")].value_counts().head(8)
    L += ["", "## What the misses had in common", ""] + [f"- {k.replace('_', ' ')}: {v}" for k, v in miss.items()]
    R = lesson_test(E, early)
    L += ["", "## Lessons, checked out of sample", "",
          f"Fit on the early games ({R.n_train.iloc[0]} props), scored on the late games ({R.n_test.iloc[0]} props) that never informed the fit. "
          "Kept only if the late-game error drops by 0.25+ and the right-side rate does not fall.", "",
          "| lesson | setting | late-game avg miss | late-game right side | kept |", "|---|---|---|---|---|"]
    for r in R.itertuples():
        L.append(f"| {r.lesson} | {r.param} | {r.test_mae:.2f} | {r.test_right:.0%} | {'yes' if r.kept else 'no'} |")
    R.to_csv(od / f"lessons_check_{a.date}.csv", index=False)

    # 5) apply to later games
    files = GRV.snapshot_reads(s, w)
    live = pd.read_csv(files["live_reads"]) if "live_reads" in files else pd.DataFrame()
    for gid in a.apply_to:
        x = live[live.game_id == gid].copy()
        if x.empty:
            L += ["", f"## {gid[8:]}: no pre-game reads to adjust"]; continue
        x["learned_med_pregame"] = x.learned_med
        kept = R[R.kept]
        note = "no lesson passed the held-out check, so the reads stay as posted"
        for r in kept.itertuples():
            if r.lesson == "move toward book line":
                wgt = float(r.param.split("%")[0]) / 100
                x["learned_med"] = x.line + (1 - wgt) * (x.learned_med - x.line)
                note = f"moved {wgt:.0%} toward the book line"
            if r.lesson.startswith("per-market bias"):
                bias = dict(kv.rsplit(" ", 1) for kv in r.param.split(", "))
                x["learned_med"] = x.learned_med + x.market.map(lambda m: float(bias.get(m, 0)))
                note += "; per-market bias added"
        x["side_now"] = np.where(x.learned_med > x.line, "over", "under")
        x["side_pregame"] = np.where(x.learned_med_pregame > x.line, "over", "under")
        x.to_csv(od / f"{gid}_reads_after_lessons.csv", index=False)
        flips = x[x.side_now != x.side_pregame]
        L += ["", f"## {gid[8:]} reads after today's lessons", "", f"Applied: {note}. {len(flips)} of {len(x)} props changed side.", "",
              "| player | market | line | number before | number now | side now | action as posted |", "|---|---|---|---|---|---|---|"]
        for r in x.sort_values(["market", "line"], ascending=[True, False]).itertuples():
            act = r.final_action if isinstance(r.final_action, str) else ""
            L.append(f"| {r.player} | {r.market} | {r.line:g} | {r.learned_med_pregame:.1f} | {r.learned_med:.1f} | {r.side_now} | {act} {'' if act != 'STEP_UP' else f'{r.bet_line:g}'} |")
    (od / f"DAY_{a.date}.md").write_text("\n".join(L) + "\n")
    print(od / f"DAY_{a.date}.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

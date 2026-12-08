"""Add Pro Football Reference contact / tackling / coverage numbers to each finished game's post-game review.

PFR advanced stats post 1-2 days after a game, so the same-night review is written first and this step fills
in a "Contact and coverage" section once the numbers exist. It also saves one row per player per game to
data/historical/postgame_lessons/<season>_wk<NN>_pfr.csv so the learning loop can read the "why" later.

    python -m postgame_review.contact_review [--season 2026] [--week N] [--redo]

What a section shows (research only, nothing changes a read):
  ball carriers : carries, yards before / after contact per carry, broken tackles, vs his own prior average
  receivers     : broken tackles after the catch, drops
  coverage      : defenders by yards allowed in coverage (targets, catches, yards, TDs, passer rating allowed)
  tackling      : missed tackles per defense
PFR does not chart who covered a receiver on routes that were not targeted, or blown coverages.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

from . import pfr_adv as P

ROOT = P.ROOT
OUT = ROOT / "research/game_reviews"
LESSONS = ROOT / "data/historical/postgame_lessons"
MARK = "## Contact and coverage (Pro Football Reference)"


def _prior(off: pd.DataFrame) -> pd.DataFrame:
    """Each player's yards after contact per carry and broken tackles per game over his earlier games (all stored seasons)."""
    o = off.sort_values(["pfr_player_id", "season", "week"]).copy()
    g = o.groupby("pfr_player_id")
    o["prior_carries"] = g.carries.transform(lambda x: x.fillna(0).shift(1).cumsum())
    o["prior_yaco"] = g.yaco.transform(lambda x: x.fillna(0).shift(1).cumsum())
    o["prior_yaco_per_carry"] = o.prior_yaco / o.prior_carries.replace(0, np.nan)
    return o


def week_rows(season: int, week: int) -> pd.DataFrame:
    seasons = [s for s in (season - 1, season) if P.newest("rush", s) is not None]
    off = _prior(pd.concat([P.offense_games(s) for s in seasons], ignore_index=True))
    off = off[(off.season == season) & (off.week == week)].assign(side="offense")
    de = P.defense_games(season)
    de = de[de.week == week].assign(side="defense")
    return pd.concat([off, de], ignore_index=True)


def section(gid: str, R: pd.DataFrame) -> str:
    o = R[(R.game_id == gid) & (R.side == "offense")].copy()
    d = R[(R.game_id == gid) & (R.side == "defense")].copy()
    if o.empty and d.empty:
        return ""
    L = [MARK, "",
         "Posted by nflverse 1-2 days after the game. Contact numbers say whether a runner's yards came from the line "
         "(before contact) or from him (after contact); coverage numbers say which defenders gave up yards when targeted.", ""]
    ru = o[o.carries.fillna(0) >= 5].sort_values("carries", ascending=False)
    if len(ru):
        L += ["**Ball carriers (5+ carries)**", "", "| player | team | carries | yds before contact / carry | yds after contact / carry | his prior after contact / carry | broken tackles (rush + rec) |",
              "|---|---|---:|---:|---:|---:|---:|"]
        for r in ru.itertuples():
            c = max(r.carries, 1)
            pr = "" if r.prior_yaco_per_carry != r.prior_yaco_per_carry else f"{r.prior_yaco_per_carry:.1f}"
            L.append(f"| {r.pfr_player_name} | {r.team} | {r.carries:g} | {r.ybc / c:.1f} | {r.yaco / c:.1f} | {pr} | "
                     f"{np.nansum([r.rush_brk, r.rec_brk]):g} |")
        L.append("")
    rc = o[(o.rec_brk.fillna(0) > 0) | (o.drops.fillna(0) > 0)].sort_values(["rec_brk", "drops"], ascending=False)
    if len(rc):
        L += ["**Receivers: broken tackles after the catch and drops**", "", "| player | team | broken tackles | drops |", "|---|---|---:|---:|"]
        L += [f"| {r.pfr_player_name} | {r.team} | {0 if r.rec_brk != r.rec_brk else r.rec_brk:g} | {0 if r.drops != r.drops else r.drops:g} |"
              for r in rc.head(10).itertuples()]
        L.append("")
    cv = d[d.cov_tgt.fillna(0) > 0].sort_values(["cov_yds", "cov_tgt"], ascending=False)
    if len(cv):
        L += ["**Coverage: defenders by yards allowed when targeted**", "", "| defender | defense | targets | catches | yards | TDs | passer rating allowed |",
              "|---|---|---:|---:|---:|---:|---:|"]
        L += [f"| {r.pfr_player_name} | {r.team} | {r.cov_tgt:g} | {r.cov_cmp:g} | {r.cov_yds:g} | {r.cov_td:g} | {r.cov_rating:.1f} |"
              for r in cv.head(8).itertuples()]
        L.append("")
    if len(d):
        t = d.groupby("team")[["missed_tackles", "tackles", "cov_tgt", "cov_yds"]].sum()
        L += ["**Tackling and coverage by defense**", "", "| defense | missed tackles | missed-tackle rate | coverage yds / target |", "|---|---:|---:|---:|"]
        for team, x in t.iterrows():
            L.append(f"| {team} | {x.missed_tackles:g} | {x.missed_tackles / max(x.missed_tackles + x.tackles, 1):.0%} | "
                     f"{x.cov_yds / max(x.cov_tgt, 1):.1f} |")
        L.append("")
    return "\n".join(L) + "\n"


def apply(season: int, week: int, redo: bool = False) -> list[str]:
    R = week_rows(season, week)
    msgs = []
    if R.empty:
        return [f"{season} wk{week}: PFR advanced stats not posted yet"]
    LESSONS.mkdir(parents=True, exist_ok=True)
    R.to_csv(LESSONS / f"{season}_wk{week:02d}_pfr.csv", index=False, float_format="%.3f")
    msgs.append(f"{season} wk{week}: {R.game_id.nunique()} games with PFR rows -> {LESSONS.name}/{season}_wk{week:02d}_pfr.csv")
    od = OUT / f"{season}_wk{week:02d}"
    for f in sorted(od.glob(f"{season}_{week:02d}_*.md")):
        gid = f.stem
        if gid not in set(R.game_id):
            msgs.append(f"{gid}: PFR not posted yet"); continue
        txt = f.read_text()
        if MARK in txt:
            if not redo:
                continue
            txt = re.sub(re.escape(MARK) + r".*?(?=\n## (?!Contact)|\Z)", "", txt, flags=re.S).rstrip() + "\n"
        f.write_text(txt.rstrip() + "\n\n" + section(gid, R))
        msgs.append(f"{gid}: contact and coverage section added")
    return msgs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--week", type=int, default=0, help="0 = every week that has a review folder")
    ap.add_argument("--redo", action="store_true")
    a = ap.parse_args(argv)
    weeks = [a.week] if a.week else sorted(int(p.name.split("wk")[1]) for p in OUT.glob(f"{a.season}_wk*") if p.is_dir())
    for w in weeks:
        for m in apply(a.season, w, a.redo):
            print(m)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

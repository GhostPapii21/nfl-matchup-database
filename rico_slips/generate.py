"""Slip generator in Rico's style (big alt-line SGP+ stacks), with better leg selection.

Rico's style (from his FanDuel slips, see README): 2-4 leg same-game blocks, stacked into 8-11 leg SGP+ slips, mostly
alt yardage rungs and alt receptions, plus anytime / 2+ / first-half TD legs.

What this generator changes (each rule is backed by a backtest in this repo, see README):
  1. Never take an over on a FADE player (engine median 15%+ under FanDuel's line): those overs lost 8-17%.
  2. Anchor on STEP UP players' alt-down rungs (anchor 3-leg slips hit 17/22 in the 12-05 backtest, small n).
  3. Leg floor: every yardage/receptions leg needs a read of >= MIN_P (default 0.70). Rico's slips die on legs near 50%.
  4. One leg per player (no Gibbs 1H TD + Gibbs 90+ double exposure to one injury or one bad game).
  5. TD legs: at most one per slip, anytime only, only when our TD model gives >= 45%. Never 2+ TD or 1st-half TD
     (2+ TD hits ~4-21% even for top backs; 1H TD tops out near 35%).
  6. No legs on players marked out/questionable (--inactive).
  7. Receptions rungs of 6+ only on STEP UP players. Rico's own history (history.py, Sep-Dec 2026): receptions
     6+ hit 8/18 (44%) vs 1-5 rungs 23/31; the 6+ miss showed up in 3 of 4 periods (Waddle 6+ killed two slips 12-06).
  Each leg also shows Rico's own record on that market and rung (out/history_nfl_rungs.csv), for context only.
A slip needs the full intelligence chain: SLIPS.md lists only picks marked ELIGIBLE in the game's stored run
(rico_slips/eligibility.py). The stacks this file builds are saved in RESEARCH_CANDIDATES.md and are not slips.
Prices: FanDuel's pregame alt ladders saved in pregame/direct_lines. The slip price shown is the product of leg prices;
FanDuel's real SGP price is usually SHORTER (they adjust for correlation and add margin). Check it in the app.
"""
from __future__ import annotations

import argparse
import itertools
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from rico_slips import prices as P
from rico_slips.boxscore import norm_name
from rico_slips.eligibility import slip_section
from rico_slips.common import HERE, action, dec, engine_medians, gap_rel, p_read, to_american
from rico_slips.history import rico_record, ticket_note
from rico_slips.td_model import predict_2026

MIN_P = 0.70
TD_MIN = 0.45
MAX_LEGS_SGP = 4
REC_HIGH_RUNG = 6   # receptions rungs at or above this need a STEP UP read (rule 7)
MIN_PRICE = -700     # no juice-dump legs (5+ yds at -1400): they add nothing to the payout


def candidate_legs(game: str, reads_dir: Path, before: datetime | None, inactive: set[str]) -> tuple[pd.DataFrame, dict]:
    snap = P.snapshot(game, before=before)
    if snap is None:
        raise SystemExit(f"no FanDuel snapshot for {game}")
    df = P.player_rows(snap)
    med = engine_medians(reads_dir, game)
    rows = []
    for (player, stat), _ in df[df.book == "fanduel"].groupby(["player", "stat"]):
        if stat not in ("rec_yds", "rush_yds", "receptions") or norm_name(player) in inactive:
            continue
        main = P.fd_main(df, player, stat)
        if main is None:
            continue
        line = main[0]
        m = med.get((norm_name(player), stat))
        if stat == "receptions":
            # receptions reads are not backtested: no gap tilt (read = FanDuel de-vigged), action borrowed from rec yds
            ry = P.fd_main(df, player, "rec_yds")
            act = action(gap_rel(med.get((norm_name(player), "rec_yds")), ry[0] if ry else None))
            g = None
        else:
            g = gap_rel(m, line)
            act = action(g)
        for r in P.fd_ladder(df, player, stat).itertuples():
            if stat == "receptions" and r.line + 0.5 >= REC_HIGH_RUNG and act != "STEP_UP":
                continue
            p = p_read(r.be, g)
            rows.append(dict(game=game, player=player, stat=stat, rung=r.line, label=f"{int(r.line + 0.5)}+",
                             american=r.american, be=round(r.be, 3), p=round(p, 3), edge=round(p - r.be, 3),
                             main_line=line, engine_median=m, gap=None if g is None else round(g, 3), action=act,
                             validated=stat != "receptions", rung_vs_line=round(r.line - line, 1)))
    meta = dict(game=game, snapshot_utc=snap["retrieved_utc"], commit=snap["_commit"])
    return pd.DataFrame(rows), meta


def best_block(c: pd.DataFrame, n: int, target: float, min_p: float, used: set[str], step: float = 0.04) -> pd.DataFrame:
    """Rico-style block: exactly n legs (one per player) whose price product is at least `target` (American),
    chosen to maximise our chance of hitting at that price (DP over players x legs x log-price buckets)."""
    import math
    c = c[(c.action != "FADE") & (c.action != "NO_READ") & (c.p >= min_p) & (c.american >= MIN_PRICE) & ~c.player.isin(used)]
    if c.empty:
        return c
    c = c.assign(ld=c.american.map(lambda a: math.log(dec(a))), lp=c.p.map(math.log))
    tgt = math.log(dec(target))
    nb = int(tgt / step) + 1                     # bucket nb = "target reached"
    dp = {(0, 0): (0.0, ())}
    for _, g in c.groupby("player"):
        new = dict(dp)
        for (k, b), (lp, legs) in dp.items():
            if k == n:
                continue
            for r in g.itertuples():
                nb2 = min(nb, b + int(round(r.ld / step)))
                key = (k + 1, nb2)
                val = lp + r.lp
                if key not in new or val > new[key][0]:
                    new[key] = (val, legs + (r.Index,))
        dp = new
    best = dp.get((n, nb))
    return c.loc[list(best[1])] if best else c.iloc[0:0]


def pick_sgp(c: pd.DataFrame, n: int, min_p: float, used: set[str], max_odds: float | None = None) -> pd.DataFrame:
    """Best n legs: drop FADE overs and NO_READ, enforce floor, one leg per player, anchors first."""
    # anchors = STEP UP players' alt-down rungs (main line down to line-20), the 17/22 slip family in the 12-05 backtest
    c = c[(c.action == "STEP_UP") & c.validated & (c.p >= min_p) & (c.american >= MIN_PRICE)
          & (c.rung_vs_line <= 0) & (c.rung_vs_line >= -20)]
    c = c.assign(anchor=True)
    # per player keep the rung that best trades hit chance for price: highest p*dec (EV) among rungs above the floor
    c = c.assign(ev=c.p * c.american.map(dec) - 1).sort_values(["anchor", "ev", "p"], ascending=[False, False, False])
    out, players = [], set()
    for r in c.itertuples():
        if r.player in players or r.player in used:
            continue
        out.append(r._asdict())
        players.add(r.player)
        if len(out) == n:
            break
    return pd.DataFrame(out)


def td_candidates(games: list[str], week: int, inactive: set[str]) -> pd.DataFrame:
    td = predict_2026(week)
    teams = {t for g in games for t in g.split("_")[2:]}
    td = td[td.team.isin(teams) & ~td.full_name.map(lambda s: norm_name(str(s))).isin(inactive)]
    return td.assign(ok=td.p_anytime >= TD_MIN,fair_american=td.p_anytime.map(lambda p: to_american(1 / p)))


def slip_summary(legs: pd.DataFrame) -> dict:
    d = float(legs.american.map(dec).prod())
    p = float(legs.p.prod())
    return dict(legs=len(legs), price_if_independent=to_american(d), our_chance=round(p, 4),
                fair_price=to_american(1 / p) if p > 0 else None, ev_per_dollar_if_paid_full=round(p * d - 1, 3))


def render(name: str, legs: pd.DataFrame, note: str = "") -> str:
    s = slip_summary(legs)
    lines = [f"### {name}", f"{s['legs']} legs. Product of FanDuel leg prices **{s['price_if_independent']:+d}** "
             f"(FanDuel's SGP price will be shorter). Our chance **{s['our_chance']:.1%}** "
             f"(fair {s['fair_price']:+d}). Expected return per $1 at the product price: {s['ev_per_dollar_if_paid_full']:+.2f}.",
             "", "| game | player | leg | FanDuel | our chance | why | Rico's record here |", "|---|---|---|---|---|---|---|"]
    for r in legs.itertuples():
        stat = {"rec_yds": "rec yds", "rush_yds": "rush yds", "receptions": "receptions"}.get(r.stat, r.stat)
        why = {"STEP_UP": f"STEP UP: engine {r.engine_median:.0f} vs line {r.main_line}",
               "AGREE": f"AGREE: engine {r.engine_median:.0f} vs line {r.main_line}, safe rung"}.get(r.action, r.action)
        if not r.validated:
            why += " (receptions read not backtested)"
        lines.append(f"| {r.game[8:]} | {r.player} | {r.label} {stat} | {int(r.american):+d} | {r.p:.0%} | {why} | "
                     f"{rico_record(r.stat, r.rung + 0.5)} |")
    if note:
        lines += ["", note]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", nargs="+", default=["2026_13_HOU_PIT", "2026_13_DAL_SEA"])
    ap.add_argument("--week", type=int, default=13)
    ap.add_argument("--reads-dir", default=str(HERE / "data" / "reads_w13"))
    ap.add_argument("--before", default=None, help="ISO UTC; snapshot cutoff (default: each game's kickoff)")
    ap.add_argument("--inactive", nargs="*", default=[])
    ap.add_argument("--min-p", type=float, default=MIN_P, help="leg floor for the anchor slip")
    ap.add_argument("--style-min-p", type=float, default=0.55, help="leg floor for Rico-style blocks")
    ap.add_argument("--legs", type=int, default=4, help="legs per Rico-style same-game block")
    ap.add_argument("--target", type=int, default=250, help="minimum American price per block")
    ap.add_argument("--out", default=str(HERE / "out"))
    ap.add_argument("--structure", choices=["current", "pods_222", "pods_221"], default="current",
                    help="pods_222 / pods_221: two legs per game across three games, priced on shared DOOE trials "
                         "(rico_slips/pods.py). Option only until it beats current in research/slip_pods_2026-12-21.")
    ap.add_argument("--trials-dir", default=None, help="dir with <game>.V4_full.npz (DOOE slate --keep) or <game>.npz")
    ap.add_argument("--slip-target", type=int, default=800, help="pods: minimum American price for the whole slip")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    before = datetime.fromisoformat(a.before).replace(tzinfo=timezone.utc) if a.before else None
    # Mandatory Ghost6 recall: receipts in <out>/ghost6_recall/; the reads dir must be newer than the
    # previous week's finals (stale reads -> RESEARCH_ONLY); BLOCKED games get no slips.
    from ghost6.recall import allowed, guard
    a.games = allowed(guard("rico_slips.generate", a.games, before, inputs={"reads_dir": a.reads_dir}, out_dir=out))
    if not a.games:
        print("No slips: every requested game is BLOCKED by mandatory recall (see ghost6_recall receipts).")
        return 3
    inactive = {norm_name(x) for x in a.inactive}
    if a.structure != "current":
        return pod_main(a, before, inactive, out)
    allc, metas, md = [], [], [f"# Research candidates in Rico's style ({datetime.now(timezone.utc):%Y-%m-%d %H:%MZ})", "",
                             "**Not a slip.** These stacks skip the projection, opportunity, script, exposure and price checks. The slip decision is in SLIPS.md.", ""]
    sgps = {}
    for g in a.games:
        c, meta = candidate_legs(g, Path(a.reads_dir), before, inactive)
        metas.append(meta)
        allc.append(c)
        used: set[str] = set()
        anchor = pick_sgp(c, 3, a.min_p, used)
        big = best_block(c, a.legs, a.target, a.style_min_p, used)
        if big.empty:
            big = best_block(c, a.legs - 1, a.target, a.style_min_p, used)
        sgps[g] = big
        md += [f"## {g[8:].replace('_', ' @ ')}  (FanDuel snapshot {meta['snapshot_utc'][:16]}Z)", ""]
        if len(anchor) >= 2:
            md += [render(f"{g[8:]} anchor (STEP UP players' alt-down rungs only)", anchor), ""]
        else:
            md += ["_No anchor slip: fewer than two STEP UP players with an alt-down rung at a 70%+ read._", ""]
        if len(big):
            md += [render(f"{g[8:]} Rico-style SGP ({len(big)} legs, priced to about {a.target:+d} or longer, "
                          f"highest hit chance at that price)", big), ""]
    if len(a.games) > 1 and all(len(v) for v in sgps.values()):
        combo = pd.concat(sgps.values())
        md += ["## Two-game SGP+ (both blocks above, stacked like Rico's big slips)", "",
               render(f"SGP+ {len(combo)} legs", combo), ""]
    td = td_candidates(a.games, a.week, inactive)
    md += ["## Optional TD leg (max ONE per slip, anytime only)", "",
           "FanDuel TD prices are not saved here, so compare our fair price to the app. Only add it if FanDuel pays MORE than fair.", "",
           "| player | team | our anytime TD chance | fair price | our 2+ TD chance | allowed as a leg? |", "|---|---|---|---|---|---|"]
    for r in td.head(6).itertuples():
        md.append(f"| {r.full_name} | {r.team} | {r.p_anytime:.0%} | {r.fair_american:+d} | {r.p_2plus:.0%} | "
                  f"{'yes, if FanDuel pays more than fair' if r.ok else 'no (under 45%)'} |")
    md += ["", ticket_note(a.legs), "", "Rules used: no FADE overs, anchor legs read >= {:.0%}, style legs >= 55%, one leg per player, STEP UP alt-downs as anchors, "
           "no 2+ TD / 1st-half TD legs, max one TD leg, receptions 6+ only on STEP UP players. Every alt rung at FanDuel is priced 3-7 points above its real "
           "hit rate, so the expected return stays negative: these slips are built to HIT more often, not to be +EV."
           .format(a.min_p)]
    pd.concat(allc).to_csv(out / "candidate_legs.csv", index=False)
    section, tickets = slip_section(a.games)
    (out / "RESEARCH_CANDIDATES.md").write_text("\n".join(md) + "\n")
    (out / "SLIPS.md").write_text("\n".join(["# Slip decision", "", *section]) + "\n")
    (out / "meta.json").write_text(json.dumps(metas, indent=1))
    (out / "tickets.json").write_text(json.dumps({"result": "PICKS" if tickets else "ABSTAINED", "tickets": tickets}, indent=1) + "\n")
    print("\n".join(section + md))


def pod_main(a, before, inactive, out: Path) -> int:
    """2+2+2 / 2+2+1 pod slips: Python prices every pod on shared trials; this only lays them out."""
    from rico_slips import pods as PD
    if not a.trials_dir:
        raise SystemExit("--structure pods_* needs --trials-dir (run engines.dooe.slate with --keep first)")
    from engines.spatial.data import player_names
    names = player_names()
    sizes = PD.STRUCTURES[a.structure]
    leg_t = PD.per_leg_target(a.slip_target, sum(sizes))
    pods, allc, metas, notes = {}, [], [], []
    for g in a.games:
        f = next((p for p in (Path(a.trials_dir) / f"{g}.V4_full.npz", Path(a.trials_dir) / f"{g}.npz") if p.exists()), None)
        if f is None:
            notes.append(f"{g}: no trials file, skipped (no pod without shared simulations)")
            continue
        tr = PD.load_trials(f, names)
        c, meta = candidate_legs(g, Path(a.reads_dir), before, inactive)
        c = c.assign(key=c.player.map(norm_name))
        metas.append(meta)
        allc.append(c)
        pods[g] = {"2": PD.best_pod(c, tr, 2, leg_t ** 2, a.style_min_p), "1": PD.best_pod(c, tr, 1, leg_t, a.style_min_p)}
    slips = PD.assemble(pods, a.structure)
    md = [f"# Pod research candidates {a.structure} ({datetime.now(timezone.utc):%Y-%m-%d %H:%MZ})", "",
          "**Not a slip.** Pods skip the intelligence-chain eligibility gate (rico_slips/eligibility.py); a slip needs it.", "",
          f"Two legs per game, slip priced to {a.slip_target:+d} or longer. Joint chances come from shared simulated "
          "games (DOOE trials), not from multiplying legs inside a game. Games are multiplied with each other.", ""]
    for i, s in enumerate(slips, 1):
        md += [PD.render(s, f"Slip {i}: {' + '.join(g[8:] for g in s['games'])}"), ""]
    if not slips:
        md += ["_Not enough games with a pod at this price for one slip._", ""]
    md += [f"- {n}" for n in notes]
    md += ["", "Research option. The default generator stays `--structure current` until the pod backtest says otherwise "
           "(research/slip_pods_2026-12-21/README.md). FanDuel's SGP+ price will be shorter than the product shown."]
    if allc:
        pd.concat(allc).to_csv(out / "candidate_legs.csv", index=False)
    (out / "POD_RESEARCH_CANDIDATES.md").write_text("\n".join(md) + "\n")
    (out / "meta.json").write_text(json.dumps(metas, indent=1))
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

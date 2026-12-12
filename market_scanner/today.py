"""Daily bet card from the freshest saved quotes (deliverable 4). Recommends only; never places a bet.

  python -m market_scanner.today [--bankroll 100] [--now 2026-12-06T15:00:00Z]

Uses data/odds_history/clean (rebuild first with `python -m data_ingest.odds_history.build` for fresh quotes).
For each game not yet kicked off, every soft-book quote from its LATEST saved snapshot is priced against the freshest
Pinnacle pair (<= 180 min older). Output: market_scanner/out/bet_card_<date>.{csv,md}.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from market_scanner import scan
from market_scanner.replay import load_quotes

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "market_scanner" / "out"


def card(now: str, bankroll: float):
    q = load_quotes()
    q = q[(q.kickoff_utc > now) & (q.snapshot_utc <= now)]
    sharp = scan.sharp_pairs(q)
    soft = scan.soft_quotes(q)
    # latest snapshot per book x game only (a quote that has since been replaced is not on offer)
    last = soft.groupby(["game_id", "book"]).snapshot_utc.transform("max")
    soft = soft[soft.snapshot_utc == last]
    priced = scan.price_quotes(soft, sharp)
    c = scan.bet_card(priced, bankroll) if not priced.empty else priced
    return priced, c


def to_md(c: pd.DataFrame, priced: pd.DataFrame, now: str, bankroll: float) -> str:
    lines = [f"# Bet card (research only, for human approval)", "",
             f"Built {now}. Bankroll {bankroll:g} units, 0.25 Kelly, 2% cap. Threshold +{scan.EV_THRESHOLD:.0%} EV under "
             "every de-vig method (multiplicative, power, Shin) vs Pinnacle. Nothing is placed automatically.", "",
             f"Quotes priced: {len(priced)} across {priced.game_id.nunique() if len(priced) else 0} games. "
             f"Flags: {len(c)}.", ""]
    if c.empty:
        return "\n".join(lines + ["No quote clears the threshold."]) + "\n"
    validated = c[c.method != "keynumber_reprice"]
    unvalidated = c[c.method == "keynumber_reprice"]
    lines += _table(validated)
    if len(unvalidated):
        lines += ["", "## Not yet validated: soft line differs from Pinnacle's, repriced with the key-number model", "",
                  "In the 2026 replay these lost (44 graded, 36% won, ROI -28%, CI -57% to +1%). Shown for tracking only."]
        lines += [""] + _table(unvalidated)
    lines += ["", "Re-check every price before acting: saved quotes can be hours old, and the edge is usually a soft "
              "book that has not moved yet."]
    return "\n".join(lines) + "\n"


def _table(c: pd.DataFrame) -> list[str]:
    lines = ["| Game | Kickoff (UTC) | Market | Pick | Book | Price | Fair win % | EV | Stake | Quote time (UTC) | Why |",
              "|---|---|---|---|---|---:|---:|---:|---:|---|---|"]
    for r in c.itertuples():
        away, home = r.game_id.split("_")[2:4]
        team = {"home": home, "away": away}.get(r.selection, r.selection)
        pick = team if not isinstance(r.player, str) else f"{r.player} {r.selection}"
        if r.market != "moneyline":
            pick += f" {r.line:g}"
        fair = r.p_win / (1 - r.p_push) if r.p_push < 1 else r.p_win
        lines.append(f"| {r.game_id} | {r.kickoff_utc[5:16]} | {r.market} | {pick} | {r.book} | {int(r.american):+d} | "
                     f"{fair:.1%} | {r.ev:+.1%} | {r.stake:.2f} | {r.snapshot_utc[5:16]} | {r.reasoning} |")
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--now", default=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    ap.add_argument("--bankroll", type=float, default=100.0)
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    priced, c = card(a.now, a.bankroll)
    tag = a.now[:10]
    c.to_csv(OUT / f"bet_card_{tag}.csv", index=False)
    (OUT / f"bet_card_{tag}.md").write_text(to_md(c, priced, a.now, a.bankroll))
    print((OUT / f"bet_card_{tag}.md").read_text())


if __name__ == "__main__":
    main()

"""One Sunday card: (1) every scanner flag with its exact line, (2) only the flags the model agrees with,
(3) strong reads where Pinnacle and the model lean the same way (alt rungs priced), (4) rough 2+ TD reads,
(5) weather note. Research only; nothing is placed.

  python -m combined_card.sunday --feed-dir <dir> --rbg <csv> --matchup <csv> [--td J.Gibbs=30.25 ...] [--now ...]
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from combined_card import build as B
from combined_card import strong as S
from combined_card import td_reads as T

ROOT = Path(__file__).resolve().parents[1]
MK = {"player_receptions": "Receptions", "player_receiving_yards": "Receiving yards",
      "player_rushing_yards": "Rushing yards", "spread": "Spread", "moneyline": "Moneyline", "total": "Game total"}


def flag_table(c: pd.DataFrame) -> list[str]:
    L = ["| Kickoff ET | Game | Player (pos) | Market | Bet | Best book and price | FanDuel | Pinnacle fair | EV | Model | Read |",
         "|---|---|---|---|---|---|---|---:|---:|---:|---|"]
    for r in c.itertuples():
        away, home = r.game_id.split("_")[2:4]
        if isinstance(r.player, str):
            who = f"{r.player} ({r.pos})" if isinstance(r.pos, str) else r.player
            bet = f"{r.selection.capitalize()} {r.line:g}"
        else:
            who = "-"
            team = {"home": home, "away": away}.get(r.selection, r.selection)
            bet = team if r.market == "moneyline" else f"{team} {r.line:+g}" if r.market == "spread" else f"{r.selection} {r.line:g}"
        model = "-" if r.p_model is None or pd.isna(r.p_model) else f"{r.p_model:.0%}"
        read = r.read + ("" if r.validated_method else " (unvalidated spread re-price)")
        if getattr(r, "engines_split", False):
            read += ", engines split"
        L.append(f"| {B._et(r.kickoff_utc)} | {away}@{home} | {who} | {MK.get(r.market, r.market)} | {bet} | "
                 f"{r.best_book} {int(r.best_price):+d} | {r.fanduel if isinstance(r.fanduel, str) else '-'} | "
                 f"{r.fair_pinnacle:.1%} | {r.best_ev:+.1%} | {model} | {read} |")
    return L + [""]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--now", default=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    ap.add_argument("--feed-dir", required=True)
    ap.add_argument("--rbg")
    ap.add_argument("--matchup")
    ap.add_argument("--td", nargs="*", default=[])
    ap.add_argument("--weather-note", default="")
    ap.add_argument("--out", default=str(ROOT / "combined_card" / "out"))
    a = ap.parse_args(argv)
    models = B.Models(Path(a.feed_dir), a.rbg and Path(a.rbg), a.matchup and Path(a.matchup), None)
    c = B.build(a.now, models)
    s = S.strong(a.now, models)
    tag = pd.Timestamp(a.now).tz_convert("America/New_York").strftime("%Y-%m-%d_%H%MET")
    bb = sorted(b for b in models.feed_built if b)
    built = f"{B._et(bb[0])} to {B._et(bb[-1])} ET" if bb else "unknown"
    L = [f"# Sunday card, prices as of {B._et(a.now)} ET (research only, for human approval)", "",
         f"Engines built {built}. Scanner flag = soft-book price with EV >= +2% vs Pinnacle no-vig under all three "
         "de-vig methods. Model = sim_v7 MC + spatial chance the bet wins. AGREE 53%+, DISAGREE 47% or less.", "",
         "Backtest of the model column on 100 past flags: DISAGREE lost (25 bets, -25%), AGREE broke even (49 bets, "
         "+0.5%). Not significant. Use DISAGREE as a skip; don't size up on AGREE.", "",
         "## 1. Every flag, exact line", ""] + flag_table(c)
    agree = c[(c.read == "AGREE") & c.validated_method]
    L += ["## 2. Model agrees (best price first)", ""] + flag_table(agree.sort_values("best_ev", ascending=False))
    L += S.to_md(s, a.now)
    if a.td:
        d = T.reads({k: float(v) for k, v in (x.split("=") for x in a.td)})
        L += ["## 4. Two-plus touchdown reads (rough, not validated)", "",
              "Season TD rate scaled by today's Pinnacle implied team total. Two versions bracket it because neither is "
              "calibrated (2026 walk-forward: raw runs high at the top, shrunk runs low). sim_v7's TD model fails its "
              "own calibration check. No book TD prices are saved, so compare these fair odds with the app: only a price "
              "longer than the HIGH end is worth a look.", "",
              "| Player | TDs / games | Implied team total today | 1+ TD | 2+ TDs | Fair odds for 2+ |", "|---|---|---:|---|---|---|"]
        for r in d.itertuples():
            L.append(f"| {r.player} ({r.team}) | {r.tds} / {r.games} | {r.implied_total_today} | {r.p1_low:.0%} to {r.p1_high:.0%} | "
                     f"{r.p2_low:.0%} to {r.p2_high:.0%} | {T.fair_american(r.p2_high)} to {T.fair_american(r.p2_low)} |")
        L.append("")
    if a.weather_note:
        L += ["## 5. Weather", "", Path(a.weather_note).read_text().strip(), ""]
    L += ["Re-check every price before acting. Stakes on the flag CSV are 0.25 Kelly, capped at 2% of bankroll."]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    c.to_csv(out / f"flags_{tag}.csv", index=False)
    s.to_json(out / f"strong_reads_{tag}.json", orient="records", indent=1)
    (out / f"sunday_card_{tag}.md").write_text("\n".join(L) + "\n")
    print(out / f"sunday_card_{tag}.md")


if __name__ == "__main__":
    main()

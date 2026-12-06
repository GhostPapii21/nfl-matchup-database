"""Strong reads: Pinnacle and our player models lean the same way on a prop, with every line FanDuel posts for it.

  python -m combined_card.strong --feed-dir <engine_feed dir> [--rbg <rbg csv>] [--now ...] [--out combined_card/out]

For each player prop Pinnacle lists (receptions, receiving yards, rushing yards), at its latest snapshot:
  * Pinnacle fair chance of the side (multiplicative no-vig) at Pinnacle's line
  * model chance of the same side (sim_v7 MC + spatial blend, as in combined_card.build)
Strong read = Pinnacle gives the side >= 52.5% AND the model gives it >= 58%.
Each strong read is then priced at every line on offer:
  * main line: best soft-book price at Pinnacle's line
  * FanDuel alt rungs (X+ receiving/rushing yards, receptions ladders), over side only (FanDuel posts no alt unders).
    Fair chance at a rung = Pinnacle's fair chance at its own line, carried to the rung by the model's shape:
      rung above the line: p_pin * P_model(> rung) / P_model(> line)
      rung below the line: 1 - (1 - p_pin) * P_model(< rung) / P_model(< line)
    This is market-anchored, but the shape step has not been validated on alt rungs (the parlay-reads backtest found
    FanDuel alt overs overpriced by 3-7 points on average), so treat alt EVs as estimates.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd


from betmath import odds as bo
from combined_card.build import Models, _et
from market_scanner.replay import load_quotes
from market_scanner.scan import norm_player

ROOT = Path(__file__).resolve().parents[1]
PIN_SIDE, MODEL_SIDE = 0.525, 0.58
ALT = {"player_receiving_yards": "alt_receiving_yards", "player_rushing_yards": "alt_rushing_yards"}
LABEL = {"player_receptions": "receptions", "player_receiving_yards": "receiving yards",
         "player_rushing_yards": "rushing yards"}


def _ev(p, a):
    return p * (bo.american_to_decimal(a) - 1) - (1 - p)


def fd_alt_rows(game_id: str, player_key: str, market: str) -> list[tuple[float, int]]:
    f = ROOT / "pregame" / "direct_lines" / f"{game_id}.json"
    if not f.exists() or market not in ALT:
        return []
    d = json.loads(f.read_text())
    return [(float(r["line"]), int(r["american"])) for r in d["rows"]
            if r["book"] == "fanduel" and r["market"] == ALT[market] and r.get("side") == "Over"
            and norm_player(r.get("player")) == player_key and r.get("american") is not None]


def strong(now: str, models: Models) -> pd.DataFrame:
    q = load_quotes()
    q = q[(q.kickoff_utc > now) & (q.snapshot_utc <= now) & q.player.notna() & q.market.isin(list(LABEL))]
    q = q[q.snapshot_utc == q.groupby("game_id").snapshot_utc.transform("max")].copy()
    q["pkey"] = q.player.map(norm_player)
    pin = q[(q.book == "pinnacle") & (q.alt != True)]  # noqa: E712
    out = []
    for (gid, mk, pk), g in pin.groupby(["game_id", "market", "pkey"]):
        for line, gl in g.groupby("line"):
            o, u = gl[gl.selection == "over"], gl[gl.selection == "under"]
            if len(o) != 1 or len(u) != 1:
                continue
            p_over = bo.devig_multiplicative([bo.implied_prob(o.american.iloc[0]), bo.implied_prob(u.american.iloc[0])])[0]
            m = models.read(gid, pk, mk, float(line))
            po_m = m.get("p_over_blend")
            if po_m is None or m.get("p_mc") is None or m.get("p_sp") is None:
                continue                      # need both engines
            pl = models.feed.get((gid, pk)) or {}
            if pl.get("pos") == "QB":
                continue                      # sim under-models designed QB runs (parlay-reads finding)
            side = "over" if p_over >= 0.5 else "under"
            p_pin = p_over if side == "over" else 1 - p_over
            p_mod = po_m if side == "over" else 1 - po_m
            if p_pin < PIN_SIDE or p_mod < MODEL_SIDE:
                continue
            if m.get("p_rbg") is not None and (m["p_rbg"] if side == "over" else 1 - m["p_rbg"]) < 0.5:
                continue                      # RB workload model (best RB engine) disagrees
            soft = q[(q.game_id == gid) & (q.market == mk) & (q.pkey == pk) & (q.selection == side) & (q.line == line)
                     & ~q.book.isin(["pinnacle", "consensus", "open"])]
            best = soft.loc[soft.american.idxmax()] if len(soft) else None
            row = dict(game_id=gid, kickoff_utc=gl.kickoff_utc.iloc[0], player=gl.player.iloc[0], market=mk, side=side,
                       line=float(line), pinnacle=f"{int(o.american.iloc[0]):+d}/{int(u.american.iloc[0]):+d}",
                       p_pinnacle=p_pin, p_model=p_mod, p_mc=m.get("p_mc"), p_sp=m.get("p_sp"), p_rbg=m.get("p_rbg"),
                       med_mc=m.get("med_mc"), med_sp=m.get("med_sp"), med_rbg=m.get("med_rbg"),
                       best_book=None if best is None else best.book,
                       best_price=None if best is None else int(best.american),
                       best_ev=None if best is None else _ev(p_pin, best.american))
            rungs = []
            if side == "over":
                ladder = fd_alt_rows(gid, pk, mk)
                if mk == "player_receptions":
                    fdr = q[(q.game_id == gid) & (q.market == mk) & (q.pkey == pk) & (q.book == "fanduel") & (q.selection == "over")]
                    ladder = [(float(a), int(b)) for a, b in zip(fdr.line, fdr.american)]
                pm_line = po_m
                for r_line, price in sorted(set(ladder)):
                    pm_r = models.read(gid, pk, mk, r_line).get("p_over_blend")
                    if pm_r is None or pm_line in (0, 1):
                        continue
                    if r_line >= line:
                        fair = p_pin * pm_r / pm_line
                    else:
                        fair = 1 - (1 - p_pin) * (1 - pm_r) / (1 - pm_line)
                    rungs.append(dict(rung=r_line + 0.5, price=price, fair=float(np.clip(fair, 0, 1)),
                                      ev=_ev(float(np.clip(fair, 0, 1)), price)))
            row["fd_rungs"] = rungs
            out.append(row)
    return pd.DataFrame(out)


def to_md(s: pd.DataFrame, now: str) -> list[str]:
    L = ["## 3. Strong reads: Pinnacle and our model lean the same way", "",
         f"Pinnacle gives the side {PIN_SIDE:.1%}+ and our model {MODEL_SIDE:.0%}+. Alt rungs are FanDuel's X+ ladders, "
         "priced from Pinnacle's line with the model's shape (estimate; not yet validated on alt rungs). "
         "Shown: every row with a positive-EV price, then the 10 strongest with no edge in the price (full list in the json). Alt EVs above +10% are marked as tail estimates: our rec/rush tails are not calibrated that far out. Rushing rows also need the RB workload model on the same side; positive-EV rungs are bold. Needs both engines; QBs left out. No backtest yet on this filter, so this is a short list to look at, not a proven edge.", ""]
    if s.empty:
        return L + ["None today.", ""]
    s = s.assign(pos_ev=s.fd_rungs.map(lambda rs: any(x["ev"] > 0 for x in rs)) | (s.best_ev.fillna(-1) > 0))
    s = s.sort_values(["pos_ev", "p_model"], ascending=[False, False])
    s = pd.concat([s[s.pos_ev], s[~s.pos_ev].head(10)])
    L += ["| Kickoff ET | Player | Market | Side and line | Pinnacle (fair) | Model (MC / spatial / RB-G) | Best main price (EV) | FanDuel rungs: line+ price (fair, EV) |",
          "|---|---|---|---|---|---|---|---|"]
    for r in s.itertuples():
        away, home = r.game_id.split("_")[2:4]
        model = f"{r.p_model:.0%} (" + " / ".join("-" if v is None or pd.isna(v) else f"{v if r.side == 'over' else 1 - v:.0%}"
                                                  for v in (r.p_mc, r.p_sp, r.p_rbg)) + ")"
        best = "-" if not isinstance(r.best_book, str) else f"{r.best_book} {int(r.best_price):+d} ({r.best_ev:+.1%})"
        rungs = []
        for x in r.fd_rungs:
            t = f"{x['rung']:g}+ {x['price']:+d} ({x['fair']:.0%}, {x['ev']:+.0%})"
            rungs.append(t + " tail, untested" if x["ev"] > 0.10 else f"**{t}**" if x["ev"] > 0 else t)
        L.append(f"| {_et(r.kickoff_utc)} | {r.player} ({away}@{home}) | {LABEL[r.market]} | {r.side} {r.line:g} | "
                 f"{r.pinnacle} ({r.p_pinnacle:.0%}) | {model} | {best} | {'; '.join(rungs) or '-'} |")
    return L + [""]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--now", default=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    ap.add_argument("--feed-dir", required=True)
    ap.add_argument("--rbg")
    ap.add_argument("--out", default=str(ROOT / "combined_card" / "out"))
    a = ap.parse_args(argv)
    models = Models(Path(a.feed_dir), a.rbg and Path(a.rbg), None, None)
    s = strong(a.now, models)
    tag = pd.Timestamp(a.now).tz_convert("America/New_York").strftime("%Y-%m-%d_%H%MET")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    s.to_json(out / f"strong_reads_{tag}.json", orient="records", indent=1)
    (out / f"strong_reads_{tag}.md").write_text("\n".join(to_md(s, a.now)) + "\n")
    print((out / f"strong_reads_{tag}.md").read_text())


if __name__ == "__main__":
    main()

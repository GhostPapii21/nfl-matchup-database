"""Re-check an earlier bet card against the freshest saved quotes, and show one book's view.

  python -m market_scanner.recheck --card market_scanner/out/bet_card_2026-12-06.csv [--book fanduel]
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from market_scanner import today

ROOT = Path(__file__).resolve().parents[1]
KEY = ["game_id", "book", "market", "pkey", "selection"]


def recheck(old: pd.DataFrame, priced: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for r in old.itertuples():
        m = priced[(priced.game_id == r.game_id) & (priced.book == r.book) & (priced.market == r.market)
                   & (priced.selection == r.selection)
                   & ((priced.pkey == r.pkey) if isinstance(r.pkey, str) else priced.pkey.isna())]
        same = m[m.line == r.line]
        if len(same):
            n = same.iloc[0]
            status = "still flagged" if n.flag else ("edge gone" if n.ev < 0.02 else "suspicious")
            rows.append({**r._asdict(), "now_line": n.line, "now_price": n.american, "now_ev": n.ev,
                         "now_quote_utc": n.snapshot_utc, "status": status})
        elif len(m):
            n = m.iloc[(m.line - r.line).abs().argsort().iloc[0]]
            rows.append({**r._asdict(), "now_line": n.line, "now_price": n.american, "now_ev": n.ev,
                         "now_quote_utc": n.snapshot_utc, "status": "line moved" + (" (still flagged)" if n.flag else "")})
        else:
            rows.append({**r._asdict(), "status": "no current quote"})
    return pd.DataFrame(rows)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--card", required=True)
    ap.add_argument("--book", default="fanduel")
    ap.add_argument("--now", default=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    a = ap.parse_args(argv)
    priced, card = today.card(a.now, 100.0)
    old = pd.read_csv(a.card)
    rc = recheck(old, priced)
    out = ROOT / "market_scanner" / "out"
    rc.to_csv(out / f"recheck_{a.now[:13].replace(':', '')}.csv", index=False)
    print(rc[["game_id", "book", "market", "player", "selection", "line", "american", "ev", "now_line", "now_price", "now_ev",
              "now_quote_utc", "status"]].to_string())
    print("\nnew card flags:", len(card))
    bk = priced[priced.book == a.book].sort_values("ev", ascending=False)
    print(f"\n{a.book}: {len(bk)} quotes priced, {int(bk.flag.sum())} flagged, {int((bk.ev > 0).sum())} with EV > 0")
    print(bk.head(15)[["game_id", "market", "player", "selection", "line", "american", "p_win", "ev", "method", "snapshot_utc"]].to_string())
    card.to_csv(out / f"bet_card_{a.now[:13].replace(':', '')}.csv", index=False)
    (out / f"bet_card_{a.now[:13].replace(':', '')}.md").write_text(today.to_md(card, priced, a.now, 100.0))


if __name__ == "__main__":
    main()

"""Closing line value (shadow). Logs priced legs/slips, then grades against closing quotes.

Price CLV   = bet decimal / closing decimal (same book side, same line) - 1
No-vig CLV  = closing no-vig fair p - implied p of the bet price (prob points); EV at close = fair_p * bet decimal - 1
Both are "unknown" (never zero) when closing prices are missing or the line moved off the bet line.
Closing quotes: a pregame/direct_lines snapshot at/near kickoff (e.g. git show <last commit before kickoff>:path).

  python -m research.slip_generator.clv --log research/slip_generator/clv_log/bets.jsonl --closing pregame/direct_lines/2026_15_*.json
"""
from __future__ import annotations

import argparse
import glob
import json
import subprocess
from pathlib import Path

from . import board
from .odds import implied, to_decimal

UNKNOWN = "unknown"


def log_slip(slip: dict, path: Path, logged_et: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps({"logged_et": logged_et, "slip_id": slip["slip_id"], "shadow": True,
                            "legs": [{k: l.get(k) for k in ("label", "game_id", "market", "player", "side", "line",
                                                           "best_book", "best_american", "kind")} for l in slip["legs"]]}) + "\n")


def leg_clv(bet_american, closing_american=None, closing_fair_p=None) -> dict:
    out = {"price_clv": UNKNOWN, "novig_clv_pp": UNKNOWN, "ev_at_close": UNKNOWN}
    if bet_american is None:
        return out
    if closing_american is not None:
        out["price_clv"] = round(to_decimal(bet_american) / to_decimal(closing_american) - 1, 5)
    if closing_fair_p not in (None, UNKNOWN):
        out["novig_clv_pp"] = round(float(closing_fair_p) - implied(bet_american), 5)
        out["ev_at_close"] = round(float(closing_fair_p) * to_decimal(bet_american) - 1, 5)
    return out


def slip_clv(leg_results: list) -> dict:
    """Slip-level: product of decimal ratios / fair probabilities; unknown if any leg is unknown."""
    if not leg_results or any(r["price_clv"] == UNKNOWN for r in leg_results):
        price = UNKNOWN
    else:
        x = 1.0
        for r in leg_results:
            x *= 1 + r["price_clv"]
        price = round(x - 1, 5)
    if not leg_results or any(r["ev_at_close"] == UNKNOWN for r in leg_results):
        ev = UNKNOWN
    else:
        x = 1.0
        for r in leg_results:
            x *= 1 + r["ev_at_close"]
        ev = round(x - 1, 5)
    return {"price_clv": price, "ev_at_close_independent": ev}


def grade(log_path: Path, closing_quotes: list) -> list:
    pairs = board.pair_markets(closing_quotes)
    idx = board.fair_lookup(pairs)
    out = []
    for line in Path(log_path).read_text().splitlines():
        rec = json.loads(line)
        legs = []
        for l in rec["legs"]:
            mk = board.leg_market(closing_quotes, idx, l, books={l.get("best_book")} if l.get("best_book") else None)
            close_am = mk.get("best_american")
            fair = mk["fair_p"]
            legs.append({"label": l["label"], "bet_american": l.get("best_american"), "closing_american": close_am if close_am is not None else UNKNOWN,
                         "closing_fair_p": fair, **leg_clv(l.get("best_american"), close_am, fair)})
        out.append({"slip_id": rec["slip_id"], "legs": legs, **slip_clv(legs)})
    return out


def snapshot_before(repo: Path, rel_path: str, before_utc: str) -> dict | None:
    """Closing snapshot from git history: the last committed version of a direct_lines file before kickoff."""
    sha = subprocess.run(["git", "log", "-1", f"--before={before_utc}", "--format=%H", "--", rel_path], cwd=repo,
                         capture_output=True, text=True).stdout.strip()
    if not sha:
        return None
    return json.loads(subprocess.run(["git", "show", f"{sha}:{rel_path}"], cwd=repo, capture_output=True, text=True).stdout)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--log", required=True)
    ap.add_argument("--closing", nargs="+", required=True, help="direct_lines-format closing snapshot files (globs ok)")
    a = ap.parse_args(argv)
    files = [f for g in a.closing for f in glob.glob(g)]
    q = board.load_direct_lines(paths=files)["quotes"]
    print(json.dumps(grade(Path(a.log), q), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

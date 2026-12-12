#!/usr/bin/env python3
"""Validate the immutable Week 14 practice price snapshot and slip constraints."""
import gzip
import json
import hashlib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
prices = json.loads(gzip.decompress((ROOT / "prices.json.gz").read_bytes()))
spec = json.loads((ROOT / "practice_spec.json").read_text())
rows = prices["quotes"]
assert prices["schema_version"] == "ghost6-price-snapshot/1.0"
assert len(prices["games"]) == 13
assert len(rows) == prices["quote_count"]
canonical = json.dumps(rows, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
assert hashlib.sha256(canonical).hexdigest() == prices["normalized_rows_sha256"]
assert len({r["quote_id"] for r in rows}) == len(rows)
assert all(r["book"] in {"draftkings", "fanduel", "betmgm", "pinnacle"} for r in rows)
assert all(r["american_odds"] not in (None, 0) for r in rows)
assert all(r["provider_update_at_utc"] is None for r in rows)
assert all(r["freshness_status"] == "retrieved_timestamp_known_provider_update_unknown" for r in rows)
game_rows = [r for r in rows if r["market"] in {"spread", "total", "moneyline"}]
assert len(game_rows) == 13 * 4 * 6  # four books, two sides, three full-game markets
assert Counter(r["book"] for r in game_rows) == Counter({b: 13 * 6 for b in ("draftkings", "fanduel", "betmgm", "pinnacle")})
assert all(r["market"] in {"receiving_yards", "receptions", "rushing_yards"} for r in rows if r["player_name"])
assert all(r["book"] != "pinnacle" for r in rows if r["player_name"])
assert spec["candidate_slip_count"] == 5
assert [x["count"] for x in spec["formats"]] == [3, 2]
assert sum(x["count"] for x in spec["formats"]) == len(spec["slots"])
assert all(s["legs"] == [] and s["stake_usd"] is None for s in spec["slots"])
assert spec["bankroll_reference_usd"] == 200
assert spec["stake_options_usd"] == [10, 20, 25]
assert spec["max_five_slot_exposure_usd"] <= spec["bankroll_reference_usd"]
assert spec["bankroll_increase_auto_enabled"] is False
print(f"PASS: {len(rows)} unique quotes, {len(prices['games'])} games; full game lines {dict(Counter(r['book'] for r in game_rows))}; 5 empty practice slots.")

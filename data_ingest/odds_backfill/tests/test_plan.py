from datetime import datetime

from data_ingest.odds_backfill import backfill as bf


def test_plan_week_1_snapshots_before_kickoffs():
    snaps = bf.plan([1])
    kos = bf.kickoffs([1])[1]
    times = [datetime.fromisoformat(s["t"].replace("Z", "+00:00")) for s in snaps]
    assert times == sorted(times)
    assert any("early" in s["labels"] for s in snaps)
    closes = [t for t, s in zip(times, snaps) if "close" in s["labels"]]
    assert len(closes) == len(kos)
    assert all(0 < (k - c).total_seconds() / 60 <= 10 for k, c in zip(kos, closes))
    assert all(t < kos[-1] for t in times)


def test_cost_and_paths():
    assert bf.cost_per_snapshot() == 30
    assert bf.raw_path("2026-09-08T16:00:00Z").name == "20260908T160000Z.json.gz"

"""Archive quantile summaries from completed simulation artifacts.

This stores only quantiles actually present in the source artifact. Missing tail
quantiles stay null; no sample distributions are synthesized from summaries.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

QUANTILES = (1, 5, 10, 15, 20, 25, 50, 75, 90, 95, 99)
ADDITIVE_QUANTILES = ("p15", "p20")
ARTIFACT_PATTERNS = ("*.sim_v7.json", "*.sp.json", "*.dooe.json", "*.case_study.json")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def init(conn: sqlite3.Connection) -> None:
    expected = {"source_section", "scenario_probabilities_json"}
    existing = {r[1] for r in conn.execute("PRAGMA table_info(distributions)")}
    if existing and not expected.issubset(existing):
        # Migrate older archive snapshots without dropping their rows. Their
        # original single `records` collection is retained under that section.
        conn.execute("ALTER TABLE distributions RENAME TO distributions_legacy")
    conn.execute("""CREATE TABLE IF NOT EXISTS distributions (
        source_sha256 TEXT NOT NULL, source_path TEXT NOT NULL, source_section TEXT NOT NULL,
        record_index INTEGER NOT NULL,
        game_id TEXT, player_id TEXT, team TEXT, market TEXT, method TEXT, scenario TEXT,
        p01 REAL, p05 REAL, p10 REAL, p15 REAL, p20 REAL, p25 REAL, p50 REAL, p75 REAL, p90 REAL, p95 REAL, p99 REAL,
        mean REAL, sd REAL, trial_count INTEGER, p_over_json TEXT, p_under_json TEXT, p_push_json TEXT,
        scenario_probability REAL, scenario_probabilities_json TEXT, seed INTEGER, source_cutoff TEXT, git_commit TEXT,
        input_checksum TEXT, calibration_version TEXT, execution_timestamp TEXT,
        raw_samples_status TEXT NOT NULL, source_record_json TEXT NOT NULL,
        PRIMARY KEY (source_sha256, source_section, record_index)
    )""")
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='distributions_legacy'").fetchone():
        legacy_columns = [r[1] for r in conn.execute("PRAGMA table_info(distributions_legacy)")]
        target_columns = [r[1] for r in conn.execute("PRAGMA table_info(distributions)")]
        common = [c for c in legacy_columns if c in target_columns]
        exprs = [f'"{c}"' for c in common]
        insert_columns = list(common)
        if "source_section" not in insert_columns:
            insert_columns.append("source_section"); exprs.append("'records'")
        if "scenario_probabilities_json" not in insert_columns:
            insert_columns.append("scenario_probabilities_json"); exprs.append("'{}'")
        conn.execute(f"INSERT OR IGNORE INTO distributions ({','.join(insert_columns)}) SELECT {','.join(exprs)} FROM distributions_legacy")
        conn.execute("DROP TABLE distributions_legacy")
    if existing and any(key not in existing for key in ADDITIVE_QUANTILES):
        conn.execute("SAVEPOINT extend_quantiles")
        try:
            _extend_quantiles(conn)
        except Exception:
            conn.execute("ROLLBACK TO extend_quantiles")
            conn.execute("RELEASE extend_quantiles")
            raise
        conn.execute("RELEASE extend_quantiles")
    conn.commit()


def _extend_quantiles(conn: sqlite3.Connection) -> None:
    """Backfill only quantiles explicitly stored in each original source row."""
    columns = {row[1] for row in conn.execute("PRAGMA table_info(distributions)")}
    for key in ADDITIVE_QUANTILES:
        if key not in columns:
            conn.execute(f"ALTER TABLE distributions ADD COLUMN {key} REAL")
    rows = conn.execute(
        "SELECT source_sha256,source_section,record_index,source_record_json "
        "FROM distributions WHERE p15 IS NULL OR p20 IS NULL"
    )
    for sha, section, index, raw in rows:
        try:
            source = json.loads(raw)
            dist = source.get("distribution") if isinstance(source, dict) else None
            if not isinstance(dist, dict):
                continue
            values = tuple(dist.get(key) for key in ADDITIVE_QUANTILES)
            values = tuple(v if type(v) in (int, float) and math.isfinite(v) else None for v in values)
        except (TypeError, ValueError, OverflowError):
            continue
        if any(v is not None for v in values):
            conn.execute(
                "UPDATE distributions SET p15=COALESCE(p15,?),p20=COALESCE(p20,?) "
                "WHERE source_sha256=? AND source_section=? AND record_index=?",
                (*values, sha, section, index)
            )


def _records(path: Path):
    doc = json.loads(path.read_text())
    artifact_sha256 = sha256(path)
    meta = doc.get("meta", {})
    game_id = doc.get("game_id") or meta.get("game_id") or meta.get("game", {}).get("game_id")
    source_rows = list(doc.get("records", []))
    # Case-study cards are a real persisted summary source for spatial (SP),
    # SIM MC/GR and DOOE. They do not contain trial vectors; retain their
    # supplied quantiles as historical summaries and mark raw samples absent.
    for player in doc.get("players", []) if isinstance(doc.get("players"), list) else []:
        if not isinstance(player, dict):
            continue
        for market, methods in (player.get("markets", {}) or {}).items():
            for method, distribution in (methods or {}).items():
                if isinstance(distribution, dict) and any(k in distribution for k in ("p05", "p5", "mean")):
                    source_rows.append({"game_id": game_id, "team": player.get("team"), "player_id": player.get("player_id"),
                        "market": market, "method": method, "scenario": "unconditional_summary",
                        "trial_count": doc.get("trials_per_method"), "seed": doc.get("seed"), "source_cutoff": doc.get("cutoff"),
                        "distribution": distribution, "calibration_status": doc.get("status")})
    sections = [("records", source_rows)]
    for section in ("residual_records", "unconditional_records"):
        rows = doc.get(section, [])
        if isinstance(rows, list):
            sections.append((section, rows))
    for source_section, rows in sections:
        for index, row in enumerate(rows):
            if not isinstance(row, dict) or not isinstance(row.get("distribution"), dict):
                continue
            dist = row["distribution"]
        # Different engines serialize the same percentiles with p5 or p05 keys.
            quant = {f"p{q:02d}": dist.get(f"p{q:02d}", dist.get(f"p{q}")) for q in QUANTILES}
        # Some saved engine summaries expose the 50th percentile as `median`
        # instead of `p50`; preserve that supplied quantile without deriving
        # any other percentile.
            if quant["p50"] is None:
                quant["p50"] = dist.get("median")
            probs = row.get("line_probabilities", [])
            over, under, push = {}, {}, {}
            for item in probs if isinstance(probs, list) else []:
                if isinstance(item, dict) and item.get("line") is not None:
                    key = str(item["line"])
                    over[key], under[key], push[key] = item.get("p_over"), item.get("p_under"), item.get("p_push")
            scenario_probability = row.get("scenario_frequency", row.get("scenario_probability", row.get("scenario_acceptance_rate")))
            scenario_probabilities = scenario_probability if isinstance(scenario_probability, dict) else None
            if scenario_probabilities is not None:
                scenario_probability = None
            yield {
                "source_sha256": artifact_sha256, "source_path": str(path), "source_section": source_section,
                "record_index": index,
                "game_id": row.get("game_id") or game_id, "player_id": row.get("player_id"),
                "team": row.get("team"), "market": row.get("market"), "method": row.get("method") or meta.get("engine"),
                "scenario": row.get("scenario", "unconditional"), **quant,
                "mean": dist.get("mean"), "sd": dist.get("sd"),
                "trial_count": row.get("trial_count", dist.get("trials", meta.get("trials_per_variant", meta.get("trials_per_method")))),
                "p_over_json": json.dumps({**over, **(dist.get("p_over") if isinstance(dist.get("p_over"), dict) else {})}, sort_keys=True),
                "p_under_json": json.dumps(under, sort_keys=True), "p_push_json": json.dumps(push, sort_keys=True),
                "scenario_probability": scenario_probability,
                "scenario_probabilities_json": json.dumps(scenario_probabilities, sort_keys=True) if scenario_probabilities is not None else None,
                "seed": row.get("seed", meta.get("seed")),
                "source_cutoff": row.get("source_cutoff", meta.get("cutoff", meta.get("source_cutoff"))),
            # The current archive-builder HEAD is not the execution commit of
            # a historical source. Leave the field unknown unless the source
            # artifact explicitly recorded its producing revision.
                "git_commit": row.get("git_commit", meta.get("git_commit")),
                "input_checksum": row.get("input_hash", meta.get("frozen_input_sha256")),
                "calibration_version": row.get("calibration_version", row.get("calibration_status")),
                "execution_timestamp": row.get("execution_timestamp", meta.get("execution_timestamp")),
                "raw_samples_status": "NOT_STORED" if not row.get("samples") else "STORED_IN_SOURCE",
                "source_record_json": json.dumps(row, sort_keys=True, separators=(",", ":")),
            }


def ingest(paths: list[Path], db: Path) -> int:
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    init(conn)
    columns = [r[1] for r in conn.execute("PRAGMA table_info(distributions)")]
    count = 0
    for path in paths:
        if not path.is_file():
            continue
        # Per-artifact transactions are checkpoints. INSERT OR IGNORE makes
        # restart/replay idempotent while preserving earlier completed sources.
        with conn:
            for row in _records(path):
                conn.execute(f"INSERT OR IGNORE INTO distributions ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})", [row.get(k) for k in columns])
                count += conn.execute("SELECT changes()").fetchone()[0]
    conn.close()
    return count


def export(db: Path, json_path: Path, csv_path: Path) -> int:
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    total = conn.execute("SELECT COUNT(*) FROM distributions").fetchone()[0]
    cursor = conn.execute("SELECT * FROM distributions ORDER BY game_id, method, scenario, team, player_id, market")
    fields = [r[1] for r in conn.execute("PRAGMA table_info(distributions)")]
    for p in (json_path, csv_path):
        p.parent.mkdir(parents=True, exist_ok=True)
    json_open = gzip.open if json_path.suffix == ".gz" else open
    csv_open = gzip.open if csv_path.suffix == ".gz" else open
    with json_open(json_path, "wt", encoding="utf-8") as jf, csv_open(csv_path, "wt", encoding="utf-8", newline="") as cf:
        jf.write('{"schema":"sim-quantile-archive/2","generated_utc":')
        jf.write(json.dumps(datetime.now(timezone.utc).isoformat()))
        jf.write(',"rows":[\n')
        writer = csv.DictWriter(cf, fieldnames=fields)
        if total: writer.writeheader()
        first = True
        for record in cursor:
            row = dict(record)
            if not first: jf.write(',\n')
            jf.write(json.dumps(row, sort_keys=True, separators=(",", ":"), default=str))
            writer.writerow(row)
            first = False
        jf.write('\n]}\n')
    conn.close()
    return total


def discover_paths(root: Path = Path(".")) -> list[Path]:
    return sorted(path for directory in ("runs", "research") for pattern in ARTIFACT_PATTERNS
                  for path in (root / directory).rglob(pattern) if path.is_file())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", type=Path, default=Path("research/simulation_archive/quantiles.sqlite"))
    ap.add_argument("--json", type=Path, default=Path("research/simulation_archive/quantiles.json.gz"))
    ap.add_argument("--csv", type=Path, default=Path("research/simulation_archive/quantiles.csv.gz"))
    ap.add_argument("paths", nargs="*", type=Path, help="simulation JSON artifacts; directories are not traversed")
    args = ap.parse_args()
    paths = args.paths or discover_paths()
    inserted = ingest(paths, args.db)
    total = export(args.db, args.json, args.csv)
    print(json.dumps({"inserted": inserted, "archive_rows": total, "db": str(args.db), "json": str(args.json), "csv": str(args.csv), "projection_ready": False}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""
Sunday Week 13 orchestrator.

Track A (operational baseline) always runs first via engines.sim_v7.cli.
Track B (spatial defensive residuals) is optional and never gates the baseline.

Usage (from repo root):
    python tools/sunday_sim_orchestrator.py --slate 2026-12-06 --n 100000
    python tools/sunday_sim_orchestrator.py --slate 2026-12-06 --n 100000 --with-spatial
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SUNDAY_SLATE_DATE = "2026-12-06"
ROOT = Path(__file__).resolve().parents[1]


def build_manifests(slate, as_of, manifests):
    """Build one current-week input manifest per game on the slate (PR #376 contract).

    A game whose inputs fail the manifest checks is refused here and never simulated.
    Nothing falls back to an older pin or an archived replay.
    """
    cmd = [
        sys.executable, "-m", "tools.build_input_manifest", "slate",
        "--slate", slate,
        "--as-of", as_of,
        "--out", str(manifests),
    ]
    print("=== Input manifests ===")
    print(" ".join(cmd))
    return subprocess.call(cmd, cwd=ROOT)


def run_baseline(slate: str, n: int, out: Path, manifests, as_of=None) -> int:
    """Track A — operational sim_v7 baseline. Independent of spatial."""
    cmd = [
        sys.executable, "-m", "engines.sim_v7.cli", "run",
        "--slate", slate,
        "--n", str(n),
        "--input-manifest", str(manifests),
        "--out", str(out / "baseline"),
    ]
    if as_of:
        cmd += ["--as-of", as_of]
    print("=== Track A: sim_v7 baseline ===")
    print(" ".join(cmd))
    return subprocess.call(cmd)


def run_spatial(frozen: Path | None, n: int, out: Path) -> int:
    """Track B — spatial residuals (optional). projection_ready stays false."""
    if not frozen or not frozen.exists():
        print("Spatial skipped: no frozen sim_v7 slate path supplied or found.")
        return 0
    cmd = [
        sys.executable, "-m", "engines.spatial.slate",
        "--frozen", str(frozen),
        "--n", str(n),
        "--out", str(out / "spatial"),
    ]
    print("\n=== Track B: spatial defensive residuals (optional) ===")
    print(" ".join(cmd))
    return subprocess.call(cmd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slate", default=SUNDAY_SLATE_DATE, help="Slate date or id for sim_v7")
    ap.add_argument("--n", type=int, default=100_000)
    ap.add_argument("--out", default="runs/sunday_2026_13")
    ap.add_argument("--with-spatial", action="store_true",
                    help="Also run spatial residual path after baseline")
    ap.add_argument("--frozen", type=Path, default=None,
                    help="Path to frozen sim_v7 slate directory (required for spatial)")
    ap.add_argument("--as-of", default=None,
                    help="Forecast time with offset for the input manifests (default: now, UTC)")
    ap.add_argument("--input-manifest", type=Path, default=None,
                    help="Existing manifest file or directory (default: build <out>/input_manifests)")
    a = ap.parse_args()

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    as_of = a.as_of or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    manifests = a.input_manifest
    if manifests is None:
        manifests = out / "input_manifests"
        mrc = build_manifests(a.slate, as_of, manifests)
        if mrc != 0:
            # sim_v7 refuses the whole slate when any selected game has no manifest, so stop here.
            print(f"Input manifests refused (exit {mrc}). Baseline not started.")
            sys.exit(mrc)

    # Always run operational baseline first
    rc = run_baseline(a.slate, a.n, out, manifests, a.as_of)
    if rc != 0:
        print(f"Baseline failed with exit {rc}. Spatial not started.")
        sys.exit(rc)

    # Optional spatial chain
    if a.with_spatial:
        run_spatial(a.frozen, a.n, out)

    summary = {
        "slate": a.slate,
        "trials": a.n,
        "out": str(out),
        "baseline": "engines.sim_v7.cli",
        "input_manifest": str(manifests),
        "as_of": as_of,
        "spatial_run": bool(a.with_spatial),
        "note": "Baseline is independent. Spatial remains experimental (projection_ready=false).",
    }
    (out / "sunday_run_summary.json").write_text(json.dumps(summary, indent=2))
    print(f"\nDone. Summary written to {out / 'sunday_run_summary.json'}")


if __name__ == "__main__":
    main()

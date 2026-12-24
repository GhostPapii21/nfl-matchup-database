"""Deterministic, provenance-checked discovery of the newest archived NGS, Sharp and PFR files.

Several loaders used to read one fixed file (for example ``data/ngs/nflverse_ngs_raw/ngs_receiving.csv.gz``,
which stops at 2026 Week 9) even though newer pulls of the same feed were already archived elsewhere in the
repo, and even though a refresh may land as a new dated file or ``w1_N`` folder. This module lists every
known archive location for a feed, checks each file against its provenance sidecar when one exists, and
picks one file by a fixed rule:

* NGS: the file whose 2026 regular-season rows reach the latest week; ties go to the later pull, then path.
* Sharp coverage: the latest ``pulled_utc``; ties go to the path.
* Sharp advanced box scores: the package folder ``sharp_advanced_<season>_w1_<N>`` with the largest N.
* PFR advanced stats: the newest dated ``advstats_week_<kind>_<season>_pulled_<ts>.parquet``.

An optional ``as_of`` keeps only files pulled at or before that time (pre-kickoff causality). A file whose
sidecar hash does not match its bytes is rejected, never used. Nothing is invented: when no file qualifies the
result says MISSING, and callers keep their existing missing-data behaviour.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

NGS_BASELINE = {k: f"data/ngs/nflverse_ngs_raw/ngs_{k}.csv.gz" for k in ("passing", "receiving", "rushing")}
SHARP_BASELINE = "data/coverage/sharp_coverage_2026.csv"
SHARP_ADV_BASELINE = "data_packages/sharp_advanced_2026_w1_10/team_games.jsonl"


@dataclass
class Candidate:
    path: str
    sha256: str
    pulled_utc: str | None
    provenance: str            # VERIFIED (sidecar hash matches) | NO_SIDECAR
    latest_week: int | None = None
    extra: dict = field(default_factory=dict)


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _utc(raw) -> datetime | None:
    if raw in (None, ""):
        return None
    try:
        t = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def _sidecars(path: Path) -> list[Path]:
    name = path.name
    stem = name
    for suf in (".csv.gz", ".parquet", ".csv", ".jsonl", ".json"):
        if name.endswith(suf):
            stem = name[: -len(suf)]
            break
    return [path.with_name(name + ".provenance.json"), path.with_name(stem + ".provenance.json"),
            path.with_name(stem + ".manifest.json"), path.with_name("PROVENANCE.json"),
            path.with_name("manifest.json")]


def _provenance(path: Path, digest: str) -> tuple[str | None, str | None]:
    """(status, pulled_utc). status None means the sidecar rejects the file."""
    for side in _sidecars(path):
        if not side.is_file():
            continue
        try:
            doc = json.loads(side.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None, None
        # sha256_download is the hash of the downloaded release bytes, not of the stored parquet; it cannot verify the file.
        want = doc.get("sha256")
        files = doc.get("files")
        if want is None and isinstance(files, dict):
            entry = files.get(path.name)
            want = entry.get("sha256") if isinstance(entry, dict) else entry
        if want is None and isinstance(files, list):
            for entry in files:
                if isinstance(entry, dict) and str(entry.get("file", entry.get("path", ""))).endswith(path.name):
                    want = entry.get("sha256")
        if want is not None and want != digest:
            return None, None
        pulled = doc.get("pulled_utc") or doc.get("retrieved_utc") or doc.get("pulled_at_iso")
        label = "VERIFIED" if want is not None else ("DOWNLOAD_HASH_ONLY" if doc.get("sha256_download") else "NO_SIDECAR")
        return label, pulled
    return "NO_SIDECAR", None


def _rel(repo: Path, path: Path) -> str:
    return path.resolve().relative_to(repo.resolve()).as_posix()


def _before(pulled: str | None, as_of) -> bool:
    if as_of is None or pulled is None:
        return True
    p, a = _utc(pulled), _utc(as_of) if not isinstance(as_of, datetime) else as_of
    return p is None or a is None or p <= a


def _stamp_key(pulled: str | None) -> float:
    t = _utc(pulled)
    return t.timestamp() if t else float("-inf")


# ------------------------------------------------------------------------------------------------ NGS
def _ngs_paths(repo: Path, kind: str) -> list[Path]:
    pats = [
        f"data/ngs/nflverse_ngs_raw/ngs_{kind}*.csv.gz",
        f"data/ngs/nflverse_ngs_raw/ngs_{kind}*.parquet",
        f"data/ngs/**/ngs_{kind}*_pulled_*.csv.gz",
        f"data/ngs/**/ngs_{kind}*_pulled_*.parquet",
        f"data/ngs_snapshots/ngs_{kind}_*.parquet",
        f"data/historical/nflverse/charting/ngs_{kind}*.parquet",
    ]
    out: set[Path] = set()
    for pat in pats:
        out.update(p for p in repo.glob(pat) if p.is_file())
    return sorted(out)


def _ngs_latest_week(path: Path, season: int) -> int | None:
    try:
        d = pd.read_csv(path, usecols=lambda c: c in ("season", "week", "season_type")) if path.name.endswith(".gz") \
            else pd.read_parquet(path, columns=None)
    except Exception:  # noqa: BLE001 - unreadable files are not candidates
        return None
    if not {"season", "week", "player_gsis_id"}.issubset(d.columns) and not {"season", "week"}.issubset(d.columns):
        return None
    if "season_type" in d.columns:
        d = d[d.season_type == "REG"]
    d = d[(d.season == season) & (d.week >= 1)]
    return int(d.week.max()) if len(d) else 0


def ngs_candidates(kind: str, *, repo=ROOT, season: int = 2026, as_of=None) -> tuple[list[Candidate], list[dict]]:
    repo = Path(repo)
    ok, rejected = [], []
    for p in _ngs_paths(repo, kind):
        digest = _sha(p)
        status, pulled = _provenance(p, digest)
        rel = _rel(repo, p)
        if status is None:
            rejected.append({"path": rel, "reason": "PROVENANCE_HASH_MISMATCH"})
            continue
        if not _before(pulled, as_of):
            rejected.append({"path": rel, "reason": "PULLED_AFTER_AS_OF", "pulled_utc": pulled})
            continue
        wk = _ngs_latest_week(p, season)
        if wk is None:
            rejected.append({"path": rel, "reason": "UNREADABLE_OR_SCHEMA"})
            continue
        ok.append(Candidate(rel, digest, pulled, status, wk))
    return ok, rejected


def discover_ngs(kind: str, *, repo=ROOT, season: int = 2026, as_of=None) -> dict:
    ok, rejected = ngs_candidates(kind, repo=repo, season=season, as_of=as_of)
    if not ok:
        return {"status": "MISSING", "path": None, "kind": kind, "rejected": rejected}
    best = max(ok, key=lambda c: (c.latest_week or 0, _stamp_key(c.pulled_utc), c.path))
    return {"status": "FOUND", "kind": kind, "path": best.path, "sha256": best.sha256,
            "pulled_utc": best.pulled_utc, "provenance": best.provenance, "latest_week": best.latest_week,
            "baseline": NGS_BASELINE.get(kind), "candidates": sorted(c.path for c in ok), "rejected": rejected}


def ngs_path(kind: str, *, repo=ROOT, season: int = 2026) -> str:
    """Relative path of the discovered NGS file, or the legacy fixed path when nothing is found."""
    got = discover_ngs(kind, repo=repo, season=season)
    return got["path"] or NGS_BASELINE[kind]


# ------------------------------------------------------------------------------------------------ Sharp coverage
def discover_sharp_coverage(*, repo=ROOT, as_of=None) -> dict:
    repo = Path(repo)
    ok, rejected = [], []
    paths = sorted({p for pat in ("data/coverage/sharp_coverage_2026*.csv", "data/coverage/sharp_coverage_*_pulled_*.csv",
                                  "data/coverage/snapshots/sharp_coverage_*.csv")
                    for p in repo.glob(pat) if p.is_file()})
    for p in paths:
        digest = _sha(p)
        status, pulled = _provenance(p, digest)
        rel = _rel(repo, p)
        if status is None:
            rejected.append({"path": rel, "reason": "PROVENANCE_HASH_MISMATCH"})
            continue
        try:
            d = pd.read_csv(p)
        except Exception:  # noqa: BLE001
            rejected.append({"path": rel, "reason": "UNREADABLE"})
            continue
        if not {"team", "man_pct", "zone_pct"}.issubset(d.columns):
            rejected.append({"path": rel, "reason": "SCHEMA"})
            continue
        if pulled is None and "pulled_utc" in d.columns and len(d):
            pulled = str(max(d.pulled_utc.astype(str)))
        if not _before(pulled, as_of):
            rejected.append({"path": rel, "reason": "PULLED_AFTER_AS_OF", "pulled_utc": pulled})
            continue
        ok.append(Candidate(rel, digest, pulled, status, None,
                            {"source_updated": str(d.source_updated.iloc[0]) if "source_updated" in d.columns and len(d) else None}))
    if not ok:
        return {"status": "MISSING", "path": None, "rejected": rejected}
    best = max(ok, key=lambda c: (_stamp_key(c.pulled_utc), c.path))
    return {"status": "FOUND", "path": best.path, "sha256": best.sha256, "pulled_utc": best.pulled_utc,
            "provenance": best.provenance, **best.extra, "candidates": sorted(c.path for c in ok), "rejected": rejected}


SHARP_PUBLIC_BASELINE = "data/coverage/sharp_public_team_scouting_2026.json"


def discover_sharp_public(*, repo=ROOT, as_of=None) -> dict:
    """Newest Sharp public team scouting snapshot (fixed file or dated sharp_public_team_scouting_2026_pulled_*.json)."""
    repo = Path(repo)
    ok, rejected = [], []
    for p in sorted(q for q in (repo / "data/coverage").glob("sharp_public_team_scouting_2026*.json") if q.is_file()):
        digest = _sha(p)
        status, pulled = _provenance(p, digest)
        rel = _rel(repo, p)
        if status is None:
            rejected.append({"path": rel, "reason": "PROVENANCE_HASH_MISMATCH"})
            continue
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            rejected.append({"path": rel, "reason": "UNREADABLE"})
            continue
        if doc.get("schema") != "sharp-public-team-scouting/1" or doc.get("season") != 2026:
            rejected.append({"path": rel, "reason": "SCHEMA"})
            continue
        pulled = pulled or doc.get("retrieved_utc")
        if not _before(pulled, as_of):
            rejected.append({"path": rel, "reason": "PULLED_AFTER_AS_OF", "pulled_utc": pulled})
            continue
        ok.append(Candidate(rel, digest, pulled, status))
    if not ok:
        return {"status": "MISSING", "path": None, "rejected": rejected}
    best = max(ok, key=lambda c: (_stamp_key(c.pulled_utc), c.path))
    return {"status": "FOUND", "path": best.path, "sha256": best.sha256, "pulled_utc": best.pulled_utc,
            "provenance": best.provenance, "candidates": sorted(c.path for c in ok), "rejected": rejected}


def sharp_public_path(*, repo=ROOT) -> str:
    return discover_sharp_public(repo=repo)["path"] or SHARP_PUBLIC_BASELINE


def sharp_coverage_path(*, repo=ROOT) -> str:
    return discover_sharp_coverage(repo=repo)["path"] or SHARP_BASELINE


# ------------------------------------------------------------------------------------------------ Sharp advanced
def discover_sharp_advanced(season: int = 2026, *, repo=ROOT) -> dict:
    repo = Path(repo)
    found = []
    for d in sorted((repo / "data_packages").glob(f"sharp_advanced_{season}_w1_*")):
        m = re.fullmatch(rf"sharp_advanced_{season}_w1_(\d+)", d.name)
        f = d / "team_games.jsonl"
        if m and f.is_file():
            found.append((int(m.group(1)), f))
    if not found:
        return {"status": "MISSING", "path": None}
    n, f = max(found, key=lambda x: (x[0], x[1].as_posix()))
    digest = _sha(f)
    status, _ = _provenance(f, digest)
    if status is None:
        return {"status": "MISSING", "path": None, "rejected": [{"path": _rel(repo, f), "reason": "PROVENANCE_HASH_MISMATCH"}]}
    return {"status": "FOUND", "path": _rel(repo, f), "through_week": n, "sha256": digest, "provenance": status,
            "candidates": [_rel(repo, x[1]) for x in found]}


def sharp_advanced_path(season: int = 2026, *, repo=ROOT) -> str:
    return discover_sharp_advanced(season, repo=repo)["path"] or SHARP_ADV_BASELINE


# ------------------------------------------------------------------------------------------------ PFR
def discover_pfr(kind: str, season: int = 2026, *, repo=ROOT) -> dict:
    """Newest dated current-season PFR file (same rule as postgame_review.pfr_adv.newest)."""
    repo = Path(repo)
    base = repo / "data/historical/nflverse/pfr_advstats"
    files = sorted(base.glob(f"advstats_week_{kind}_{season}_pulled_*.parquet"))
    if not files and (base / f"advstats_week_{kind}_{season}.parquet").is_file():
        files = [base / f"advstats_week_{kind}_{season}.parquet"]
    rejected = []
    for p in reversed(files):
        digest = _sha(p)
        status, pulled = _provenance(p, digest)
        if status is None:
            rejected.append({"path": _rel(repo, p), "reason": "PROVENANCE_HASH_MISMATCH"})
            continue
        try:
            wk = pd.read_parquet(p, columns=["week"]).week
            latest = int(wk.max()) if len(wk) else 0
        except Exception:  # noqa: BLE001
            rejected.append({"path": _rel(repo, p), "reason": "UNREADABLE"})
            continue
        return {"status": "FOUND", "path": _rel(repo, p), "sha256": digest, "pulled_utc": pulled,
                "provenance": status, "latest_week": latest, "rejected": rejected}
    return {"status": "MISSING", "path": None, "rejected": rejected}


def report(repo=ROOT) -> dict:
    return {
        "ngs": {k: discover_ngs(k, repo=repo) for k in ("passing", "receiving", "rushing")},
        "sharp_coverage": discover_sharp_coverage(repo=repo),
        "sharp_public": discover_sharp_public(repo=repo),
        "sharp_advanced": discover_sharp_advanced(repo=repo),
        "pfr": {k: discover_pfr(k, repo=repo) for k in ("def", "rec", "rush", "pass")},
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=1, default=str))

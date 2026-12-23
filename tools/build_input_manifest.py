"""Build the input manifests a protected run needs, or move the current-week pin.

  python3 -m tools.build_input_manifest game --game 2026_16_BUF_DEN --as-of 2026-12-22T20:20:00+00:00 --out DIR
  python3 -m tools.build_input_manifest slate --slate 2026-12-27 --as-of ... --out DIR
  python3 -m tools.build_input_manifest pin --name pbp_2026 --path data/historical/nflverse/<file>.parquet

A slate writes the games that pass and lists the ones that refuse. The exit code is 1 when any game refuses.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from engines import input_manifest as IM


def read_board(game_id: str, repo=IM.ROOT) -> dict:
    path = Path(repo) / "dashboard/data" / f"{game_id}.json"
    if not path.is_file():
        raise IM.InputManifestError("BOARD_MISSING", game_id)
    return json.loads(path.read_text(encoding="utf-8"))


def write_game(game_id: str, as_of: str, out, *, cutoff=None, roster_snapshot=None, repo=IM.ROOT) -> Path:
    doc = IM.build_for_game(read_board(game_id, repo), as_of=as_of, cutoff=cutoff,
                            roster_snapshot=roster_snapshot, repo=repo)
    target = Path(out) / f"{game_id}.input_manifest.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    return target


def slate_games(date: str, repo=IM.ROOT) -> list[str]:
    out = []
    for path in sorted((Path(repo) / "dashboard/data").glob("2026_*.json")):
        try:
            if json.loads(path.read_text(encoding="utf-8"))["game"]["date"] == date:
                out.append(path.stem)
        except (KeyError, TypeError, ValueError):
            continue
    return out


def pin(name: str, rel: str, repo=IM.ROOT) -> dict:
    """Point the registry at a newer archived file. Its sidecar must match and its week may not go backwards."""
    doc = IM.registry()
    old = doc["inputs"].get(name)
    if old is None:
        raise IM.InputManifestError("INPUT_NOT_REGISTERED", name)
    path = IM._file(Path(repo), rel)
    side, digest = IM._sidecar(path, rel), IM.sha256_file(path)
    if side.get("sha256") != digest:
        raise IM.InputManifestError("INPUT_HASH_MISMATCH", rel)
    week = int(pd.read_parquet(path, columns=["week"]).week.max())
    if week < old["latest_week"]:
        raise IM.InputManifestError("PIN_GOES_BACKWARDS", f"week {week} is before week {old['latest_week']}")
    doc["inputs"][name] = {"path": rel, "sha256": digest, "season": old["season"], "latest_week": week,
                           "pulled_utc": side.get("pulled_utc")}
    IM.REGISTRY.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    return doc["inputs"][name]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    for cmd in ("game", "slate"):
        p = sp.add_parser(cmd)
        p.add_argument(f"--{cmd}", required=True)
        p.add_argument("--as-of", required=True, help="forecast time with an offset")
        p.add_argument("--cutoff", help="first game date not used (default: the game date)")
        p.add_argument("--roster-snapshot", help="archived roster; must have the board's roster hash (default: found by hash)")
        p.add_argument("--out", required=True)
    p = sp.add_parser("pin")
    p.add_argument("--name", required=True)
    p.add_argument("--path", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "pin":
            print(json.dumps(pin(a.name, a.path), indent=1))
            return 0
        games = [a.game] if a.cmd == "game" else slate_games(a.slate)
        if not games:
            raise IM.InputManifestError("SLATE_EMPTY", a.slate)
    except IM.InputManifestError as exc:
        print(f"REFUSED {exc}", file=sys.stderr)
        return 1
    refused = 0
    for game_id in games:
        try:
            print(f"{game_id}: OK {write_game(game_id, a.as_of, a.out, cutoff=a.cutoff, roster_snapshot=a.roster_snapshot)}")
        except IM.InputManifestError as exc:
            refused += 1
            print(f"{game_id}: REFUSED {exc}", file=sys.stderr)
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(main())

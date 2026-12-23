"""Look up, check and re-hash the two permanent boards registered in dashboards/registry.json.

    python -m tools.ghost6_dashboards show GHOST6_TACTICAL_V5
    python -m tools.ghost6_dashboards check          # exit 1 when a source, dependency or hash is wrong
    python -m tools.ghost6_dashboards rehash         # after a reviewed source change
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = "dashboards/registry.json"
IDS = ("GHOST6_TACTICAL_V5", "GHOST6_RUSHING_V4")


def load(root=ROOT):
    return json.loads((Path(root) / REGISTRY).read_text())


def files(reg):
    """Every file the boards need, once each."""
    out = []
    for b in reg["boards"]:
        out += [b[k] for k in ("canonical_source", "specification", "readme", "visual_reference", "policy")]
    s = reg["shared"]
    out += [s["data_schema"], s["data_adapter"], *s["dependencies"], *s["fixtures"], *s["tests"]]
    return sorted(set(out))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check(root=ROOT):
    root, reg, bad = Path(root), load(root), []
    if tuple(b["id"] for b in reg["boards"]) != IDS:
        bad.append("board identifiers must be exactly " + ", ".join(IDS))
    if len({b["canonical_source"] for b in reg["boards"]}) != 1:
        bad.append("both boards must use the one authoritative renderer")
    for rel in files(reg):
        if not (root / rel).is_file():
            bad.append("missing: " + rel)
        elif reg["integrity"].get(rel) != sha(root / rel):
            bad.append("hash not registered: " + rel)
    bad += ["registered but unused: " + r for r in sorted(set(reg["integrity"]) - set(files(reg)))]
    return bad


def rehash(root=ROOT):
    root = Path(root)
    reg = load(root)
    reg["integrity"] = {rel: sha(root / rel) for rel in files(reg)}
    (root / REGISTRY).write_text(json.dumps(reg, indent=1) + "\n")
    return reg["integrity"]


def source_version(root=ROOT):
    """What a game manifest pins: the exact reusable source, without copying it."""
    reg = load(root)
    code = [reg["boards"][0]["canonical_source"], reg["shared"]["data_adapter"], *reg["shared"]["dependencies"]]
    return {rel: sha(Path(root) / rel) for rel in code}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["show", "check", "rehash"])
    ap.add_argument("board", nargs="?", choices=IDS)
    a = ap.parse_args(argv)
    if a.cmd == "rehash":
        print(json.dumps(rehash(), indent=1))
    elif a.cmd == "check":
        bad = check()
        print("DASHBOARD_REGISTRY=" + ("FAIL" if bad else "OK"), *bad, sep="\n  ")
        return int(bool(bad))
    else:
        reg = load()
        rows = [b for b in reg["boards"] if a.board in (None, b["id"])]
        print(json.dumps({"boards": rows, "shared": reg["shared"], "certification": reg["certification"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

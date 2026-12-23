"""Check that the repository still matches its map. Read-only.

    python -m tools.ghost6_structure            # exit 1 on any violation that has no documented exception

Rules (docs/ghost6/repository_map.json holds the map and the exceptions):
  placement        every tracked file is under a mapped path; no program code inside docs/
  duplicate        one component per ID, one board renderer, no byte-identical program files in two active areas
  registry         every registered path exists and has a known status and category; every engine package is registered
  links            relative links in the current documentation resolve
  dashboards       every registered board file exists with the registered hash
  game_artifacts   runs sit at game_artifacts/<season>/week_<NN>/<game>/runs/<run>/ and match their manifest
  provenance       each data source folder says where it came from; QB evidence names dated sources
  entry_points     every workflow is registered with its real schedule, and the modules it runs exist
  archive          everything archived is in the archive manifest with a matching hash and a reason

Out-of-date generated tables are printed as STRUCTURE_NOTE and never fail the check.

An exception is {"rule", "path", "reason", "added"}. One that no longer matches anything is itself a violation.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path, PurePosixPath as PP

from tools import ghost6_dashboards, ghost6_game_bundle, ghost6_inventory as I

ROOT = I.ROOT
ARCHIVE = "docs/ghost6/11_archive/manifest.json"
ARCHIVE_FIELDS = {"original_path", "archived_path", "reason", "replacement", "dependency_verification", "sha256", "date", "recovery"}
LINK = re.compile(r"(?<!\!)\[[^\]]*\]\(([^)\s]+)\)")
LINKED_DOCS = re.compile(r"^(README\.md|docs/[^/]+\.md|docs/ghost6/.*\.md|dashboards/.*\.md|pregame/[^/]+\.md|MASTER_PROMPT\.md)$")
CRON = re.compile(r"cron: *['\"]([^'\"]+)")
RUN_PATH = re.compile(r"^game_artifacts/(\d{4})/week_(\d\d)/(\1_\2_[A-Z]{2,3}_[A-Z]{2,3})/runs/\d{8}T\d{6}Z-(pregame|postgame)-[0-9a-f]{8}/.+")
SOURCE_NOTE = re.compile(r"readme|manifest|source|provenance|receipt", re.I)


def placement(a):
    for f in a["files"]:
        if I.area(f, a["map"]["areas"]) is None:
            yield f, "not under any mapped path"
        elif f.startswith("docs/") and PP(f).suffix in I.CODE:
            yield f, "program code inside docs/"


def duplicate(a):
    for cid, n in Counter(c["id"] for c in a["registry"]["components"]).items():
        if n > 1:
            yield I.REGISTRY, f"component {cid} registered {n} times"
    canon = "tools/ghost6_dual_board_render.py"
    for f in a["files"]:
        if f.endswith((".py", ".js", ".html")) and f != canon and not I.is_test(f) and f not in I.SELF and (I.area(f, a["map"]["areas"]) or {}).get("kind") == "code":
            t = (ROOT / f).read_text(errors="ignore")
            if "<!doctype html" in t.lower() and re.search(r"ghost6_(tactical|rushing)_v\d", t, re.I):
                yield f, "a second board renderer; the canonical one is " + canon
    for paths in a["same"].values():
        code = [p for p in paths if p.endswith((".py", ".sh", ".js")) and (ROOT / p).stat().st_size > 200]
        if len(code) > 1 and sum(p in a["active"] for p in code) > 1:
            yield sorted(code)[1], "byte-identical to " + sorted(code)[0]


def registry(a):
    cats = {c["directory"].split("/")[-1] for c in a["registry"]["categories"]}
    for c in [*a["registry"]["components"], *a["registry"]["entry_points"]]:
        name = c.get("id") or c["path"]
        if c.get("path") is None:
            if c["status"] != "BLOCKED":
                yield I.REGISTRY, f"{name}: no path, so its status must be BLOCKED"
        elif c["path"] not in a["files"] and not any(f.startswith(c["path"] + "/") for f in a["files"]):
            yield c["path"], f"registered for {name} but not in the repository"
        if c["status"] not in I.STATUSES or c["category"] not in cats:
            yield I.REGISTRY, f"{name}: unknown status or category"
    known = [c["path"] for c in a["registry"]["components"] if c.get("path")] + [x["path"].rstrip("/") for x in a["map"]["areas"]]
    for pkg in {"/".join(PP(f).parts[:2]) for f in a["files"] if f.startswith("engines/") and f.count("/") >= 2}:
        if not any(k == pkg or k.startswith(pkg + "/") for k in known):
            yield pkg, "engine package is not registered"


def links(a):
    dirs = {str(d) for f in a["files"] for d in PP(f).parents}
    for f in a["files"]:
        if LINKED_DOCS.match(f):
            for target in LINK.findall((ROOT / f).read_text(errors="ignore")):
                t = target.split("#")[0]
                if not t or re.match(r"[a-z]+:", t):
                    continue
                p = I._norm(str(PP(f).parent), t).rstrip("/")
                if p not in a["files"] and p not in dirs:
                    yield f, "broken link " + target


def dashboards(a):
    for bad in ghost6_dashboards.check():
        yield "dashboards/registry.json", bad


def game_artifacts(a):
    runs = set()
    for f in a["files"]:
        if f.startswith("game_artifacts/"):
            if RUN_PATH.match(f):
                runs.add("/".join(PP(f).parts[:6]))
            elif not re.match(r"game_artifacts/(README\.md|\d{4}/week_\d\d/coverage\.json)$", f):
                yield f, "outside game_artifacts/<season>/week_<NN>/<game>/runs/<run>/"
    for r in sorted(runs):
        for bad in ghost6_game_bundle.verify(ROOT / r):
            yield r, bad


def provenance(a):
    tops = {}
    for f in a["files"]:
        p = PP(f).parts
        if p[0] == "data" and len(p) > 2:
            tops.setdefault("/".join(p[:2]), []).append(f)
    for d, fs in sorted(tops.items()):
        if not any(SOURCE_NOTE.search(PP(f).name) for f in fs):
            yield d, "no README, manifest or source note"
    for f in a["files"]:
        if f.startswith("pregame/qb_evidence/") and f.endswith(".json"):
            t = (ROOT / f).read_text()
            if '"url"' not in t and "https://" not in t or not re.search(r"20\d\d-\d\d-\d\dT", t):
                yield f, "QB evidence without a dated source"


def entry_points(a):
    reg = {e["path"]: e for e in a["registry"]["entry_points"]}
    for f in a["files"]:
        if f.startswith(".github/workflows/"):
            t = (ROOT / f).read_text()
            if f not in reg:
                yield f, "workflow is not registered"
            elif sorted(CRON.findall(t)) != sorted(x for x in reg[f].get("schedule", "").split("; ") if x):
                yield f, "registered schedule differs from the workflow"
            for m in set(re.findall(r"python3? -m ([\w.]+)", t)):
                ours = any(x.startswith(m.split(".")[0] + "/") for x in a["files"])       # not a library such as pytest
                if ours and m.split(".")[-1] not in " ".join(I._module(m, a["files"])):
                    yield f, f"runs {m}, which does not exist"


def archive(a):
    doc = json.loads((ROOT / ARCHIVE).read_text())
    listed = set()
    for r in doc["archived"]:
        listed.add(r.get("archived_path"))
        p = ROOT / str(r.get("archived_path"))
        if missing := ARCHIVE_FIELDS - r.keys():
            yield ARCHIVE, f"{r.get('original_path')}: missing {sorted(missing)}"
        elif not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != r["sha256"]:
            yield r["archived_path"], "archived file is missing or changed"
        elif r["original_path"] in a["files"]:
            yield r["original_path"], "listed as archived but still at its original path"
    for f in a["files"]:
        if f.startswith("docs/ghost6/11_archive/") and f not in listed | {ARCHIVE, "docs/ghost6/11_archive/README.md"} and not re.search(r"/MIGRATION_[\d-]+\.md$", f):
            yield f, "archived without a manifest entry"


def stale_tables():
    """Reported, not a violation: two unrelated merges can age a count without anything being out of place.
    nfl-season-data.yml refreshes the tables on every run."""
    return I.docs(write=False)


RULES = (placement, duplicate, registry, links, dashboards, game_artifacts, provenance, entry_points, archive)


def check() -> tuple:
    a = I.analyse()
    allowed = a["map"]["exceptions"]
    used, bad = set(), []
    for rule in RULES:
        for path, why in rule(a):
            i = next((i for i, e in enumerate(allowed) if e["rule"] == rule.__name__ and (path == e["path"] or e["path"].endswith("/") and path.startswith(e["path"]))), None)
            if i is None:
                bad.append(f"{rule.__name__}: {path}: {why}")
            else:
                used.add(i)
    for i, e in enumerate(allowed):
        if i not in used:
            bad.append(f"exceptions: {e['rule']} {e['path']}: matches nothing, remove it")
        if not e.get("reason") or not e.get("added"):
            bad.append(f"exceptions: {e['path']}: needs a reason and a date")
    return bad, len(used)


def main() -> int:
    bad, used = check()
    for f in stale_tables():
        print(f"STRUCTURE_NOTE {f}: generated table is out of date; run python -m tools.ghost6_inventory docs")
    print("\n".join("STRUCTURE_VIOLATION " + b for b in bad))
    print(f"GHOST6_STRUCTURE={'FAIL' if bad else 'PASS'} rules={len(RULES)} violations={len(bad)} exceptions_used={used}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())

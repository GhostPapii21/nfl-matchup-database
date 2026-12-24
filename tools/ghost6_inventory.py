"""Repository inventory, dependency graph, duplicates and game index. Reads git and the registry; moves nothing.

    python -m tools.ghost6_inventory build          # write docs/ghost6/01_command_center/inventory/
    python -m tools.ghost6_inventory docs           # refresh the generated tables in docs/ghost6/NN_*/README.md
    python -m tools.ghost6_inventory show PATH      # one file: category, status, consumers, dependencies
    python -m tools.ghost6_inventory compare COMMIT # what was deleted, moved or changed since COMMIT
    python -m tools.ghost6_inventory game GAME_ID   # every tracked file about one game, pregame and postgame apart

The inventory is a snapshot (summary.json names the commit). Bots add files several times a day, so run `build` again
before relying on it for a move. "No consumer found" means static search found none. It is not proof a file is unused.
"""
from __future__ import annotations

import argparse
import ast
import csv
import gzip
import hashlib
import io
import json
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath as PP

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = "docs/ghost6_component_registry.json"
AREAS = "docs/ghost6/repository_map.json"
OUT = "docs/ghost6/01_command_center/inventory"
CODE = {".py", ".sh", ".js", ".mjs", ".ts", ".yml", ".yaml", ".toml"}
TEXT = CODE | {".md", ".html", ".sql"}
SELF = {REGISTRY, AREAS, "tools/ghost6_inventory.py", "tools/ghost6_structure.py"}
TOKEN = re.compile(r"[A-Za-z0-9_.*{}@/-]+(?:/[A-Za-z0-9_.*{}@-]+)*")
MODULE = re.compile(r"(?:-m\s+|['\"]-m['\"],\s*['\"])([A-Za-z_][\w.]*)")
ENV = re.compile(r"environ(?:\.get)?[\[(]\s*['\"]([A-Z][A-Z0-9_]+)|getenv\(\s*['\"]([A-Z][A-Z0-9_]+)|\$\{([A-Z][A-Z0-9_]+)|\bsecrets\.([A-Z][A-Z0-9_]+)|process\.env\.([A-Z][A-Z0-9_]+)")
GLOB = re.compile(r"\b(r?glob|iterdir|listdir|scandir|walk|import_module|find_spec)\b")
GAME = re.compile(r"(20\d\d)_(\d\d)_([A-Z]{2,3})_([A-Z]{2,3})(?![A-Z])")
STATUSES = ("ACTIVE", "EXPERIMENTAL", "RESEARCH_ONLY", "LEGACY", "DEPRECATED", "ARCHIVED", "BLOCKED", "UNKNOWN")


def git(*args, root=ROOT) -> str:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout


def tracked(root=ROOT) -> dict:
    """path -> blob id. The blob id is git's content hash, so equal ids are equal bytes."""
    out = {}
    for row in git("ls-files", "-s", "-z", root=root).split("\0"):
        if row:
            meta, path = row.split("\t", 1)
            out[path] = meta.split()[1]
    return out


def load(root=ROOT) -> tuple:
    return json.loads((Path(root) / REGISTRY).read_text()), json.loads((Path(root) / AREAS).read_text())


def area(path: str, areas: list) -> dict | None:
    best = None
    for a in areas:
        p = a["path"]
        if (path == p or p.endswith("/") and path.startswith(p) or "*" in p and "/" not in path and PP(path).match(p)) and (best is None or len(p) > len(best["path"])):
            best = a
    return best


def is_test(p: str) -> bool:
    return PP(p).name.startswith("test_") or "/tests/" in "/" + p or p.endswith("conftest.py")


def _module(name: str, files, base: str = "") -> list:
    parts = name.split(".")
    for pre in ([base] if base else []) + [""]:
        for n in range(len(parts), 0, -1):
            stem = str(PP(pre, *parts[:n]))
            for cand in (stem + ".py", stem + "/__init__.py"):
                if cand in files:
                    return [cand] + ([stem + "/__main__.py"] if cand.endswith("__init__.py") and stem + "/__main__.py" in files else [])
    return []


def references(path: str, text: str, files, dirs) -> dict:
    here, out = str(PP(path).parent), {"files": set(), "dirs": set(), "dynamic": False}
    here = "" if here == "." else here
    if path.endswith(".py"):
        try:
            for n in ast.walk(ast.parse(text)):
                if isinstance(n, ast.Import):
                    for a in n.names:
                        out["files"].update(_module(a.name, files, here))
                elif isinstance(n, ast.ImportFrom):
                    base = here
                    for _ in range((n.level or 1) - 1):
                        base = str(PP(base).parent)
                    mod = n.module or ""
                    if n.level:
                        mod = ".".join([*(PP(base).parts if base not in ("", ".") else ()), *([mod] if mod else [])])
                    for a in n.names:
                        out["files"].update(_module(f"{mod}.{a.name}" if mod else a.name, files, "" if n.level else here))
        except SyntaxError:
            pass
    for m in MODULE.findall(text):
        out["files"].update(_module(m, files))
    for tok in set(TOKEN.findall(text)):
        tok = tok.strip(".*{}@-") if not tok.startswith("..") else tok
        if len(tok) < 4 or ("/" not in tok and "." not in tok):
            continue
        for cand in {tok.lstrip("/"), _norm(here, tok)}:
            if cand in files and cand != path:
                out["files"].add(cand)
            elif cand.rstrip("/") in dirs and "/" in tok:
                out["dirs"].add(cand.rstrip("/"))
    out["dynamic"] = path.endswith(tuple(CODE)) and bool(GLOB.search(text))
    return out


def _norm(base: str, tok: str) -> str:
    parts = []
    for x in PP(base, tok).parts:
        if x == "..":
            if not parts:
                return ""
            parts.pop()
        elif x != ".":
            parts.append(x)
    return "/".join(parts)


def graph(files: dict, root=ROOT) -> dict:
    """Forward edges for every text file that can hold a reference. Data files are targets only."""
    dirs = {str(d) for f in files for d in PP(f).parents if str(d) != "."}
    edges = {}
    for f in files:
        if PP(f).suffix not in TEXT or f in SELF or f.startswith(OUT) or f.startswith("data/") and PP(f).suffix == ".md":
            continue
        try:
            text = (Path(root) / f).read_text(errors="ignore")
        except OSError:
            continue
        r = references(f, text, files, dirs)
        env = sorted({x for m in ENV.findall(text) for x in m if x}) if PP(f).suffix in CODE else []
        edges[f] = {"files": sorted(r["files"] - {f}), "dirs": sorted(r["dirs"]), "env": env, "dynamic": r["dynamic"]}
    return edges


def reachable(starts, edges) -> set:
    seen, todo = set(), list(starts)
    while todo:
        f = todo.pop()
        if f in seen:
            continue
        seen.add(f)
        if PP(f).suffix in CODE:                       # a document mentions files; it does not run them
            todo += [x for x in edges.get(f, {}).get("files", []) if x not in seen]
    return seen


def analyse(root=ROOT) -> dict:
    files = tracked(root)
    reg, m = load(root)
    edges = graph(files, root)
    back, dir_back = defaultdict(set), defaultdict(set)
    for f, e in edges.items():
        for x in e["files"]:
            back[x].add(f)
        for d in e["dirs"]:
            dir_back[d].add(f)
    starts = [e["path"] for e in reg["entry_points"] if e["status"] == "ACTIVE"]
    active = reachable(starts, edges)
    tests = [f for f in files if is_test(f)]
    same = defaultdict(list)
    for f, blob in files.items():
        same[blob].append(f)
    return dict(files=files, registry=reg, map=m, edges=edges, back=back, dir_back=dir_back, active=active, tests=set(tests), same=same)


def row(path: str, a: dict) -> dict:
    ar = area(path, a["map"]["areas"]) or {}
    comp = max((c for c in a["registry"]["components"] if c.get("path") and (path == c["path"] or path.startswith(c["path"].rstrip("/") + "/"))),
               key=lambda c: len(c["path"]), default=None)
    consumers = sorted(a["back"].get(path, ()))
    via = next((str(d) for d in PP(path).parents if str(d) in a["dir_back"]), "")
    code = PP(path).suffix in CODE
    if comp and path == comp["path"]:
        status = comp["status"]
    elif path in a["tests"]:
        status = "ACTIVE" if ar.get("status") != "ARCHIVED" else "ARCHIVED"
    elif path in a["active"]:
        status = "ACTIVE"
    elif ar.get("status"):
        status = ar["status"]
    else:
        status = "RESEARCH_ONLY" if consumers or via and not code else "UNKNOWN"      # used, but by nothing in production
    dup = [x for x in a["same"][a["files"][path]] if x != path]
    pinned = consumers or via or path in a["active"] or a["edges"].get(path, {}).get("dynamic")
    return {"path": path, "type": PP(path).suffix.lstrip(".") or "none", "category": ar.get("category", ""), "purpose": (comp or ar).get("purpose", ""),
            "component": (comp or {}).get("id") or ar.get("component", ""), "version": (comp or {}).get("version", ""), "status": status,
            "dependencies": len(a["edges"].get(path, {}).get("files", [])), "consumers": len(consumers), "consumed_through_directory": via,
            "tests": ";".join(x for x in consumers if x in a["tests"])[:300], "docs": ";".join(x for x in consumers if x.endswith(".md"))[:300],
            "canonical_location": path if ar else "", "relocation_safe": "no: has consumers" if pinned else "not proven: no static consumer found",
            "identical_copies": len(dup), "git_blob": a["files"][path]}


def duplicates(a: dict) -> list:
    out = []
    for blob, paths in a["same"].items():
        if len(paths) > 1 and (Path(ROOT) / paths[0]).exists() and (Path(ROOT) / paths[0]).stat().st_size > 200:
            keep = sorted(paths, key=lambda p: (p not in a["active"], -len(a["back"].get(p, ())), len(p), p))
            out.append({"git_blob": blob, "bytes": (Path(ROOT) / paths[0]).stat().st_size, "most_used_copy": keep[0], "copies": keep[1:]})
    return sorted(out, key=lambda d: -d["bytes"] * len(d["copies"]))


def games(files) -> dict:
    out = defaultdict(lambda: {"pregame": [], "postgame": [], "other": []})
    for f in files:
        m = GAME.search(f)
        if not m or f.startswith(OUT):
            continue
        if re.search(r"final|postgame|grad|postmortem|review|result|gamebook|original_forecasts|lesson|pbp_log", f):
            stage = "postgame"
        elif re.search(r"pregame|packet|dashboard/data|snapshots/|price_freeze|direct_lines|qb_evidence|recall|dual_board", f):
            stage = "pregame"
        else:
            stage = "other"
        out[m.group(0)][stage].append(f)
    return out


def _gz(path: Path, text: str):
    with open(path, "wb") as fh, gzip.GzipFile(filename="", fileobj=fh, mode="wb", mtime=0) as g:
        g.write(text.encode())


def build(root=ROOT) -> dict:
    a = analyse(root)
    out = Path(root) / OUT
    out.mkdir(parents=True, exist_ok=True)
    rows = [row(p, a) for p in sorted(a["files"])]
    buf = io.StringIO()
    w = csv.DictWriter(buf, rows[0].keys(), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    _gz(out / "files.csv.gz", buf.getvalue())
    code = {f: e for f, e in a["edges"].items() if PP(f).suffix in CODE and (e["files"] or e["dirs"] or e["env"])}
    _gz(out / "dependency_graph.json.gz", json.dumps(code, sort_keys=True, indent=0))
    dup = duplicates(a)
    _gz(out / "identical_files.json.gz", json.dumps(dup, indent=0))
    index = [{"game_id": g, "season": int(g[:4]), "week": int(g[5:7]), "away": g.split("_")[2], "home": g.split("_")[3], **{k: len(v) for k, v in s.items()}} for g, s in sorted(games(a["files"]).items())]
    (Path(root) / "docs/ghost6/08_game_research").mkdir(parents=True, exist_ok=True)
    (Path(root) / "docs/ghost6/08_game_research/games.json").write_text(json.dumps(index, indent=0) + "\n")
    env = defaultdict(list)
    for f, e in code.items():
        for v in e["env"]:
            env[v].append(f)
    orphans = [r["path"] for r in rows if not r["consumers"] and r["type"] in ("py", "sh", "js", "mjs") and not is_test(r["path"])
               and not r["path"].endswith(("__init__.py", "__main__.py")) and r["status"] in ("UNKNOWN", "ACTIVE") and r["path"] not in a["active"]]
    doc = {"schema": "ghost6-inventory/1", "commit": git("rev-parse", "HEAD", root=root).strip(), "files": len(rows), "unmapped": [r["path"] for r in rows if not r["category"]],
           "by_status": dict(Counter(r["status"] for r in rows)), "by_category": dict(sorted(Counter(r["category"] for r in rows).items())),
           "code_files_reachable_from_production": sum(PP(f).suffix in CODE for f in a["active"]), "code_with_no_static_consumer": orphans,
           "dynamic_discovery": sorted(f for f, e in code.items() if e["dynamic"] and f in a["active"]),
           "environment_variable_names": {k: sorted(v)[:8] for k, v in sorted(env.items())},
           "identical_file_groups": len(dup), "identical_code_groups": [d for d in dup if PP(d["most_used_copy"]).suffix in {".py", ".sh", ".js"}],
           "sha256": {n: hashlib.sha256((out / n).read_bytes()).hexdigest() for n in ("files.csv.gz", "dependency_graph.json.gz", "identical_files.json.gz")}}
    (out / "summary.json").write_text(json.dumps(doc, indent=1) + "\n")
    return doc


BEGIN, END = "<!-- generated: python -m tools.ghost6_inventory docs -->", "<!-- /generated -->"


def table(cat: str, a: dict) -> str:
    def link(p):
        return f"[{p}](../../../{p})"
    lines, sub = [], None
    comps = [c for c in a["registry"]["components"] if c["category"] == cat]
    for c in comps:
        if c.get("group") != sub or not lines:
            sub = c.get("group")
            lines += ["", f"### {sub}" if sub else "### Components", "", "| Component | Status | Authoritative file | What it does | Inputs | Output | Tests |", "|---|---|---|---|---|---|---|"]
        p = c.get("path")
        t = sorted(x for x in a["back"].get(p, ()) if x in a["tests"]) if p else []
        shown = ", ".join(link(x) for x in t[:3]) + (f" and {len(t) - 3} more" if len(t) > 3 else "") or "none found"
        lines.append(f"| `{c['id']}`{' ' + c['version'] if c.get('version') else ''} | {c['status']} | {link(p) if p else 'none exists'} | {c['purpose']} | {c.get('inputs', '')} | {c.get('output', '')} | {shown if p else ''} |")
    eps = [e for e in a["registry"]["entry_points"] if e["category"] == cat]
    if eps:
        lines += ["", "### Entry points", "", "| File | Status | Runs on | Schedule (UTC) | Purpose |", "|---|---|---|---|---|"]
        lines += [f"| {link(e['path'])} | {e['status']} | {e['runs_on']} | {e.get('schedule', '')} | {e['purpose']} |" for e in eps]
    ar = [x for x in a["map"]["areas"] if x["category"] == cat]
    lines += ["", "### Where files of this category live", "", "| Path | Default status | Holds |", "|---|---|---|"]
    lines += [f"| `{x['path']}` | {x.get('status', 'by use')} | {x['purpose']} |" for x in ar]
    return "\n".join(lines).strip()


def docs(root=ROOT, write=True) -> list:
    a, stale = analyse(root), []
    for d in sorted((Path(root) / "docs/ghost6").glob("[01][0-9]_*")):
        f = d / "README.md"
        text = f.read_text()
        body = f"{BEGIN}\n{table(d.name, a)}\n{END}"
        new = text[:text.index(BEGIN)] + body + text[text.index(END) + len(END):] if BEGIN in text else text.rstrip() + "\n\n" + body + "\n"
        if new != text:
            stale.append(str(f.relative_to(root)))
            if write:
                f.write_text(new)
    return stale


def compare(base: str, root=ROOT) -> dict:
    old = {r.split("\t", 1)[1]: r.split()[2] for r in git("ls-tree", "-r", "-z", base, root=root).split("\0") if r}
    new = tracked(root)
    held = defaultdict(list)
    for f, b in new.items():
        held[b].append(f)
    gone = sorted(set(old) - set(new))
    return {"base": base, "files_before": len(old), "files_now": len(new), "added": len(set(new) - set(old)),
            "moved": {f: held[old[f]][0] for f in gone if old[f] in held}, "deleted_content": [f for f in gone if old[f] not in held],
            "changed": sorted(f for f in old if f in new and old[f] != new[f])}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["build", "docs", "show", "game", "compare"])
    ap.add_argument("target", nargs="?")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        d = build()
        print(json.dumps({k: d[k] for k in ("files", "by_status", "by_category", "identical_file_groups", "code_files_reachable_from_production")} | {"unmapped": len(d["unmapped"]), "orphan_code": len(d["code_with_no_static_consumer"])}))
    elif a.cmd == "docs":
        print("DOCS_UPDATED", docs())
    elif a.cmd == "show":
        an = analyse()
        print(json.dumps(row(a.target, an) | {"used_by": sorted(an["back"].get(a.target, ())), "uses": an["edges"].get(a.target, {})}, indent=1))
    elif a.cmd == "compare":
        print(json.dumps(compare(a.target), indent=1))
    else:
        print(json.dumps(games(tracked()).get(a.target, {}), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

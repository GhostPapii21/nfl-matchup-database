"""Ghost6 CLI.

    python -m ghost6 ingest                 # native ledger lessons + PR 290/291 intake -> memory (idempotent)
    python -m ghost6 verify                 # memory integrity + per-lesson verification report
    python -m ghost6 recall --game G [--as-of T] [--entrypoint E]
    python -m ghost6 health [--out DIR]     # health.json + HEALTH.md
    python -m ghost6 manifest [--out FILE]  # intelligence consumption manifest
    python -m ghost6 reconcile              # jobs: recover stalled, list dead letters
    python -m ghost6 continuity-marker      # write this environment's continuity marker
    python -m ghost6 backup --out FILE | restore --archive FILE --root DIR
    python -m ghost6 film-submit --file F --principal NAME
    python -m ghost6 serve [--host H --port P]
    python -m ghost6 schema                 # print the GraphQL SDL
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _dump(obj):
    print(json.dumps(obj, indent=1, sort_keys=True, default=str))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ghost6")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("ingest")
    v = sp.add_parser("verify")
    v.add_argument("--out")
    r = sp.add_parser("recall")
    r.add_argument("--game", action="append", required=True)
    r.add_argument("--as-of")
    r.add_argument("--entrypoint", default="ghost6.jobs.pregame_recall")
    r.add_argument("--out")
    h = sp.add_parser("health")
    h.add_argument("--out")
    h.add_argument("--no-graphql", action="store_true")
    m = sp.add_parser("manifest")
    m.add_argument("--out")
    sp.add_parser("reconcile")
    c = sp.add_parser("continuity-marker")
    c.add_argument("--run-id")
    b = sp.add_parser("backup")
    b.add_argument("--out", required=True)
    rs = sp.add_parser("restore")
    rs.add_argument("--archive", required=True)
    rs.add_argument("--root", required=True)
    f = sp.add_parser("film-submit")
    f.add_argument("--file", required=True)
    f.add_argument("--principal", required=True)
    s = sp.add_parser("serve")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8080)
    sp.add_parser("schema")
    a = ap.parse_args(argv)

    from ghost6.memory import MemoryStore
    if a.cmd == "schema":
        from ghost6.gql.api import sdl
        print(sdl())
        return 0
    if a.cmd == "serve":
        from ghost6.gql.server import serve
        serve(a.host, a.port)
        return 0
    if a.cmd == "restore":
        st = MemoryStore.restore(a.archive, a.root)
        _dump(st.verify())
        return 0
    store = MemoryStore()
    if a.cmd == "ingest":
        from ghost6.intake import ingest_known_intakes
        from ghost6.lessons import ingest_native_ledger
        _dump({"native": ingest_native_ledger(store), "intake": ingest_known_intakes(store)})
    elif a.cmd == "verify":
        from ghost6.lessons import verification_report
        rep = {"memory": store.verify(), "lessons": verification_report()}
        if a.out:
            Path(a.out).write_text(json.dumps(rep, indent=1, sort_keys=True, default=str) + "\n")
        _dump({"memory_ok": rep["memory"]["ok"], "lessons_fully_verified": rep["lessons"]["lessons_fully_verified"],
               "missing_field_counts": rep["lessons"]["missing_field_counts"]})
        return 0 if rep["memory"]["ok"] else 1
    elif a.cmd == "recall":
        from ghost6.recall import guard
        rs = guard(a.entrypoint, a.game, a.as_of, out_dir=a.out, store=store)
        _dump([{k: x.get(k) for k in ("game_id", "state", "blockers", "degraded", "receipt_id")} for x in rs])
    elif a.cmd == "health":
        from ghost6.health import health_report, to_markdown
        rep = health_report(store, probe_graphql=not a.no_graphql)
        if a.out:
            d = Path(a.out)
            d.mkdir(parents=True, exist_ok=True)
            (d / "health.json").write_text(json.dumps(rep, indent=1, sort_keys=True, default=str) + "\n")
            (d / "HEALTH.md").write_text(to_markdown(rep))
        print(to_markdown(rep))
    elif a.cmd == "manifest":
        from ghost6.registry import manifest
        rows = manifest()
        if a.out:
            Path(a.out).write_text(json.dumps(rows, indent=1, sort_keys=True, default=str) + "\n")
        _dump([{k: r[k] for k in ("artifactId", "exists", "orphaned")} for r in rows])
    elif a.cmd == "reconcile":
        from ghost6.jobs import JobQueue
        _dump(JobQueue(store).reconcile())
    elif a.cmd == "continuity-marker":
        from ghost6.continuity import status, write_marker
        write_marker(store, a.run_id)
        _dump(status(store))
    elif a.cmd == "backup":
        _dump(store.backup(a.out))
    elif a.cmd == "film-submit":
        from ghost6.film_intake import submit
        _dump(submit(json.loads(Path(a.file).read_text()), principal=a.principal, store=store))
    return 0


if __name__ == "__main__":
    sys.exit(main())

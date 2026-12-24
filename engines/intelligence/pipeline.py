"""Runs the mandatory chain for one game inside a game bundle, and checks a stored run.

    python -m tools.ghost6_game_bundle --game-id 2026_16_HOU_PHI --stage pregame --full-intelligence --validate   # the entry point
    python -m engines.intelligence.pipeline audit --run <run folder> --deep                                       # re-run and compare

The bundle calls `before` (both boards, fourteen stages, analyst forecast), then the three simulations, then `after`.
Each part is its own process so a 2 GB machine never holds two of them. `audit --deep` recomputes the stages from the
frozen inputs, so a hand-edited artifact with matching hashes is still caught.
"""
from __future__ import annotations

import argparse
import gzip
import json
import shutil
import subprocess
import sys
from pathlib import Path

from engines.intelligence import contract as C
from engines.intelligence.contract import After as A, Stage as S

ROOT = Path(__file__).resolve().parents[2]
BRANCH = "origin/data/learning-state"


def find_prices(game_id, cutoff, root=ROOT):
    """The newest saved quotes taken at or before the cutoff. Later quotes are never used."""
    from engines.intelligence.stages import _utc
    rel = f"pregame/direct_lines/{game_id}.json"
    git = lambda *a: subprocess.run(["git", *a], cwd=root, capture_output=True, text=True).stdout
    def ok(raw):
        try:
            d = json.loads(raw)
            return d if d.get("game_id") == game_id and _utc(d["retrieved_utc"]) <= _utc(cutoff) else None
        except (ValueError, KeyError, TypeError):
            return None
    p = Path(root) / rel
    d = ok(p.read_text()) if p.is_file() else None
    for h in ([] if d else git("log", "--format=%H", "-n", "40", "--", rel).split()):
        d = ok(git("show", f"{h}:{rel}"))
        if d:
            break
    return d


def freeze_inputs(run, game_id, cutoff, root=ROOT, tickets=None):
    """Copy what the stages read into the run, so the run can be re-executed later from its own files."""
    run, root = Path(run), Path(root)
    d = run / "intelligence/inputs"
    d.mkdir(parents=True, exist_ok=True)
    recall = json.loads((run / "learning_recall/recall.json").read_text()) if (run / "learning_recall/recall.json").is_file() else {}
    ids = {x["lesson_id"] for x in recall.get("lessons") or []}
    p = root / "research/learning_memory/ledger.json"
    led = [x for x in (json.loads(p.read_text()).get("lessons") or []) if x["lesson_id"] in ids] if p.is_file() else []
    qb = root / "pregame/qb_evidence" / f"{game_id}.json"
    for name, doc in (("prices.json", find_prices(game_id, cutoff, root)), ("qb_evidence.json", json.loads(qb.read_text()) if qb.is_file() else None), ("lessons.json", {"lessons": led}), ("owner_tickets.json", tickets)):
        if doc is not None:
            (d / name).write_bytes(C.canonical(doc))


def context(run, game_id, cutoff, root=ROOT):
    from engines.intelligence.stages import Context
    run = Path(run)
    j = lambda p: json.loads(p.read_text()) if p.is_file() else None
    receipt = j(run / "evidence/dual_board_receipt.json") or {}
    boards = {k: C.digest((run / f"{k}/{k}.html").read_bytes()) for k in ("tactical_v5", "rushing_v4") if (run / f"{k}/{k}.html").is_file()}
    want = {k: ((receipt.get("artifacts") or {}).get(k) or {}).get("sha256") for k in boards}
    boards = {k: v for k, v in boards.items() if want[k] == v}          # a board that is not the rendered one does not count
    i = run / "intelligence/inputs"
    c = Context(game_id, cutoff, json.loads(gzip.decompress((run / "evidence/board.json.gz").read_bytes())), j(run / "learning_recall/recall.json"), receipt, j(i / "prices.json"), j(i / "qb_evidence.json"), j(i / "lessons.json"), artifacts=boards, root=root)
    c.owner_tickets = j(i / "owner_tickets.json")
    return c


def before(run, game_id, run_id, cutoff, root=ROOT):
    """Stages 1 to 14, the gate, then the analyst forecast. Returns the recorder."""
    from engines.intelligence import decide, stages
    c, rec = context(run, game_id, cutoff, root), C.Recorder(run, game_id, run_id, cutoff)
    stages.run(c, rec)
    C.require_pre_projection_chain(rec.receipts, game_id, run_id, cutoff, protected=False, root=run)
    rec.record(A.ANALYST, decide.analyst(c, rec.out), inputs={"frozen": c.inputs(), "upstream": [r.output_hash for r in rec.receipts]}, sources=c.timestamps(), model="intelligence-analyst/1")
    return rec


def require_ready_for_simulation(run, game_id=None, cutoff=None):
    """Fail closed: the fourteen stages and the frozen analyst forecast exist, verify, and belong to this game and time."""
    rs = C.load_receipts(run)
    if len(rs) < C.SEQUENCE[A.ANALYST]:
        raise C.IntelligenceGateError("Missing, duplicated or out-of-order intelligence stage")
    r = rs[0]
    if (game_id and r.game_id != game_id) or (cutoff and r.evidence_cutoff != cutoff):
        raise C.IntelligenceGateError("Incompatible intelligence receipt")
    C.require_decision_chain(rs[:C.SEQUENCE[A.ANALYST]], r.game_id, r.run_id, r.evidence_cutoff, through=A.ANALYST, protected=False, root=run)
    b = C.blockers(rs)
    return {"status": "VERIFIED", "run_id": r.run_id, "evidence_cutoff": r.evidence_cutoff, "stages": len(C.MANDATORY_PRE_PROJECTION), "chain_head": C.receipt_hash(rs[C.SEQUENCE[A.ANALYST] - 1]), "protected_certification": "BLOCKED" if b else "OPEN", "blockers": sorted(b)}


def after(run, result, folder, root=ROOT):
    """Simulation reading, reconciliation, certification and the decision stages."""
    from engines.intelligence import decide
    from engines.intelligence.stages import opportunity
    rs = C.load_receipts(run)
    first = rs[0]
    c = context(run, first.game_id, first.evidence_cutoff, root)
    if len(rs) != C.SEQUENCE[A.ANALYST]:
        raise C.IntelligenceGateError("the decision stages start right after the analyst forecast")
    require_ready_for_simulation(run, first.game_id, first.evidence_cutoff)
    rec = C.Recorder(run, first.game_id, first.run_id, first.evidence_cutoff, rs)
    again = opportunity(c, rec.out)[0]                      # rebuilds the paired draws; they must be the same draws
    if C.digest(json.loads(C.canonical(again))) != rs[C.SEQUENCE[S.OPPORTUNITY] - 1].output_hash:
        raise C.IntelligenceGateError("Opportunity draws do not reproduce")
    c.stage_blockers = C.blockers(rs)
    c.critical = {r.stage.value: list(r.critical_blockers) for r in rs if r.critical_blockers}
    decide.after(c, rec, result, folder)
    from engines.intelligence import board
    (Path(run) / "intelligence/decision_board.html").write_text(board.render(run))
    return rec


def stage_data(run, stage):
    return json.loads((Path(run) / f"intelligence/stages/{C.SEQUENCE[stage]:02d}_{stage.value}.json").read_text())["data"]


def summary(run):
    """What the bundle manifest says about the chain."""
    rs = C.load_receipts(run)
    b = C.blockers(rs)
    out = {"schema": C.VERSION, "run_id": rs[0].run_id, "stages_recorded": len(rs), "stages_required": len(C.DECISION_CHAIN), "receipts": "intelligence/receipts.json", "chain_head": C.receipt_hash(rs[-1]), "order": [r.stage.value for r in rs],
           "protected_certification": "BLOCKED" if b else "OPEN", "blocked_by": b, "analyst_forecast": f"intelligence/stages/{C.SEQUENCE[A.ANALYST]:02d}_{A.ANALYST.value}.json"}
    if len(rs) == len(C.DECISION_CHAIN):
        e, r = stage_data(run, A.ELIGIBILITY), stage_data(run, A.RECONCILIATION)
        out |= {"board": "intelligence/decision_board.html", "certification_counts": r["certification_counts"], "pick_status_counts": e["status_counts"], "reason_counts": e["reason_counts"], "slip_result": stage_data(run, A.SLIPS)["result"]}
    return out


def audit(run, deep=False, root=ROOT):
    """Problems with a stored run's chain. Empty means it verifies."""
    run, bad = Path(run), []
    try:
        rs = C.load_receipts(run)
        f = rs[0]
        C.require_decision_chain(rs, f.game_id, f.run_id, f.evidence_cutoff, through=rs[-1].stage, protected=False, root=run)
    except (C.IntelligenceGateError, IndexError, ValueError, KeyError) as exc:
        return [f"receipt chain: {exc}"]
    m = run / "manifest.json"
    if not m.is_file():
        bad.append("no run manifest")
    else:
        d = json.loads(m.read_text())
        i = d.get("intelligence") or {}
        if (d.get("game_id"), d.get("evidence_cutoff")) != (f.game_id, f.evidence_cutoff) or i.get("run_id") != f.run_id or i.get("chain_head") != C.receipt_hash(rs[-1]):
            bad.append("run manifest does not match the receipt chain")
        for name in ["intelligence/receipts.json", *(r.artifact for r in rs)]:
            if (d["files"].get(name) or {}).get("sha256") != C.digest((run / name).read_bytes()):
                bad.append("changed after the manifest: " + name)
    if deep and not bad:
        bad += reexecute(run, rs, root)
    return bad


def reexecute(run, rs, root=ROOT):
    """Run the fourteen stages and the analyst again from the stored inputs and compare every output."""
    import tempfile
    if rs[0].code_sha256 != C.code_hash():
        return [f"cannot re-execute: the code changed since this run (check out {json.loads((Path(run) / 'manifest.json').read_text()).get('tested_commit')})"]
    with tempfile.TemporaryDirectory() as t:
        for part in ("evidence", "learning_recall", "tactical_v5", "rushing_v4", "intelligence/inputs"):
            if (Path(run) / part).is_dir():
                shutil.copytree(Path(run) / part, Path(t) / part)
        new = before(t, rs[0].game_id, rs[0].run_id, rs[0].evidence_cutoff, root).receipts
        return [f"does not reproduce: {a.stage.value}" for a, b in zip(rs, new) if a.output_hash != b.output_hash]


def authenticate(run, root=ROOT):
    """Compare a run's manifest with the copy on the durable branch."""
    if not Path(run).resolve().is_relative_to(Path(root).resolve()):
        return "NOT_IN_REPOSITORY"
    rel = (Path(run).resolve() / "manifest.json").relative_to(Path(root).resolve()).as_posix()
    p = subprocess.run(["git", "show", f"{BRANCH}:{rel}"], cwd=root, capture_output=True)
    if p.returncode:
        return "NOT_ON_DURABLE_BRANCH"
    return "MATCH" if p.stdout == (Path(run) / "manifest.json").read_bytes() else "DIFFERS"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["before", "after", "audit"])
    ap.add_argument("--run", required=True)
    ap.add_argument("--game-id")
    ap.add_argument("--run-id")
    ap.add_argument("--cutoff")
    ap.add_argument("--board", help="before: the pregame board file")
    ap.add_argument("--boards-dir", help="before: scratch folder for both canonical boards")
    ap.add_argument("--sims", help="after: folder with the simulation output")
    ap.add_argument("--owner-tickets")
    ap.add_argument("--deep", action="store_true")
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    run, root = Path(a.run), Path(a.root)
    if a.cmd == "audit":
        bad = audit(run, a.deep, root)
        print(json.dumps({"run": run.name, "problems": bad, "durable_copy": authenticate(run, root)}, indent=1))
        return 1 if bad else 0
    try:
        if a.cmd == "before":
            from tools.ghost6_game_bundle import place_boards
            place_boards(a.game_id, Path(a.board), Path(a.boards_dir), run, a.cutoff, root)
            freeze_inputs(run, a.game_id, a.cutoff, root, json.loads(Path(a.owner_tickets).read_text()) if a.owner_tickets else None)
            rec = before(run, a.game_id, a.run_id, a.cutoff, root)
        else:
            res = Path(a.sims) / "result.json"
            rec = after(run, json.loads(res.read_text()) if res.is_file() else None, a.sims, root)
    except C.IntelligenceGateError as exc:
        print(f"INTELLIGENCE_GATE_BLOCKED {exc}", file=sys.stderr)
        return 5
    print(f"INTELLIGENCE {a.cmd} game={rec.game_id} stages={len(rec.receipts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

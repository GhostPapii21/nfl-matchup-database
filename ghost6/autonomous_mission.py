"""Research-only mission planning adapter for the existing Ghost6 JobQueue.

No engine parameters, publication gates or production handlers are modified.
Handlers must return independently verifiable evidence; a successful job alone
does not establish research acceptance.
"""
from ghost6.core import content_hash

SOURCE = "https://appliedaihub.org/blog/the-10-line-prompt-autonomous-ai-agent/"
MAX_REFINEMENTS = 2

def plan(queue, mission, tasks, *, deadline):
    """Validate a dependency graph before enqueuing any jobs."""
    if not isinstance(mission, str) or not mission.strip() or not tasks or not deadline:
        raise ValueError("mission, tasks and deadline required")
    from ghost6.core import parse_ts
    parse_ts(deadline)
    by_id = {}
    for t in tasks:
        for field in ("id", "why", "kind", "acceptance"):
            if not isinstance(t.get(field), str) or not t[field].strip():
                raise ValueError("missing task field: " + field)
        if t["id"] in by_id:
            raise ValueError("duplicate task")
        by_id[t["id"]] = t
    ordered = []
    pending = dict(by_id)
    while pending:
        ready = [k for k,t in pending.items()
                 if set(t.get("requires", [])) <= set(ordered)]
        if not ready:
            raise ValueError("cycle or unknown dependency")
        for k in ready:
            ordered.append(k)
            del pending[k]
    mid = content_hash({"mission": mission, "tasks": tasks, "deadline": deadline})
    keys = {k: "aio:" + mid + ":" + k for k in ordered}
    for k in ordered:
        t = by_id[k]
        queue.enqueue(t["kind"], idempotency_key=keys[k],
                      requires=[keys[d] for d in t.get("requires", [])],
                      deadline=deadline, max_attempts=3,
                      payload={"mission": mission, "task": t,
                               "research_only": True,
                               "max_refinements": MAX_REFINEMENTS})
    return keys

def evaluate(result, verify_evidence):
    """Require a caller-supplied independent verifier, not self-reported success."""
    if not isinstance(result, dict) or result.get("accepted") is not True:
        return False
    refs = result.get("evidence")
    return (isinstance(refs, list) and bool(refs)
            and all(isinstance(r, str) and r.strip() and verify_evidence(r)
                    for r in refs))

def refinement_action(result, refinements, verify_evidence):
    if type(refinements) is not int or not 0 <= refinements <= MAX_REFINEMENTS:
        raise ValueError("invalid refinement count")
    if evaluate(result, verify_evidence):
        return "accepted"
    if refinements == MAX_REFINEMENTS:
        return "blocked"
    return "refine"

import pytest
from ghost6.autonomous_mission import plan, evaluate, refinement_action

class Queue:
    def __init__(self):
        self.calls = []
    def enqueue(self, kind, **kw):
        self.calls.append((kind, kw))

def task(id, requires=()):
    return dict(id=id, kind="research", why="verify matchup",
                acceptance="source reconciled", requires=list(requires))

def test_dependency_order_and_stable_keys():
    q = Queue()
    tasks = [task("b", ["a"]), task("a")]
    keys = plan(q, "matchup", tasks, deadline="2026-12-17T00:00:00Z")
    assert q.calls[0][1]["idempotency_key"] == keys["a"]
    assert q.calls[1][1]["requires"] == [keys["a"]]
    assert q.calls[1][1]["payload"]["research_only"] is True
    assert plan(Queue(), "matchup", tasks, deadline="2026-12-17T00:00:00Z") == keys

@pytest.mark.parametrize("tasks", [[task("a", ["b"])],
    [task("a", ["b"]), task("b", ["a"])], [task("a"), task("a")]])
def test_invalid_graph_no_writes(tasks):
    q = Queue()
    with pytest.raises(ValueError):
        plan(q, "matchup", tasks, deadline="2026-12-17T00:00:00Z")
    assert not q.calls

def test_evidence_and_refinement_limit():
    verify = lambda ref: ref == "verified"
    assert not evaluate({"accepted": True}, verify)
    assert not evaluate({"accepted": True, "evidence": ["invented"]}, verify)
    assert evaluate({"accepted": True, "evidence": ["verified"]}, verify)
    assert refinement_action({}, 0, verify) == "refine"
    assert refinement_action({}, 2, verify) == "blocked"
    with pytest.raises(ValueError):
        refinement_action({}, 3, verify)

"""Several processes may open a brand-new memory at the same moment. None may fail."""
import multiprocessing as mp

from ghost6.memory import MemoryStore


def _open(root, gate, out):
    gate.wait()
    try:
        m = MemoryStore(root)
        m.close()
        out.put("ok")
    except Exception as exc:  # noqa: BLE001 - the failure itself is what the test reports
        out.put(repr(exc))


def test_simultaneous_first_open(tmp_path):
    ctx = mp.get_context("fork")
    for i in range(10):
        gate, out = ctx.Barrier(4), ctx.Queue()
        procs = [ctx.Process(target=_open, args=(tmp_path / str(i), gate, out)) for _ in range(4)]
        [p.start() for p in procs]
        got = [out.get(timeout=60) for _ in procs]
        [p.join() for p in procs]
        assert got == ["ok"] * 4

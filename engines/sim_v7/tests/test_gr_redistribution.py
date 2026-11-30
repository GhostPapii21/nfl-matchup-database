import numpy as np
import pytest
from engines.sim_v7.gr_redistribution import redistribute

def test_gr_missing_carries_and_yards_conserved():
    rng=np.random.default_rng(901)
    n=100_000
    missing=rng.poisson(8,size=n)
    yards=rng.normal(4*missing,4,size=n)
    existing=rng.poisson(np.array([12,7,2]),size=(n,3))
    r=redistribute(rng,missing,yards,[12,7,2],existing,max_uplift_fraction=.12)
    assert np.array_equal(r["carries"].sum(1)+r["other_carries"],missing)
    assert np.allclose(r["yards"].sum(1)+r["other_yards"],yards,rtol=0,atol=1e-8)
    assert (r["carries"]>=0).all()
    assert (r["other_carries"]>=0).all()
    assert (r["carries"]<=np.floor(.12*(missing+existing.sum(1)))[:,None]).all()

def test_gr_no_known_active_rusher_keeps_other():
    q=redistribute(np.random.default_rng(1),[10],[40],[0,0],[[4,2]])
    assert q["other_carries"].tolist()==[10]
    assert q["other_yards"].tolist()==[40]
    q=redistribute(np.random.default_rng(1),[10],[40],[],np.zeros((1,0)))
    assert q["other_carries"].tolist()==[10]

@pytest.mark.parametrize("missing,yards,weights,existing",[
    ([-1],[1],[1],[[2]]),([2],[float("nan")],[1],[[2]]),
    ([2],[1],[1,2],[[2]]),([1.5],[3],[1],[[2]])])
def test_gr_invalid_missing_input_rejected(missing,yards,weights,existing):
    with pytest.raises(ValueError):
        redistribute(np.random.default_rng(1),missing,yards,weights,existing)

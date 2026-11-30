import pytest
from pipeline.opportunity_snapshot import factors, snapshot, spatial_opportunity

def test_accounting():
    s=snapshot([dict(possessions=10,plays=60,dropbacks=40,targets=31),dict(possessions=9,plays=55,dropbacks=35,targets=25)],35)
    assert s["mean_targets"]==28 and s["p10"]==25 and s["p90"]==31
    assert s["suppression25"]==.5
    assert factors(10,60,40,31)["target_conversion"]==31/40

def test_spatial_conservation():
    a=spatial_opportunity(32,[.5,.3,.2],[[.7,.3],[.6,.4],[.1,.9]])
    assert sum(a)==pytest.approx(32)
    assert a[0]==pytest.approx(32*(.5*.7+.3*.6+.2*.1))

@pytest.mark.parametrize("v",[(12,4,5,3),(0,1,0,0),(-1,0,0,0)])
def test_bad_counts(v):
    with pytest.raises(ValueError): factors(*v)

@pytest.mark.parametrize("ps,sh",[([.5,.3],[[.5,.5],[.5,.5]]),([.5,.5],[[.6,.6],[.5,.5]])])
def test_bad_allocations(ps,sh):
    with pytest.raises(ValueError):spatial_opportunity(30,ps,sh)

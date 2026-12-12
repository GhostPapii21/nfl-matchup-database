from tools.autonomous_engine_adapters import market_audit
from engines.autonomous_learning import stamp

def test_four_books():
    def q(line,t="2026-12-06T15:00:00Z"):
        return dict(line=line,last_update=t,prices={"Over":-110,"Under":-110})
    b={"books":{"markets":{"rushing_yards|Player":{"sides":["Over","Under"],"books":{
        "fanduel":q(60.5),"draftkings":q(60.5),"pinnacle":q(61.5),"betmgm":q(60.5)}}}}}
    x=market_audit(b,stamp("2026-12-06T16:00:00Z"))
    assert len(x["groups"])==2
    assert len(x["books_seen"])==4
    b["books"]["markets"]["rushing_yards|Player"]["books"]["betmgm"]=q(60.5,"2026-12-05T15:00:00Z")
    assert len(market_audit(b,stamp("2026-12-06T16:00:00Z"))["rejected"])==1

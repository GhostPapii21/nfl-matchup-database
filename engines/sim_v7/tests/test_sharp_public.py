"""Sharp 2026 HTML tables: capture is schema-validated and provenance-preserving."""
import json
import pytest
from pathlib import Path
from engines.sim_v7 import advanced_sources as A
from tools.refresh_sharp_public_2026 import parse, capture, NAMES, PAGES


def make_page(kind):
    rows=[]
    if kind=="line":
        rows.append("<tr>"+"".join("<th>"+x+"</th>" for x in
          ["Team","Pressure Rate Allowed","No Blitz Pressure Rate Allowed",
           "Time to Throw","Yards Before Contact Per RB Rush","Rush Stuff Rate"])+"</tr>")
        for name in NAMES:
            rows.append("<tr><td>"+name+"</td><td>30.4</td><td>27.8</td><td>2.7</td><td>1.0</td><td>15.1</td></tr>")
    else:
        rows.append("<tr>"+"".join("<th>"+x+"</th>" for x in
          ["#","Offense","11","12","13","21","22","2+ TE","2+ RB","3+ WR","Plays"])+"</tr>")
        for i,(name,abbr) in enumerate(NAMES.items()):
            rows.append(f"<tr><td>{i+1}</td><th>{abbr} {name}</th>"+
                        "<td>52%</td><td>39%</td><td>3%</td><td>4%</td><td>0%</td>"+
                        "<td>42%</td><td>6%</td><td>55%</td><td>602</td></tr>")
    return "<html><table>"+"".join(rows)+"</table></html>"


def test_parse_both_32_team_sources():
    x=parse(make_page("line"),"line")
    y=parse(make_page("personnel"),"personnel")
    assert len(x)==32 and len(y)==32
    assert x["CIN"]["pressure_rate_allowed"]==.304
    assert y["NO"]["packages"]["11"]==.52


def test_reject_source_shape_changes():
    with pytest.raises(ValueError):
        parse("<html><table><tr><th>WRONG</th></tr></table></html>","line")
    with pytest.raises(ValueError):
        parse(make_page("line").replace("Cincinnati Bengals","UNKNOWN TEAM"),"line")


def test_snapshot_writes_only_if_both_sources_valid(tmp_path):
    out=tmp_path/"sharp.json"
    doc=capture(out,lambda url:make_page("line" if url==PAGES["line"] else "personnel"))
    assert len(doc["teams"])==32
    assert json.loads(out.read_text())["teams"]["CIN"]["line"]["pressure_rate_allowed"]==.304
    out.unlink()
    with pytest.raises(ValueError):
        capture(out,lambda url:make_page("line") if url==PAGES["line"] else "<html>bad</html>")
    assert not out.exists()


def test_advanced_adapter_rejects_missing_and_accepts_current_source(tmp_path,monkeypatch):
    monkeypatch.setattr(A.D,"REPO",str(tmp_path))
    assert A.sharp_2026("NO")["status"]=="MISSING_PUBLIC_CAPTURE"
    dest=tmp_path/A.SHARP_PUBLIC
    dest.parent.mkdir(parents=True)
    capture(dest,lambda url:make_page("line" if url==PAGES["line"] else "personnel"))
    status=A.sharp_2026("NO")
    assert status["status"]=="MEASURED_PUBLIC_2026"
    assert status["personnel"]["packages"]["11"]==.52

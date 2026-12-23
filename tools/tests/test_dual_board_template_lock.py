"""R5: the approved Tactical V5 and Rushing V4 templates cannot change by accident.

The golden file holds hashes of the page shell, the CSS, the JavaScript and every drawn tab for one fixed payload.
Only Rico approves a new golden: run this file directly with --write after he does.
"""
import copy
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools import ghost6_dual_board_render as R  # noqa: E402
from tools.dual_board_data import build_payload  # noqa: E402

GOLDEN = Path(__file__).with_name("golden") / "dual_board_template_lock.json"
BOARD = ROOT / "engines/sim_v7/tests/fixtures/week13_qb_boards/2026_13_BUF_NE.json.gz"
TABS = {"tactical": ["Field", "Zones", "QB", "Routes", "Packages"], "rushing": ["Team usage", "DEF weakness", "Combined"]}
NODE = r"""
const vm=require('node:vm'),doc=require('node:fs').readFileSync(0,'utf8');
const s=[...doc.matchAll(/<script(?:[^>]+)?>([\s\S]*?)<\/script>/g)].map(x=>x[1]),ev={};
const root={dataset:{kind:process.argv[1]},innerHTML:'',addEventListener:(k,v)=>ev[k]=v};
const c={document:{querySelector:q=>q==='#ghost6-payload'?{textContent:s[0]}:root}};
vm.createContext(c);vm.runInContext(s[1],c);
const out={},click=d=>ev.click({target:{closest:()=>({dataset:d})}}),p=JSON.parse(s[0]);
for(const team of [p.away,p.home]){click({team});for(const tab of JSON.parse(process.argv[2])){click({tab});out[team+'|'+tab]=root.innerHTML}}
process.stdout.write(JSON.stringify(out));
"""


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def payload():
    path = Path(__import__("tempfile").mkdtemp()) / "board.json"
    path.write_bytes(gzip.decompress(BOARD.read_bytes()))
    try:
        return build_payload(path)
    finally:
        shutil.rmtree(path.parent)


def shell(doc):
    """Page with the data removed, so only the template is left."""
    doc = re.sub(r'(<script type="application/json" id="ghost6-payload">).*?(</script>)', r"\1DATA\2", doc, flags=re.S)
    return re.sub(r'(name="ghost6-(?:payload-sha256|game-id)" content=")[^"]*', r"\1DATA", doc)


def tree(html):
    """Tags, classes, roles and inline styles in order; text and numbers dropped."""
    keep = re.findall(r"<(/?[a-zA-Z][\w-]*)([^>]*)>", html)
    return "\n".join(t + "|" + "|".join(sorted(re.sub(r"[\d.]+", "#", m) for m in re.findall(
        r'(?:class|role|style|viewBox)="[^"]*"', a))) for t, a in keep)


def drawn(p, kind):
    r = subprocess.run(["node", "-e", NODE, kind, json.dumps(TABS[kind])], input=R.render(p, kind), text=True, capture_output=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def snapshot(p):
    out = {"css_sha256": sha(R.CSS), "js_sha256": sha(R.JS), "components": dict(R.COMPONENTS), "titles": dict(R.TITLES)}
    for kind in TABS:
        d = drawn(p, kind)
        out[kind] = {"shell_sha256": sha(shell(R.render(p, kind))),
                     "tabs": {k: {"html_sha256": sha(v), "structure_sha256": sha(tree(v)), "elements": tree(v).count("\n") + 1}
                              for k, v in d.items()}}
    return out


needs_node = pytest.mark.skipif(not shutil.which("node"), reason="Node is needed to draw the boards")


@pytest.fixture(scope="module")
def golden():
    return json.loads(GOLDEN.read_text())


def test_page_shell_css_and_script_match_the_approved_templates(golden):
    p = payload()
    assert R.COMPONENTS == golden["components"] == {"tactical": "ghost6_tactical_intelligence_v5",
                                                    "rushing": "ghost6_rushing_intelligence_v4"}
    assert R.TITLES == golden["titles"]
    assert sha(R.CSS) == golden["css_sha256"], "approved CSS changed"
    assert sha(R.JS) == golden["js_sha256"], "approved board script changed"
    for kind in TABS:
        assert sha(shell(R.render(p, kind))) == golden[kind]["shell_sha256"], kind


@needs_node
def test_every_tab_draws_exactly_as_approved(golden):
    assert snapshot(payload()) == golden


@needs_node
def test_data_only_change_keeps_the_locked_template(golden):
    p = copy.deepcopy(payload())
    row = next(iter(p["teams"][p["away"]]["offense"]["roles"]["rushers"]))
    row["yards_pg"] = (row.get("yards_pg") or 0) + 7
    assert sha(shell(R.render(p, "rushing"))) == golden["rushing"]["shell_sha256"]
    got = drawn(p, "rushing")
    want = golden["rushing"]["tabs"]
    assert {k: sha(tree(v)) for k, v in got.items()} == {k: v["structure_sha256"] for k, v in want.items()}
    assert any(sha(v) != want[k]["html_sha256"] for k, v in got.items())


@pytest.mark.parametrize("name,old,new", [("CSS", "padding", "margin"), ("JS", "Combined", "Merged")])
def test_a_style_or_label_edit_breaks_the_lock(golden, monkeypatch, name, old, new):
    text = getattr(R, name)
    assert old in text
    monkeypatch.setattr(R, name, text.replace(old, new, 1))
    assert sha(shell(R.render(payload(), "rushing"))) != golden["rushing"]["shell_sha256"]


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        raise SystemExit("usage: python -m tools.tests.test_dual_board_template_lock --write (needs Rico's approval)")
    GOLDEN.parent.mkdir(exist_ok=True)
    GOLDEN.write_text(json.dumps(snapshot(payload()), indent=1, sort_keys=True) + "\n")

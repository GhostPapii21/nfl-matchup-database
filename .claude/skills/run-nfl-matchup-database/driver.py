"""Run and drive this repository from committed data: no network, no secrets, nothing written inside the repository
except the git-ignored data/nfl_matchups.sqlite. Run from the repository root.

    driver.py board [--week 16]          the game board -> /tmp/nfl-run/board.html
    driver.py dual GAME_ID               tactical and rushing boards -> /tmp/nfl-run/GAME_ID_{tactical,rushing}.html
    driver.py api [QUERY] [VARS_JSON]    start the GraphQL server, send one query, stop it
    driver.py smoke                      all of it, clicked through in a real browser, plus the SQLite and slip CLIs
"""
import argparse
import contextlib
import gzip
import hashlib
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = Path("/tmp/nfl-run")
sys.path.insert(0, str(ROOT))
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True
QUERY = "query($g: ID!, $t: DateTime!) { schemaVersion game(gameId: $g) { away home kickoffUtc isFinal } relevantLessons(gameId: $g, asOf: $t, first: 2) { totalCount } }"
VARS = {"g": "2026_16_HOU_PHI", "t": "2026-12-24T18:00:00Z"}


def board(week):
    from dashboard.build import render_site
    games = [json.loads(f.read_text()) for f in sorted((ROOT / "dashboard/data").glob(f"2026_{week:02d}_*.json"))]
    if not games:
        sys.exit(f"no dashboard/data files for week {week}")
    f = OUT / "board.html"
    f.write_text("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width, initial-scale=1'><body>" + render_site(games, max(g["board_built_utc"] for g in games)))
    print(f"{f}  {len(games)} games")
    return f


def dual(game):
    from tools import ghost6_dashboards as G
    from tools.dual_board_data import build_payload
    from tools.ghost6_dual_board_render import render
    week = int(game.split("_")[1])
    runs = sorted((ROOT / f"game_artifacts/2026/week_{week:02d}" / game / "runs").glob("*-pregame-*/evidence/board.json.gz"))
    if not runs:
        sys.exit(f"no committed pregame bundle for {game}")
    src = Path(tempfile.mkdtemp()) / f"{game}.json"            # the renderer reads the game id from the file name
    src.write_bytes(gzip.decompress(runs[-1].read_bytes()))
    p, out = build_payload(src, cutoff=json.loads(src.read_text())["board_built_utc"], repo=str(ROOT)), {}
    for b in G.load()["boards"]:
        k = b["renderer_kind"]
        out[k] = OUT / f"{game}_{k}.html"
        out[k].write_text(render(p, k))
        print(out[k])
    return out


@contextlib.contextmanager
def server():
    """The GraphQL server on a free port, with a throwaway token that is never written down."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    token = secrets.token_hex(16)
    env = os.environ | {"GHOST6_GRAPHQL_TOKENS": json.dumps({hashlib.sha256(token.encode()).hexdigest(): {"principal": "local", "roles": ["reader"]}})}
    p = subprocess.Popen([sys.executable, "-m", "ghost6", "serve", "--port", str(port)], cwd=ROOT, env=env, stdout=open(OUT / "api.log", "w"), stderr=subprocess.STDOUT)
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            if p.poll() is not None:
                sys.exit("server died: " + (OUT / "api.log").read_text()[-800:])
            with contextlib.suppress(OSError):
                urllib.request.urlopen(url + "/healthz", timeout=2)
                break
            time.sleep(.1)
        else:
            sys.exit("server never became healthy, see /tmp/nfl-run/api.log")
        yield url, token
    finally:
        p.terminate()
        p.wait(5)


def ask(url, token, query, variables):
    h = {"Content-Type": "application/json"} | ({"Authorization": f"Bearer {token}"} if token else {})
    try:
        r = urllib.request.urlopen(urllib.request.Request(url + "/graphql", json.dumps({"query": query, "variables": variables}).encode(), h), timeout=60)
    except urllib.error.HTTPError as e:
        r = e
    return json.loads(r.read())


def browse(page, script, size="1280x900"):
    r = subprocess.run(["node", str(HERE / "browse.cjs"), str(page), str(OUT / "shots"), size], input=script, text=True, capture_output=True)
    print(r.stdout + r.stderr, end="")
    return r.returncode == 0


def cli(*a, want):
    r = subprocess.run([sys.executable, *a], cwd=ROOT, capture_output=True, text=True)
    ok = r.returncode == 0 and want in r.stdout
    print(("ok   " if ok else "FAIL ") + " ".join(a)[:110] + ("" if ok else f"\n{(r.stdout + r.stderr)[-800:]}"))
    return ok


def smoke(game):
    f, d, good = board(int(game.split("_")[1])), dual(game), []
    index = [x.stem for x in sorted((ROOT / "dashboard/data").glob("_".join(game.split("_")[:2]) + "_*.json"))].index(game)
    good.append(browse(f, f"""
click .howto [data-knowball-on]
wait #home .gtile
ss home
count #home .gtile
click #home .gtile[data-enter="{index}"]
click [data-tab="players"]
wait .pc-tabs
text .gamebar [aria-current="true"]
ss game_players
"""))
    good.append(browse(d["tactical"], "click role=tab[name=\"Zones\"]\ncount #active-panel .zone\nss tactical\n"))
    good.append(browse(d["rushing"], "click role=tab[name=\"Combined\"]\ntext .title\nss rushing\n", "390x844"))
    with server() as (url, token):
        a, b = ask(url, token, QUERY, VARS | {"g": game}), ask(url, None, "{ schemaVersion }", {})
        good.append(not a.get("errors") and a["data"]["game"]["home"] == game.split("_")[3] and b["errors"][0]["extensions"]["code"] == "UNAUTHENTICATED")
        print(("ok   " if good[-1] else "FAIL ") + "graphql " + json.dumps(a)[:300])
    good += [cli("prepare.py", want="Verified"), cli("query.py", "--sql", "SELECT count(*) n FROM games", want='"n"')]
    t = OUT / "ticket.json"
    t.write_text(json.dumps({"tickets": [{"name": "A", "legs": [{"game_id": game, "player": "Nobody Real", "market": "rec_yds", "line": 50}]}]}))
    good.append(cli("-m", "rico_slips.coach", "before", str(t), want="not checked"))
    print("SMOKE PASSED" if all(good) else "SMOKE FAILED")
    return 0 if all(good) else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest="cmd", required=True)
    s.add_parser("board").add_argument("--week", type=int, default=16)
    s.add_parser("dual").add_argument("game")
    a = s.add_parser("api")
    a.add_argument("query", nargs="?", default=QUERY)
    a.add_argument("vars", nargs="?")
    s.add_parser("smoke").add_argument("--game", default=VARS["g"])
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.cmd == "board":
        board(a.week)
    elif a.cmd == "dual":
        dual(a.game)
    elif a.cmd == "api":
        with server() as (url, token):
            r = ask(url, token, a.query, json.loads(a.vars) if a.vars else VARS if a.query == QUERY else {})
        print(json.dumps(r, indent=1))
        return 1 if r.get("errors") else 0
    else:
        return smoke(a.game)
    return 0


if __name__ == "__main__":
    sys.exit(main())

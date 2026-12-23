"""Pull-and-open interactive GHOST6 dual boards for full game breakdowns (research only).

Builds, for every game in a week (or explicit dates), the canonical Tactical
Intelligence V5 and Rushing Intelligence V4 boards through the existing
``tools.dual_board_gate.prepare`` gate, then writes one self-contained
``index.html`` with a game selector that embeds both boards (their own tabs,
team switches and RB selector keep working), plus a machine-readable
``manifest.json`` listing every artifact and SHA-256.

Optional ``--with-sim`` runs the unchanged native sim_v7 engine (three methods,
n=100000) per game with the board's hash-verified roster snapshot and records
per-method trial counts honestly (a refused Bias method stays refused).
Optional ``--learning-dir`` freezes each pregame payload (with the mc
unconditional player forecasts when the sim ran) into a Ghost6 memory store so
the postgame comparator can grade it after the final.

Nothing here changes model weights, projection_ready or any known flag.
"""
from __future__ import annotations

import argparse
import base64
import glob
import gzip
import hashlib
import html
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

SCHEMA = "ghost6-dual-board-interactive/1"
BOARD_FILES = {"tactical_v5": "tactical_v5.html", "rushing_v4": "rushing_v4.html"}
MARKET_MAP = {
    "rush_att": "carries", "rush_yds": "rush_yds", "rush_td": "rush_tds",
    "targets": "targets", "receptions": "receptions", "rec_yds": "receiving_yds",
    "rec_td": "receiving_tds", "rush_rec_yds": "combined_yds",
    "pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "pass_yds",
    "pass_td": "pass_tds",
}
COUNT_METRICS = {"carries", "rush_tds", "targets", "receptions", "receiving_tds",
                 "attempts", "completions", "pass_tds"}


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def week_games(week: int, season: int = 2026, repo: Path = REPO) -> list[dict]:
    out = []
    for p in sorted(glob.glob(str(repo / "dashboard" / "data" / f"{season}_{week:02d}_*.json"))):
        b = json.loads(Path(p).read_bytes())
        g = b["game"]
        out.append({"game_id": g["game_id"], "path": p, "board": b,
                    "date": g["date"], "kickoff_et": g.get("kickoff_et"),
                    "home": g["home"], "away": g["away"], "week": g["week"]})
    return out


def roster_snapshot_for(board: dict, repo: Path = REPO) -> str | None:
    src = (board.get("sources") or {}).get("rosters") or {}
    want = src.get("sha256")
    if not want:
        return None
    for side in sorted((repo / "data/historical/nflverse").glob("roster_weekly_*.provenance.json")):
        try:
            doc = json.loads(side.read_bytes())
        except (OSError, ValueError):
            continue
        if doc.get("sha256") == want and (repo / doc.get("file", "")).is_file():
            return doc["file"]
    return None


def run_sim(game: dict, out_dir: Path, n: int, repo: Path = REPO) -> dict:
    """Run unchanged sim_v7 for one game; summarize the three methods honestly."""
    snap = roster_snapshot_for(game["board"], repo)
    sim_out = out_dir / "sim_v7" / game["game_id"]
    sim_out.mkdir(parents=True, exist_ok=True)
    # PR #376 contract: sim_v7 run needs a current-week input manifest. Build it first; if the
    # manifest refuses, record that refusal and do not run the sim (no fallback to older inputs).
    manifests = out_dir / "input_manifests"
    manifests.mkdir(parents=True, exist_ok=True)
    as_of = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    build = [sys.executable, "-m", "tools.build_input_manifest", "game", "--game", game["game_id"],
             "--as-of", as_of, "--cutoff", game["date"], "--out", str(manifests)]
    if snap:
        build += ["--roster-snapshot", snap]
    b = subprocess.run(build, cwd=repo, capture_output=True, text=True)
    manifest_file = manifests / f"{game['game_id']}.input_manifest.json"
    if b.returncode != 0 or not manifest_file.is_file():
        tail = (b.stdout + b.stderr).strip().splitlines()
        return {"game_id": game["game_id"], "rc": b.returncode or 1, "roster_snapshot": snap,
                "n_requested": n, "methods": {}, "three_methods_100k": False,
                "input_manifest": None,
                "error": "input manifest refused: " + (tail[-1] if tail else "no output")}
    cmd = [sys.executable, "-m", "engines.sim_v7.cli", "run", "--game", game["game_id"],
           "--n", str(n), "--cutoff", game["date"], "--out", str(sim_out),
           "--input-manifest", str(manifests)]
    if snap:
        cmd += ["--roster-snapshot", snap]
    p = subprocess.run(cmd, cwd=repo, capture_output=True, text=True)
    res = {"game_id": game["game_id"], "rc": p.returncode, "roster_snapshot": snap,
           "n_requested": n, "methods": {}, "three_methods_100k": False,
           "input_manifest": str(manifest_file)}
    f = sim_out / f"{game['game_id']}.sim_v7.json"
    if p.returncode != 0 or not f.is_file():
        tail = (p.stdout + p.stderr).strip().splitlines()
        res["error"] = next((l for l in reversed(tail) if "FAILED" in l), tail[-1] if tail else "no output")
        return res
    doc = json.loads(f.read_bytes())
    counts: dict[str, set] = {}
    for r in doc.get("records") or []:
        counts.setdefault(r.get("method"), set()).add(r.get("trial_count"))
    for m in ("mc", "bias", "gr"):
        tc = sorted(counts.get(m, set()), key=str)
        res["methods"][m] = {"trial_counts": tc, "ran_100k": bool(tc) and all(t == n for t in tc)}
    meta = doc.get("meta") or {}
    res["bias_mode"] = meta.get("bias_reweighting_mode")
    res["three_methods_100k"] = all(res["methods"][m]["ran_100k"] for m in ("mc", "bias", "gr"))
    res["path"] = str(f)
    res["sha256"] = sha256(f.read_bytes())
    return res


def sim_forecasts(sim_path: str, payload: dict, method: str = "mc") -> dict:
    """Player forecasts from sim unconditional means (median fallback), keyed by GSIS id."""
    doc = json.loads(Path(sim_path).read_bytes())
    teams = payload.get("players") or {}
    out: dict[str, dict] = {}
    for r in doc.get("unconditional_records") or []:
        pid = r.get("player_id")
        metric = MARKET_MAP.get(r.get("market"))
        if not pid or not metric or r.get("method") != method or pid not in teams:
            continue
        dist = r.get("distribution") or {}
        v = dist.get("mean", dist.get("median"))
        if not isinstance(v, (int, float)):
            continue
        # Keep the sim mean unrounded: rounding components separately breaks the
        # learning contract that rush_yds + receiving_yds == combined_yds.
        out.setdefault(pid, {"team": teams[pid].get("team"), "metrics": {}})["metrics"][metric] = v
    for row in out.values():
        m = row["metrics"]
        if "rush_yds" in m and "receiving_yds" in m:
            m["combined_yds"] = m["rush_yds"] + m["receiving_yds"]
    return out


def freeze_for_learning(store, payload_path: Path, forecasts: dict | None, published_at: str) -> dict:
    from ghost6.dual_board_learning import freeze_pregame
    payload = json.loads(payload_path.read_bytes())
    if forecasts:
        payload = dict(payload, forecasts=forecasts,
                       forecast_source="engines.sim_v7 unconditional mc means (research only)")
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    digest = sha256(raw)
    rec = freeze_pregame(store, raw, digest, published_at)
    return {"game_id": payload["game_id"], "pregame_sha256": digest,
            "forecast_players": len(forecasts or {}), "created": rec.get("created") if isinstance(rec, dict) else None}


def _pack(raw: bytes) -> str:
    return base64.b64encode(gzip.compress(raw, 9)).decode()


def build_index(entries: list[dict], week: int, generated: str) -> str:
    data = {"schema": SCHEMA, "week": week, "generated_utc": generated, "games": []}
    for e in entries:
        data["games"].append({
            "game_id": e["game_id"], "label": f"{e['away']} @ {e['home']}",
            "date": e["date"], "kickoff_et": e.get("kickoff_et"),
            "renderer_ready": e["receipt"].get("renderer_ready", False),
            "data_complete": e["receipt"].get("data_complete", False),
            "issues": e["receipt"].get("issues", []),
            "sim": e.get("sim"),
            "boards": {k: _pack(v) for k, v in e["html"].items()},
        })
    blob = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    return INDEX.replace("__DATA__", blob).replace("__WEEK__", str(week))


def build(week: int, out: Path, *, season: int = 2026, as_of: str | None = None,
          with_sim: bool = False, n: int = 100_000, learning_dir: str | None = None,
          repo: Path = REPO) -> dict:
    from tools.dual_board_gate import prepare
    games = week_games(week, season, repo)
    if not games:
        raise SystemExit(f"NO_GAMES: no dashboard boards for {season} week {week}")
    out.mkdir(parents=True, exist_ok=True)
    generated = as_of or now_utc()
    entries, manifest_games = [], []
    store = None
    if learning_dir:
        from ghost6.memory import MemoryStore
        store = MemoryStore(learning_dir)
    try:
        for g in games:
            receipt = prepare(g, out / "games", as_of=generated, repo=str(repo))
            gdir = out / "games" / g["game_id"]
            htmls = {}
            for key, fn in BOARD_FILES.items():
                p = gdir / fn
                if p.is_file():
                    htmls[key] = p.read_bytes()
            sim = run_sim(g, out, n, repo) if with_sim else None
            learn = None
            if store is not None and (gdir / "payload.json").is_file():
                fc = sim_forecasts(sim["path"], json.loads((gdir / "payload.json").read_bytes())) if sim and sim.get("path") else None
                try:
                    learn = freeze_for_learning(store, gdir / "payload.json", fc, generated)
                except Exception as exc:  # disclosed, never silently dropped
                    learn = {"game_id": g["game_id"], "error": f"{type(exc).__name__}: {exc}"}
            e = dict(g, receipt=receipt, html=htmls, sim=sim)
            entries.append(e)
            manifest_games.append({
                "game_id": g["game_id"], "date": g["date"], "kickoff_et": g.get("kickoff_et"),
                "renderer_ready": receipt.get("renderer_ready", False),
                "data_complete": receipt.get("data_complete", False),
                "issues": receipt.get("issues", []),
                "artifacts": {k: {"path": f"games/{g['game_id']}/{BOARD_FILES[k]}", "sha256": sha256(v)}
                               for k, v in htmls.items()},
                "sim": sim, "learning_freeze": learn,
            })
    finally:
        if store is not None:
            store.close()
    index = build_index(entries, week, generated).encode()
    (out / "index.html").write_bytes(index)
    manifest = {"schema": SCHEMA, "season": season, "week": week, "generated_utc": generated,
                "games": manifest_games, "game_count": len(manifest_games),
                "both_boards_ready": sum(1 for m in manifest_games if len(m["artifacts"]) == 2 and m["renderer_ready"]),
                "index": {"path": "index.html", "sha256": sha256(index)},
                "projection_ready": False, "research_only": True}
    if with_sim:
        manifest["sim_summary"] = {
            "ran": sum(1 for m in manifest_games if m["sim"] and m["sim"].get("path")),
            "failed": {m["game_id"]: m["sim"].get("error") for m in manifest_games if m["sim"] and not m["sim"].get("path")},
            "three_methods_100k": sum(1 for m in manifest_games if m["sim"] and m["sim"]["three_methods_100k"]),
        }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True))
    return manifest


INDEX = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="ghost6-component" content="ghost6_dual_board_interactive">
<title>GHOST6 Interactive Boards · Week __WEEK__</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#000;color:#e7efef;font:14px/1.4 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif}
.top{position:sticky;top:0;z-index:2;background:#061014;border-bottom:1px solid #26343a;padding:10px 12px}
.brand{font-size:20px;font-weight:700;color:#83dcb2}.sub{color:#a2afb3;font-size:12px}
.controls{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px;align-items:center}
select{background:#0c191f;color:#e7efef;border:1px solid #43585c;border-radius:18px;padding:7px 10px;font:inherit;max-width:100%}
button{border:0;background:#14272b;border-radius:18px;color:#9ba9ac;font:inherit;padding:7px 12px;cursor:pointer}
button[aria-selected=true]{color:#fff;background:#2a2d2d}
.status{margin-top:6px;font-size:12px;color:#d7c18a}
iframe{display:block;width:100%;border:0;background:#000;min-height:80vh}
.links{font-size:12px;margin-top:4px}.links a{color:#83dcb2;margin-right:10px}
details{font-size:12px;color:#a2afb3;margin-top:4px}
</style></head><body>
<div class="top"><div class="brand">GHOST6</div><div class="sub">INTERACTIVE DUAL BOARDS · WEEK __WEEK__ · research only, not projection ready</div>
<div class="controls"><select id="game" aria-label="Game"></select>
<button type="button" role="tab" data-board="tactical_v5">Tactical Intelligence V5</button>
<button type="button" role="tab" data-board="rushing_v4">Rushing Intelligence V4</button></div>
<div class="status" id="status"></div>
<div class="links" id="links"></div>
<details><summary>Evidence gaps for this game</summary><ul id="issues"></ul></details></div>
<iframe id="view" title="GHOST6 board"></iframe>
<script type="application/json" id="ghost6-index-data">__DATA__</script>
<script>
const DATA=JSON.parse(document.getElementById('ghost6-index-data').textContent);
async function unpack(b64){const bin=Uint8Array.from(atob(b64),c=>c.charCodeAt(0));const ds=new DecompressionStream('gzip');const buf=await new Response(new Blob([bin]).stream().pipeThrough(ds)).arrayBuffer();return new TextDecoder().decode(buf)}
const sel=document.getElementById('game'),view=document.getElementById('view');
let board='tactical_v5';
DATA.games.forEach((g,i)=>{const o=document.createElement('option');o.value=i;o.textContent=g.label+' · '+g.date;sel.appendChild(o)});
function fit(){try{const d=view.contentDocument;if(d&&d.documentElement){view.style.height=Math.max(d.documentElement.scrollHeight,600)+'px'}}catch(e){}}
async function show(){const g=DATA.games[+sel.value];if(!g)return;
 document.querySelectorAll('[data-board]').forEach(b=>b.setAttribute('aria-selected',b.dataset.board===board));
 const packed=g.boards[board];
 if(!packed){view.srcdoc='<p style="color:#fff;font-family:sans-serif">Board unavailable</p>'}
 else{view.srcdoc=await unpack(packed)}
 let s=(g.renderer_ready?'Renderer ready':'Renderer NOT ready')+' · '+(g.data_complete?'data complete':'required data incomplete (shown with missing labels)');
 if(g.sim){const m=g.sim.methods||{};s+=' · sim: '+(g.sim.path?['mc','bias','gr'].map(k=>k+' '+(((m[k]||{}).trial_counts)||[]).join('/')).join(', ')+(g.sim.three_methods_100k?'':' (three-method 100k NOT met)'):'not run: '+(g.sim.error||''))}
 document.getElementById('status').textContent=s;
 document.getElementById('links').innerHTML='<a target="_blank" href="games/'+g.game_id+'/tactical_v5.html">Open Tactical V5 file</a><a target="_blank" href="games/'+g.game_id+'/rushing_v4.html">Open Rushing V4 file</a>';
 const ul=document.getElementById('issues');ul.innerHTML='';(g.issues||[]).forEach(x=>{const li=document.createElement('li');li.textContent=x;ul.appendChild(li)});
 try{history.replaceState(null,'','#'+g.game_id+'/'+board)}catch(e){}
}
view.addEventListener('load',()=>{fit();try{new MutationObserver(fit).observe(view.contentDocument.body,{subtree:true,childList:true,attributes:true})}catch(e){}});
window.addEventListener('message',e=>{if(e.data&&e.data.ghost6Height){view.style.height=Math.max(e.data.ghost6Height,600)+'px'}});
sel.addEventListener('change',show);
document.querySelectorAll('[data-board]').forEach(b=>b.addEventListener('click',()=>{board=b.dataset.board;show()}));
(function(){const h=(location.hash||'').slice(1).split('/');const i=DATA.games.findIndex(g=>g.game_id===h[0]);if(i>=0)sel.value=i;if(h[1]==='rushing_v4'||h[1]==='tactical_v5')board=h[1];})();
show();
</script></body></html>
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--out", required=True)
    ap.add_argument("--as-of", help="UTC cutoff for board evidence (default: now)")
    ap.add_argument("--with-sim", action="store_true")
    ap.add_argument("--n", type=int, default=100_000)
    ap.add_argument("--learning-dir", help="Ghost6 memory store dir for pregame freezes (use a non-production dir for tests)")
    a = ap.parse_args(argv)
    m = build(a.week, Path(a.out), season=a.season, as_of=a.as_of, with_sim=a.with_sim,
              n=a.n, learning_dir=a.learning_dir)
    print(json.dumps({k: m[k] for k in ("week", "game_count", "both_boards_ready", "index") if k in m}
                     | ({"sim_summary": m["sim_summary"]} if "sim_summary" in m else {}), sort_keys=True))
    return 0 if m["both_boards_ready"] == m["game_count"] else 4


if __name__ == "__main__":
    sys.exit(main())

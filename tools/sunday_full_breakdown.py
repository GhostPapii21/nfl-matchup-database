#!/usr/bin/env python3
"""Sunday full-game breakdown (SHADOW / RESEARCH ONLY, refs NFL-107).

One entry point that, for a date:
  1. finds the slate (dashboard/data/<season>_*.json boards with game.date == date),
  2. inventories every data layer (LIVE / STALE / UNKNOWN, never zero),
  3. loads learned lessons walk-forward (only evidence dated before the slate),
     in two separate lanes: projection lessons and slip-construction lessons,
  4. runs sim_v7 UNCHANGED as the baseline (or ingests an archived sim_v7 run),
  5. writes a shadow lesson-overlay view next to the baseline (which lessons fired
     and why), a written critical assessment per game, a player table (baseline vs
     overlay, sources + pull times), and a "what would make this wrong" pre-mortem.

Hard guarantees (Rico's rules):
  * Never edits model weights, formulas, calibration files or flags; never sets
    projection_ready. The overlay is a separate view, not an input to sim_v7.
  * Weather is a flag only. Passing yards are never slip-eligible. RB carry share
    under 50% is flagged "don't play". No picks or bets are produced.
  * Slip-construction lessons only shape the slip guardrail section, never projections.
  * Missing data is "unknown", never zero.

Usage:
  python3 tools/sunday_full_breakdown.py --date 2026-12-13                    # live: runs sim_v7
  python3 tools/sunday_full_breakdown.py --date 2026-12-06 --baseline archive \
      --baseline-dir runs/board_feed_2026-12-06/sim_v7 --dry-run               # replay a past Sunday
"""
from __future__ import annotations

import argparse, csv, glob, gzip, importlib.util, json, math, os, re, subprocess, sys, time
from datetime import datetime, timezone, timedelta

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO not in sys.path:
    sys.path.insert(0, REPO)
BOX = os.environ.get("SBD_BOX_ROOT", "/workspace")
CL = os.path.join(BOX, "rcv-layer", "closed_loop")
SCHEMA = "sunday-full-breakdown/1"
STATUS = "SHADOW_RESEARCH_ONLY_NOT_PROJECTION_READY_NOT_BETTING_ADVICE"
ET = timezone(timedelta(hours=-5))  # December: EST
# Caps copied verbatim from the frozen shadow pre-registration (closed_loop/shadow_applier.py).
CAP_T, CAP_T_TD = 0.30, 0.08
OVERLAY_MARKETS = {"rec_yds", "receptions", "rush_yds", "anytime_td", "pass_yds", "rush_rec_yds"}
LESSON_MARKET = {"rush_rec_yds": "combined_yds"}
SLIP_BANNED = {"pass_yds"}
STORE_MARKET = {"rec_yds": "receiving_yards", "rush_yds": "rushing_yards", "pass_yds": "passing_yards"}
SHOW_MARKETS = ["pass_yds", "rush_yds", "rec_yds", "receptions", "anytime_td"]


def now_et() -> str:
    return datetime.now(timezone.utc).astimezone(ET).strftime("%Y-%m-%d %I:%M %p ET")


def to_et(stamp) -> str:
    if not stamp:
        return "unknown"
    try:
        d = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
        if d.tzinfo is None:
            return str(stamp)
        return d.astimezone(ET).strftime("%Y-%m-%d %I:%M %p ET")
    except ValueError:
        return str(stamp)


def mtime_et(path: str) -> str:
    try:
        return datetime.fromtimestamp(os.path.getmtime(path), ET).strftime("%Y-%m-%d %I:%M %p ET")
    except OSError:
        return "unknown"


def jload(path):
    with open(path) as f:
        return json.load(f)


def rel(path: str) -> str:
    return os.path.relpath(path, REPO) if path.startswith(REPO) else path


# ----------------------------------------------------------------- slate
def find_slate(date: str, repo: str = REPO) -> list:
    out = []
    for p in sorted(glob.glob(os.path.join(repo, "dashboard", "data", f"{date[:4]}_*.json"))):
        try:
            b = jload(p)
        except (OSError, ValueError):
            continue
        if (b.get("game") or {}).get("date") == date:
            out.append({"game_id": os.path.basename(p)[:-5], "path": p, "board": b})
    return out


# ----------------------------------------------------------------- layers
def _latest(pattern: str):
    """Newest file by (max week in name, pull stamp); plain sort would rank w1_9 above w1_13."""
    import re
    def key(f):
        m = re.search(r"_w1_(\d+)_pulled_(\w+)", os.path.basename(f))
        return (int(m.group(1)), m.group(2)) if m else (-1, os.path.basename(f))
    files = sorted(glob.glob(pattern), key=key)
    return files[-1] if files else None


def _sim_pin(repo: str):
    """Read sim_v7's 2026 pbp input from engines/current_inputs.json without importing the engine."""
    try:
        return jload(os.path.join(repo, "engines", "current_inputs.json"))["inputs"]["pbp_2026"]["path"]
    except (OSError, KeyError, ValueError):
        return None


def inventory_layers(date: str, slate: list, repo: str = REPO) -> dict:
    """LIVE = present and dated before the slate; STALE = present but behind; UNKNOWN = not found. Never zero-filled."""
    L = {}
    nv = os.path.join(repo, "data", "historical", "nflverse")

    def put(name, status, path=None, pulled=None, note=""):
        L[name] = {"status": status, "path": rel(path) if path else None, "pulled": pulled or "unknown", "note": note}

    pbp = _latest(os.path.join(nv, "pbp_2026_w1_*_pulled_*.parquet"))
    if pbp:
        pulled = os.path.basename(pbp).split("pulled_")[-1].replace(".parquet", "")
        put("play_by_play", "LIVE", pbp, pulled, os.path.basename(pbp) + "; filtered to game_date < slate date for walk-forward")
    else:
        put("play_by_play", "UNKNOWN")
    sim_pin = _sim_pin(repo)
    pin_pulled = sim_pin.split("pulled_")[-1].replace(".parquet", "") if sim_pin else "unknown"
    put("sim_v7_pbp_pin", "UNKNOWN" if not sim_pin else ("STALE" if pbp and os.path.basename(sim_pin) not in pbp else "LIVE"),
        os.path.join(repo, sim_pin) if sim_pin else None, pin_pulled,
        "sim_v7 pbp_2026 in engines/current_inputs.json = %s" % (os.path.basename(sim_pin) if sim_pin else "unknown"))
    sharp = sorted(glob.glob(os.path.join(BOX, "rcv-layer", "data", "sharp_weekly", "20*")))
    sharp_pub = os.path.join(repo, "data", "coverage", "sharp_public_team_scouting_2026.json")
    cov_src = None
    for g in slate:
        for side in (g["board"].get("sides") or {}).values():
            c = (side.get("coverage_profile") or {}).get("coverage_this_season") or {}
            if c.get("source"):
                cov_src = "%s (updated %s)" % (c.get("source"), c.get("source_updated", "unknown"))
    if sharp or cov_src:
        put("sharp_coverage", "LIVE" if cov_src else "STALE", sharp[-1] if sharp else sharp_pub,
            os.path.basename(sharp[-1]) if sharp else mtime_et(sharp_pub), cov_src or "box snapshot only")
    else:
        put("sharp_coverage", "UNKNOWN")
    srcs = (slate[0]["board"].get("sources") or {}) if slate else {}

    def board_src(key, name, note):
        s = srcs.get(key) or {}
        if s.get("status") == "OK":
            put(name, "LIVE", None, to_et(s.get("retrieved_utc")), "%s; url %s" % (note, s.get("url")))
        elif s:
            put(name, "UNKNOWN", None, None, "%s; board status %s" % (note, str(s.get("status"))[:80]))
        else:
            put(name, "UNKNOWN", None, None, note)

    board_src("ngs_receiving", "nextgen_stats", "NGS via nflverse (receiving/rushing/passing)")
    board_src("pfr_rec", "pro_football_reference", "PFR advanced stats via nflverse")
    board_src("injuries", "injuries_nflverse", "nflverse injuries")
    board_src("espn_injuries", "injuries_espn", "ESPN injury API")
    board_src("snap_counts", "snap_counts", "nflverse snap counts")
    board_src("ftn", "ftn_charting", "FTN charting via nflverse")
    gb = sorted(glob.glob(os.path.join(repo, "data", "gamebooks", "2026", "wk*")))
    put("nfl_gamebooks", "LIVE" if gb else "UNKNOWN", gb[-1] if gb else None,
        mtime_et(gb[-1]) if gb else None, "%d week folders (postgame books; context only)" % len(gb))
    fi = os.path.join(CL, "film_index", "film_index.csv")
    fa = os.path.join(repo, "research", "film_archive")
    put("film_highlights", "LIVE" if os.path.exists(fi) else ("STALE" if os.path.isdir(fa) else "UNKNOWN"),
        fi if os.path.exists(fi) else fa, mtime_et(fi) if os.path.exists(fi) else None,
        "film index + film mechanisms (shadow_quarantined; context only, never shifts numbers)")

    def have(k):
        return bool(slate) and all(k in s for g in slate for s in (g["board"].get("sides") or {}).values())

    built = to_et(slate[0]["board"].get("board_built_utc")) if slate else None
    put("defense_allowed_by_position", "LIVE" if have("defense_allowed") else "UNKNOWN", None, built, "board sides.defense_allowed (pbp-derived)")
    put("coverage_defenders", "LIVE" if have("defenders") else "UNKNOWN", None, built, "board sides.defenders (PFR coverage) + coverage_profile")
    put("head_to_head", "LIVE" if slate and all(g["board"].get("h2h") for g in slate) else "UNKNOWN", None, built, "board h2h (nflverse schedules)")
    w_ok = [g for g in slate if (g["board"].get("weather") or {}).get("status") == "OK"]
    put("weather", "LIVE" if slate and len(w_ok) == len(slate) else ("STALE" if w_ok else "UNKNOWN"), None,
        to_et((w_ok[0]["board"]["weather"] if w_ok else {}).get("retrieved_utc")),
        "NWS forecast on %d/%d boards; FLAG ONLY, never changes numbers" % (len(w_ok), len(slate)))
    put("recent_production", "LIVE" if have("roles") else "UNKNOWN", None, built, "board sides.roles game logs")
    mk = [g for g in slate if (g["board"].get("market") or {}).get("total") is not None]
    put("game_script_market", "LIVE" if mk else "UNKNOWN", None, built, "consensus spread/total (nflverse schedule; not a timestamped book quote)")
    bk = [g for g in slate if str((g["board"].get("books") or {}).get("status", "")).startswith("OK")]
    put("book_prop_lines", "LIVE" if bk else "UNKNOWN", None,
        to_et((bk[0]["board"]["books"] if bk else {}).get("retrieved_utc")), "direct free pulls; Odds API not used (paid)")
    for name, path in [("lesson_registry", os.path.join(CL, "LESSON_REGISTRY.json")),
                       ("lessons_v3_1_weekly", os.path.join(CL, "results", "v3_1", "lesson_weekly_v3_1.csv")),
                       ("structured_player_lessons", os.path.join(CL, "results", "v2", "structured_lessons_by_week.csv.gz"))]:
        put(name, "LIVE" if os.path.exists(path) else "UNKNOWN", path, mtime_et(path) if os.path.exists(path) else None)
    return L


# ----------------------------------------------------------------- lessons (adapter)
_LOADER: dict = {}


def store_overlay(row_base: dict, date: str) -> dict:
    """Ask the persistent lesson store (learning/lessons_loader.shadow_overlay) which lessons fire.
    Its shift moves only a probability; with no baseline p it can only report fired/flags."""
    mod = _LOADER.get("mod")
    if not mod or not hasattr(mod, "shadow_overlay"):
        return {"available": False}
    try:
        o = mod.shadow_overlay(row_base, date)
    except Exception as ex:
        return {"available": False, "error": repr(ex)[:200]}
    sh = o.get("shadow") or {}
    return {"available": True, "fired": [f.get("id") for f in o.get("fired", [])],
            "fired_detail": [{k: f.get(k) for k in ("id", "delta_log", "b", "fit_through_date", "pulls_toward", "reason")} for f in o.get("fired", [])],
            "flags": [(f.get("id"), f.get("kind")) for f in o.get("flags", [])], "shift_p": sh.get("shift_p"),
            "shift_log_value": sh.get("shift_log_value", 0.0) or 0.0}


def _ev_date(l):
    e = l.get("evidence")
    if isinstance(e, dict) and e.get("as_of_date"):
        return str(e["as_of_date"])
    return str(l.get("evidence_as_of", l.get("as_of", "")))


def _try_loader(as_of: str, lane: str, roots: list):
    for root in roots:
        p = os.path.join(root, "learning", "lessons_loader.py")
        if not os.path.exists(p):
            continue
        try:
            spec = importlib.util.spec_from_file_location("lessons_loader_ext", p)
            mod = importlib.util.module_from_spec(spec)
            sys.path.insert(0, root)
            spec.loader.exec_module(mod)
            got = mod.load_lessons(as_of, lane)
            _LOADER["mod"] = mod
            return {"source": rel(p), "lessons": list(got if isinstance(got, list) else (got or {}).get("lessons", []))}
        except Exception as ex:  # loader present but broken -> fall back, record why
            return {"source": rel(p), "error": repr(ex)[:300], "lessons": None}
    return None


def load_projection_lessons(date: str, season: int, week: int, loader_roots: list) -> dict:
    """Walk-forward: only lesson estimates whose ord <= target ord (each ord is fitted on weeks < ord)."""
    out = {"lane": "projection", "as_of": date, "loader": None, "groups": [], "player": {}, "defense": {},
           "film": {}, "registry_count": "unknown", "notes": [], "external": []}
    ext = _try_loader(date, "projection", loader_roots)
    if ext and ext.get("lessons") is not None:
        out["loader"] = ext["source"]
        out["external"] = [l for l in ext["lessons"] if _ev_date(l) < date]
        out["notes"].append("persistent store loaded via %s (%d lessons before %s)" % (ext["source"], len(out["external"]), date))
    elif ext:
        out["notes"].append("loader %s failed: %s; using fallback sources" % (ext["source"], ext.get("error")))
    else:
        out["notes"].append("lessons_loader.py not found; using read-only fallback sources")
    target_ord = season * 100 + week
    lw = os.path.join(CL, "results", "v3_1", "lesson_weekly_v3_1.csv")
    if os.path.exists(lw):
        rows = list(csv.DictReader(open(lw)))
        ords = sorted({int(r["ord"]) for r in rows if int(r["ord"]) <= target_ord})
        if ords:
            use = ords[-1]
            out["groups_ord"] = use
            out["groups"] = [r for r in rows if int(r["ord"]) == use and r["status"] in ("QUALIFIED", "HURT")]
            if use != target_ord:
                out["notes"].append("latest lesson table is ord %d (fit on weeks < %d); target ord %d not yet built" % (use, use % 100, target_ord))
    sl = os.path.join(CL, "results", "v2", "structured_lessons_by_week.csv.gz")
    if os.path.exists(sl):
        latest = {}
        for r in csv.DictReader(gzip.open(sl, "rt")):
            o = int(r["season"]) * 100 + int(r["week"])
            if o > target_ord or r.get("pct_shift") in (None, "", "nan"):
                continue
            k = (r["entity_type"], r["entity"], r["market"], r["lesson"])
            if k not in latest or o > latest[k][0]:
                latest[k] = (o, float(r["pct_shift"]))
        for (et, ent, mk, les), (o, pct) in latest.items():
            bucket = out["player"] if et == "player_id" else out["defense"]
            bucket.setdefault(ent, []).append({"market": mk, "lesson": les, "pct_shift": pct, "ord": o})
    reg = os.path.join(CL, "LESSON_REGISTRY.json")
    if os.path.exists(reg):
        out["registry_count"] = len(jload(reg).get("lessons") or [])
    fl = os.path.join(CL, "film_mechanisms", "film_lessons_wk1_12.json")
    if os.path.exists(fl):
        for l in jload(fl).get("lessons", []):
            pulled = ((l.get("evidence") or [{}])[0]).get("pulled", "")
            gid = ((l.get("film_evidence") or [{}])[0]).get("game_id", "")
            try:
                gseason, gweek = int(gid[:4]), int(gid[5:7])
            except ValueError:
                continue  # no dated game evidence -> unknown, excluded
            if gseason * 100 + gweek >= target_ord:
                continue
            out["film"].setdefault(l.get("scope"), []).append(
                {"topic": l.get("topic"), "mechanism": l.get("mechanism"), "status": l.get("status"), "evidence": gid})
    return out


def load_slip_lessons(date: str, loader_roots: list) -> dict:
    out = {"lane": "slip_construction", "rules": None, "lessons": [], "notes": []}
    ext = _try_loader(date, "slip_construction", loader_roots)
    if ext and ext.get("lessons") is not None:
        out["lessons"] = [l for l in ext["lessons"] if _ev_date(l) < date]
        out["notes"].append("via %s" % ext["source"])
    for p in [os.path.join(BOX, "sgp-correlation-20261211", "research", "sgp_correlation", "generator_rules.json"),
              os.path.join(REPO, "research", "sgp_correlation", "generator_rules.json")]:
        if os.path.exists(p):
            out["rules"] = dict(jload(p), path=p, pulled=mtime_et(p))
            break
    if not out["lessons"]:
        for p in [os.path.join(BOX, "slip-auditor-20261211", "repo", "slip_construction", "lessons", "slip_construction_lessons.json"),
                  os.path.join(REPO, "slip_construction", "lessons", "slip_construction_lessons.json")]:
            if os.path.exists(p):
                out["lessons"] = [l for l in jload(p).get("lessons", []) if str(l.get("evidence_as_of", "9999")) < date]
                out["notes"].append("fallback %s" % p)
                break
    return out


# ----------------------------------------------------------------- baseline
def run_baseline(slate, date, mode, baseline_dir, out_dir, n, as_of):
    docs, log = {}, []
    if mode == "run":
        sim_out = os.path.join(out_dir, "sim_v7")
        manifests = os.path.join(out_dir, "input_manifests")
        for g in slate:
            roster = ["--roster-snapshot", g["native_roster_snapshot"]] if g.get("native_roster_snapshot") else []
            made = subprocess.run([sys.executable, "-m", "tools.build_input_manifest", "game", "--game", g["game_id"], "--as-of",
                                   as_of or datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                                   "--cutoff", date, "--out", manifests] + roster, cwd=REPO, capture_output=True, text=True)
            if made.returncode:
                log.append({"game_id": g["game_id"], "rc": made.returncode, "secs": 0.0,
                            "tail": (made.stdout + made.stderr).strip().splitlines()[-1:]})
                continue
            cmd = [sys.executable, "-m", "engines.sim_v7.cli", "run", "--game", g["game_id"], "--n", str(n),
                   "--cutoff", date, "--out", sim_out, "--input-manifest", manifests] + (["--as-of", as_of] if as_of else []) + roster
            t0 = time.time()
            p = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
            log.append({"game_id": g["game_id"], "rc": p.returncode, "secs": round(time.time() - t0, 1),
                        "tail": (p.stdout + p.stderr).strip().splitlines()[-1:]})
        baseline_dir = sim_out
    if mode in ("run", "archive") and baseline_dir:
        for g in slate:
            f = os.path.join(baseline_dir, "%s.sim_v7.json" % g["game_id"])
            if os.path.exists(f):
                docs[g["game_id"]] = {"doc": jload(f), "path": f, "pulled": mtime_et(f)}
    return docs, log


def summarize_sim(entry) -> dict:
    d = entry["doc"]
    players, game = {}, {}
    for r in d.get("unconditional_records") or []:
        med = (r.get("distribution") or {}).get("median")
        if r.get("player_id"):
            k = (r["player_id"], r["market"])
            p = players.setdefault(k, {"player_id": r["player_id"], "name": r.get("player_name"), "team": r.get("team"),
                                       "pos": r.get("position"), "market": r["market"], "median": {}})
            p["median"][r["method"]] = med
        else:
            game.setdefault(r["market"], {})[r["method"]] = med
    freq = (d.get("meta") or {}).get("scenario_frequency_by_method") or {}
    cut = next((r.get("source_cutoff") for r in (d.get("records") or [])[:1]), None) or "unknown"
    return {"players": players, "game": game, "scenario_frequency": freq, "source": rel(entry["path"]),
            "pulled": entry["pulled"], "source_cutoff": cut, "engine": (d.get("meta") or {}).get("engine", "unknown")}


def ref_median(meds: dict):
    vals = sorted(v for v in meds.values() if isinstance(v, (int, float)))
    if not vals:
        return None
    return vals[len(vals) // 2]  # middle of mc/bias/gr medians (display reference only)


# ----------------------------------------------------------------- overlay
def overlay(player_id: str, opp: str, market: str, base, lessons: dict) -> dict:
    lm = LESSON_MARKET.get(market, market)
    qual = {(g["market"], g["lesson"]) for g in lessons.get("groups", []) if g["status"] == "QUALIFIED"}
    hurt = {(g["market"], g["lesson"]) for g in lessons.get("groups", []) if g["status"] == "HURT"}
    fired, applied, shift = [], [], 0.0
    cands = [l for l in lessons.get("player", {}).get(player_id, []) if l["market"] == lm]
    cands += [l for l in lessons.get("defense", {}).get(opp, []) if l["market"] == lm]
    for l in cands:
        key = (lm, l["lesson"])
        state = "QUALIFIED" if key in qual else ("HURT" if key in hurt else "NOT_PROVEN_OR_INSUFFICIENT")
        fired.append({"lesson": l["lesson"], "pct_shift": round(l["pct_shift"], 4), "ord": l["ord"], "group_status": state})
        if state == "QUALIFIED":
            shift += l["pct_shift"]
            applied.append(l["lesson"])
    cap = CAP_T_TD if market == "anytime_td" else CAP_T
    shift = max(-cap, min(cap, shift))
    ov = None if base is None else round(base * (1 + shift), 2)
    if not fired:
        why = "no lesson for this player/market"
    elif applied:
        why = "applied: " + ", ".join(applied)
    else:
        why = "fired (%s) but none QUALIFIED walk-forward -> no shift" % ", ".join(sorted({f["lesson"] for f in fired}))
    return {"overlay_median": ov, "shift_pct": round(shift, 4), "fired": fired, "why": why}


# ----------------------------------------------------------------- per-game assessment
def side_of(board, off):
    for s in (board.get("sides") or {}).values():
        if s.get("offense") == off:
            return s
    return {}


def book_line(board, name, market):
    if not name:
        return "unknown"
    key = {"rec_yds": "receiving_yards", "receptions": "receptions", "rush_yds": "rushing_yards",
           "pass_yds": "passing_yards", "anytime_td": "anytime_td"}.get(market)
    mk = ((board.get("books") or {}).get("markets") or {})
    last = name.split()[-1]
    for k, v in mk.items():
        if "|" not in k:
            continue
        stat, who = k.split("|", 1)
        if stat == key and (who == name or (who.split()[-1] == last and who[:1] == name[:1])):
            bk = v.get("books") or {}
            book = "fanduel" if "fanduel" in bk else ("draftkings" if "draftkings" in bk else next(iter(bk), None))
            if book:
                pick = bk[book]
                return {"line": pick.get("line"), "book": book, "source": "board books (%s, %s)" % (book, to_et(pick.get("last_update")))}
    return "unknown"


def assess_game(g, sim, lessons, slip, layers) -> dict:
    b = g["board"]; gm = b["game"]; home, away = gm["home"], gm["away"]
    mkt = b.get("market") or {}
    built = to_et(b.get("board_built_utc"))
    A = {"game_id": g["game_id"], "matchup": "%s @ %s" % (away, home), "kickoff": to_et((b.get("weather") or {}).get("kickoff_utc")),
         "board": rel(g["path"]), "board_built": built, "flags": []}
    gen, kick = b.get("generated_utc"), (b.get("weather") or {}).get("kickoff_utc")
    if gen and kick and gen > kick:
        A["flags"].append("board regenerated after kickoff (%s): replay may carry post-kickoff info" % to_et(gen))
    spread, total = mkt.get("home_spread"), mkt.get("total")
    fav = home if (spread is not None and spread < 0) else (away if spread is not None and spread > 0 else "unknown")
    A["market"] = {"home_spread": spread if spread is not None else "unknown", "total": total if total is not None else "unknown",
                   "implied_points": b.get("implied_points") or "unknown", "source": mkt.get("source", "unknown"), "pulled": built}
    freq = (sim or {}).get("scenario_frequency") or {}
    sc = {}
    for m, f in freq.items():
        for k, v in f.items():
            sc.setdefault(k, []).append(v)
    sc = {k: round(sum(v) / len(v), 3) for k, v in sc.items()}
    pts = {k: v for k, v in ((sim or {}).get("game") or {}).items() if k.endswith("_points")}
    A["script"] = {"favorite": fav, "sim_scenario_frequency_avg_3_methods": sc or "unknown",
                   "sim_points_median": pts or "unknown",
                   "quarters_for_against": {t: (b.get("teams") or {}).get(t, {}).get("quarters", "unknown") for t in (away, home)}}
    lines = []
    if sc:
        prim = {k: v for k, v in sc.items() if k != "residual"} or sc
        top = max(prim, key=prim.get)
        lines.append("Most likely script per sim_v7 (avg of mc/bias/gr): %s %.0f%% (favorite %s); underdog-chases %s; residual (mixed) %s."
                     % (top.replace("_", " "), 100 * sc[top], fav, sc.get("underdog_chases", "unknown"), sc.get("residual", "unknown")))
    if pts:
        lines.append("sim_v7 median points (mc/bias/gr): " + "; ".join("%s %s" % (k, v) for k, v in pts.items()))
    for t in (away, home):
        q = (b.get("teams") or {}).get(t, {}).get("quarters") or {}
        if q.get("for"):
            f, a = q["for"], q.get("against", ["?"] * 4)
            lines.append("%s avg pts by quarter for %s / against %s over %s games (board, pbp-derived)." % (t, f, a, q.get("games", "unknown")))
            if len(f) == 4 and f[1] == max(f):
                lines.append("%s scores most in Q2 (two-minute drill): first-half reads matter more than Q1." % t)
            if len(f) == 4 and f[3] == max(f):
                lines.append("%s scores most in Q4: late volume, often trailing-script passing." % t)
    A["script_by_quarter"] = lines
    edges, matchups, limited, inj, covs = [], [], [], [], []
    for off, dfn in ((away, home), (home, away)):
        s = side_of(b, off)
        for e in (s.get("edges") or [])[:3]:
            edges.append("%s offense vs %s D: %s: %s (%s)" % (off, dfn, e.get("area"), e.get("edge"), e.get("why")))
        cp = s.get("coverage_profile") or {}
        c = cp.get("coverage_this_season") or {}
        if c:
            shells = ", ".join("%s %.0f%%" % (x["shell"], 100 * x["rate"]) for x in (cp.get("shells") or [])[:3])
            covs.append("%s D: man %s, zone %s, 2-high %s; shells %s; pressure %s [%s, updated %s]"
                        % (dfn, c.get("man_rate", "unknown"), c.get("zone_rate", "unknown"), c.get("two_high_rate", "unknown"),
                           shells or "unknown", cp.get("pressure_rate", "unknown"), c.get("source", "unknown"), c.get("source_updated", "unknown")))
        for d in ((s.get("defenders") or {}).get("coverage") or [])[:6]:
            if d.get("grade") == "target":
                matchups.append("%s can target %s %s %s: %s" % (off, dfn, d.get("position"), d.get("player"), "; ".join(d.get("why") or [])))
        for r in ((s.get("roles") or {}).get("rushers") or []):
            cs = r.get("carry_share")
            if r.get("pos") == "RB" and isinstance(cs, (int, float)) and cs < 0.5 and r.get("carries", 0) >= 20:
                limited.append("%s RB %s carry share %.0f%% (<50%%) -> don't play (Rico's rule)" % (off, r["player"], 100 * cs))
        for r in ((s.get("roles") or {}).get("receivers") or [])[:6]:
            log = r.get("log") or []
            last = [x.get("targets") for x in log[-3:] if x.get("targets") is not None]
            if last and (r.get("target_share") or 0) >= 0.15 and max(last) <= 3:
                limited.append("%s %s %s: season target share %.0f%% but last 3 games targets %s (role shrinking)"
                               % (off, r.get("pos"), r["player"], 100 * r["target_share"], last))
        for i in (s.get("offense_injuries") or []):
            if (i.get("status_level") or 0) >= 2 and i.get("impact") in ("high", "medium"):
                inj.append("%s %s %s: %s (%s), snap share %s, next up %s" % (off, i.get("position"), i.get("player"),
                           i.get("espn") or i.get("game_status") or "unknown", i.get("practice") or "practice unknown",
                           i.get("snap_share", "unknown"), i.get("next_up", "unknown")))
    A["edge_sources"] = edges or ["unknown"]
    A["coverage"] = covs or ["unknown"]
    A["key_matchups"] = matchups or ["no defender graded 'target' on the board"]
    A["limited_players"] = limited or ["none flagged by the board's role logs"]
    A["injury_role_risks"] = inj or ["none at status level 2+ with high/medium impact"]
    w = b.get("weather") or {}
    wv = b.get("weather_verdict") or {}
    A["weather_flag"] = {"level": wv.get("level", "unknown"), "headline": wv.get("headline", "unknown"),
                         "flags": w.get("flags", []), "pulled": to_et(w.get("retrieved_utc")), "source": w.get("source", "unknown"),
                         "note": "flag only; never changes numbers"}
    h = b.get("h2h") or {}
    A["head_to_head"] = {"record": h.get("record", "unknown"), "note": h.get("record_note", ""),
                         "last": (h.get("last") or {}).get("score", "unknown")}
    film = []
    for t in (away, home):
        fl = lessons.get("film", {}).get(t) or []
        if fl:
            topics = {}
            for x in fl:
                topics[x["topic"]] = topics.get(x["topic"], 0) + 1
            top3 = ", ".join("%s %d" % (k, v) for k, v in sorted(topics.items(), key=lambda z: -z[1])[:3])
            film.append("%s: %d film observations (%s); shadow_quarantined, context only" % (t, len(fl), top3))
    A["film_context"] = film or ["no film observations for these teams"]
    rows = []
    if sim:
        for (pid, mk), p in sim["players"].items():
            if mk not in SHOW_MARKETS:
                continue
            base = ref_median(p["median"])
            if base is None:
                continue
            opp = home if p["team"] == away else away
            ov = overlay(pid, opp, mk, base, lessons)
            line = book_line(b, p["name"], mk)
            num_line = line.get("line") if isinstance(line, dict) and isinstance(line.get("line"), (int, float)) else None
            so = store_overlay({"market": STORE_MARKET.get(mk, mk), "subject_role": p["pos"], "subject_id": pid, "team": p["team"],
                                "opponent": opp, "value": base, "line": num_line, "engine": "sim_v7"}, b["game"]["date"])
            sl = so.get("shift_log_value", 0.0) if so.get("available") else 0.0
            if sl and ov["overlay_median"] is not None:
                # fitted store lessons (market_gap pulls toward the book line; capped +-0.03 log in the loader)
                ov["overlay_median"] = round((max(ov["overlay_median"], 0) + 1) * math.exp(sl) - 1, 2)
                ov["shift_pct"] = round((1 + ov["shift_pct"]) * math.exp(sl) - 1, 4)
                ov["why"] += "; store: " + ", ".join("%s %+.4f log%s" % (f["id"], f["delta_log"] or 0, " (pulls toward %s line)" % line.get("book") if f.get("pulls_toward") else "") for f in so.get("fired_detail", []) if f.get("delta_log") is not None)
            rows.append({"player": p["name"], "player_id": pid, "team": p["team"], "pos": p["pos"], "market": mk,
                         "baseline": dict(p["median"]), "baseline_ref": base,
                         "overlay": ov["overlay_median"], "shift_pct": ov["shift_pct"], "lessons_fired": ov["fired"], "why": ov["why"],
                         "store_lessons": so, "book_line": line, "slip_eligible": False, "market_banned_on_slips": mk in SLIP_BANNED,
                         "sources": {"baseline": "%s (%s, cutoff %s, file %s)" % (sim["source"], sim["engine"], sim["source_cutoff"], sim["pulled"]),
                                     "lessons": "closed_loop lesson tables as of ord %s" % lessons.get("groups_ord", "unknown"),
                                     "line": line.get("source") if isinstance(line, dict) else "unknown"}})
    rows.sort(key=lambda r: (r["team"], r["market"], -(r["baseline_ref"] or 0)))
    A["players"] = rows
    hurt = ["%s:%s" % (x["market"], x["lesson"]) for x in lessons.get("groups", []) if x["status"] == "HURT"]
    pm = []
    if sc:
        pm.append("Script flip: sim gives underdog-chases %s and residual %s; if %s trails early, RB volume and favorite-side reads invert."
                  % (sc.get("underdog_chases", "unknown"), sc.get("residual", "unknown"), fav))
    pm += ["Injury: " + x for x in inj[:3]]
    if A["weather_flag"]["level"] not in ("good", "unknown", "dome"):
        pm.append("Weather: %s (flag only)." % A["weather_flag"]["headline"])
    if hurt:
        pm.append("Lessons that HURT walk-forward (not applied; treat related reads with suspicion): " + ", ".join(hurt[:6]))
    if layers.get("sim_v7_pbp_pin", {}).get("status") == "STALE":
        pm.append("Baseline sim pbp is pinned to weeks 1-12; the latest week is missing from sim inputs.")
    pm += A["flags"]
    pm.append("Correlation: legs sharing one script (e.g., RB1 rush over + own pass attempts over, lift 0.79) fail together; see slip guardrails.")
    A["premortem"] = pm
    return A


# ----------------------------------------------------------------- dry-run grading
def grade(date: str, assessments: list, repo: str = REPO) -> dict:
    try:
        import pandas as pd
    except ImportError:
        return {"status": "unknown", "why": "pandas missing"}
    nv = os.path.join(repo, "data", "historical", "nflverse")
    pbp = _latest(os.path.join(nv, "pbp_2026_w1_*_pulled_*.parquet"))
    if not pbp:
        return {"status": "unknown", "why": "no pbp"}
    cols = ["game_id", "game_date", "receiver_player_id", "rusher_player_id", "receiving_yards", "rushing_yards", "complete_pass"]
    P = pd.read_parquet(pbp, columns=cols)
    P = P[P.game_date == date]
    if P.empty:
        return {"status": "not_played_yet"}
    rec = P.groupby("receiver_player_id").agg(rec_yds=("receiving_yards", "sum"), receptions=("complete_pass", "sum"))
    rush = P.groupby("rusher_player_id").agg(rush_yds=("rushing_yards", "sum"))
    out = {}
    for a in assessments:
        for r in a["players"]:
            mk = r["market"]
            if mk not in ("rec_yds", "receptions", "rush_yds"):
                continue
            src = rush if mk == "rush_yds" else rec
            if r["player_id"] not in src.index:
                continue
            act = float(src.loc[r["player_id"], mk])
            o = out.setdefault(mk, {"n": 0, "abs_base": 0.0, "abs_overlay": 0.0, "changed": 0})
            o["n"] += 1
            o["abs_base"] += abs(r["baseline_ref"] - act)
            o["abs_overlay"] += abs((r["overlay"] if r["overlay"] is not None else r["baseline_ref"]) - act)
            o["changed"] += int(r["shift_pct"] != 0)
    for mk, o in out.items():
        o["mae_baseline"] = round(o.pop("abs_base") / o["n"], 2)
        o["mae_overlay"] = round(o.pop("abs_overlay") / o["n"], 2)
    return {"status": "graded", "actuals": "%s (game_date == %s)" % (rel(pbp), date), "by_market": out,
            "note": "players with no recorded play are skipped (unknown, not zero); one week is not evidence of skill"}


# ----------------------------------------------------------------- render
def fmt(v):
    if v is None or v == "unknown":
        return "unknown"
    return ("%g" % v) if isinstance(v, (int, float)) else str(v)


def render_md(doc: dict) -> str:
    L = []
    L.append("# Sunday full-game breakdown, %s (Week %s)%s" % (doc["date"], doc["week"], " - DRY RUN" if doc["dry_run"] else ""))
    L.append("Status: %s. Generated %s. No picks, no bets, nothing promoted." % (STATUS, doc["generated_et"]))
    L.append("")
    L.append("## Layers")
    L.append("| layer | status | pulled | note |")
    L.append("|---|---|---|---|")
    for k, v in doc["layers"].items():
        L.append("| %s | %s | %s | %s |" % (k, v["status"], v["pulled"], v["note"][:140]))
    lp = doc["lessons"]["projection"]
    L.append("")
    L.append("## Lessons loaded (walk-forward, before slate)")
    for n in lp["notes"]:
        L.append("- " + n)
    L.append("- Projection lane: %d group lessons QUALIFIED/HURT at ord %s; %d players with structured lessons; registry lessons %s; film observations %d (context only)."
             % (len(lp["groups"]), lp.get("groups_ord", "unknown"), lp["player_count"], lp["registry_count"], lp["film_count"]))
    sl = doc["lessons"]["slip"]
    L.append("- Slip lane (slip suggestions only, never projections): rules %s, %d slip lessons." % ("loaded" if sl["rules"] else "unknown", sl["lesson_count"]))
    if doc.get("baseline_log"):
        L.append("")
        L.append("## Baseline sim runs")
        for x in doc["baseline_log"]:
            L.append("- %s: rc %s; duration=%s; %s" % (x["game_id"], x["rc"], ("%ss" % x["secs"]) if x.get("secs") is not None else "unreported", x["tail"]))
    if doc.get("grading"):
        L.append("")
        L.append("## Dry-run grading (baseline vs overlay vs actual)")
        L.append("~~~")
        L.append(json.dumps(doc["grading"], indent=1))
        L.append("~~~")
    L.append("")
    L.append("## Slip guardrails (slip lane; analysis only)")
    for g in doc["slip_guardrails"]:
        L.append("- " + g)
    for a in doc["games"]:
        L.append("")
        L.append("## %s - %s" % (a["matchup"], a["kickoff"]))
        m = a["market"]
        L.append("Market: home spread %s, total %s, implied %s (%s; board built %s)." % (fmt(m["home_spread"]), fmt(m["total"]), m["implied_points"], m["source"], m["pulled"]))
        if not a.get("baseline_available"):
            L.append("**Baseline sim: unknown (no sim_v7 output for this game).**")
        receipt = a.get("dual_board_receipt", {})
        L.append("### Mandatory canonical intelligence boards")
        L.append("Renderer ready: %s; required data complete: %s; research complete: %s." %
                 (receipt.get("renderer_ready", False), receipt.get("data_complete", False),
                  receipt.get("research_complete", False)))
        for artifact in receipt.get("artifacts", {}).values():
            L.append("- %s/%s" % (receipt["artifact_dir"], artifact["path"]))
        for issue in receipt.get("issues", []):
            L.append("- " + issue)
        L.append("### Expected script")
        L += ["- " + x for x in a["script_by_quarter"]] or ["- unknown"]
        L.append("### Where the edge comes from (board matchup ranks; not a pick)")
        L += ["- " + x for x in a["edge_sources"]]
        L.append("### Coverage and key matchups")
        L += ["- " + x for x in a["coverage"] + a["key_matchups"]]
        L.append("### Who is likely limited")
        L += ["- " + x for x in a["limited_players"]]
        L.append("### Injury / role risks")
        L += ["- " + x for x in a["injury_role_risks"]]
        w = a["weather_flag"]
        L.append("### Weather (flag only)")
        L.append("- %s: %s (%s, %s)" % (w["level"], w["headline"], w["source"], w["pulled"]))
        L.append("### Head to head")
        L.append("- record %s %s; last: %s" % (a["head_to_head"]["record"], a["head_to_head"]["note"], a["head_to_head"]["last"]))
        L.append("### Film context")
        L += ["- " + x for x in a["film_context"]]
        L.append("### Players: baseline (sim_v7 mc/bias/gr medians) vs shadow overlay")
        L.append("| player | team | market | mc | bias | gr | ref | overlay | shift | line | lessons |")
        L.append("|---|---|---|---|---|---|---|---|---|---|---|")
        for r in a["players"]:
            if r["market"] == "anytime_td":
                continue
            bl = r["baseline"]
            line = r["book_line"]["line"] if isinstance(r["book_line"], dict) else "unknown"
            tag = " (never on slips)" if r["market_banned_on_slips"] else ""
            L.append("| %s | %s | %s%s | %s | %s | %s | %s | %s | %+.1f%% | %s | %s |" % (
                r["player"], r["team"], r["market"], tag, fmt(bl.get("mc")), fmt(bl.get("bias")), fmt(bl.get("gr")),
                fmt(r["baseline_ref"]), fmt(r["overlay"]), 100 * r["shift_pct"], fmt(line), r["why"]))
        L.append("### What would make this wrong")
        L += ["- " + x for x in a["premortem"]]
        L.append("Sources: board %s (built %s); baseline %s." % (a["board"], a["board_built"], a.get("baseline_source", "unknown")))
    return "\n".join(L) + "\n"


def slip_guardrails(slip: dict) -> list:
    g = ["Nothing here is a slip. A slip needs a pick marked ELIGIBLE by the full intelligence chain (rico_slips/eligibility.py).", "Passing yards never go on a slip.", "RB with carry share under 50% = don't play.",
         "Weather is a flag only; it never changes a number."]
    r = slip.get("rules") or {}
    if r:
        g.append("Max pairwise lift %s, max slip lift vs independent %s; max legs %s; min leg probability %s."
                 % (r.get("max_pairwise_lift"), r.get("max_slip_lift_vs_independent"), r.get("max_legs_by_tier"), r.get("min_leg_probability")))
        for c in r.get("conflict_pairs", []):
            g.append("Conflict %s: %s" % (c.get("id"), c.get("why")))
        g.append("Source: %s (file %s); proposed rules, NOT adopted (needs Rico's OK)." % (r.get("path"), r.get("pulled")))
    else:
        g.append("SGP correlation rules: unknown (file not found).")
    for l in (slip.get("lessons") or [])[:5]:
        g.append("Slip lesson (%s): %s" % (l.get("status", "unknown"), l.get("claim")))
    return g


# ----------------------------------------------------------------- main
def build(date, mode="run", baseline_dir=None, out_root="/workspace/nfl-runs", n=100_000, as_of=None,
          dry_run=False, loader_roots=None, repo_copy=True, spatial_index=None, spatial_index_sha=None, opportunity_index=None, opportunity_index_sha=None):
    t0 = time.time()
    slate = find_slate(date)
    if not slate:
        raise SystemExit("NO_SLATE: no dashboard boards dated %s" % date)
    season, week = slate[0]["board"]["game"]["season"], slate[0]["board"]["game"]["week"]
    out_dir = os.path.join(out_root, "%s-SUNDAY" % date)
    os.makedirs(out_dir, exist_ok=True)
    loader_roots = loader_roots or [os.path.join(BOX, "wt-learning-fix-20261211"), os.path.join(BOX, "nfl-learning"), REPO]
    if baseline_dir and not os.path.isabs(baseline_dir):
        baseline_dir = os.path.join(REPO, baseline_dir)
    layers = inventory_layers(date, slate)
    lp = load_projection_lessons(date, season, week, loader_roots)
    sl = load_slip_lessons(date, loader_roots)
    from tools.dual_board_gate import prepare, native_acceptance
    try:
        from tools.spatial_v4_gate import load_index
        reviewed, index_errors = load_index(spatial_index, spatial_index_sha)
    except ImportError:
        reviewed, index_errors = {}, ["INDEPENDENT_SPATIAL_VALIDATOR_UNAVAILABLE"]
    forecast = as_of or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    board_receipts = {g["game_id"]: prepare(g, os.path.join(out_dir, "dual_boards"),
                       as_of=forecast, repo=REPO, spatial_entry=reviewed.get(g["game_id"]),
                       index_errors=index_errors, review_kwargs={"spatial_index":spatial_index,"spatial_index_sha256":spatial_index_sha,"opportunity_index":opportunity_index,"opportunity_index_sha256":opportunity_index_sha,"repo":REPO}) for g in slate}
    eligible = [g for g in slate if board_receipts[g["game_id"]]["simulation_ready"]]
    # Archives may be displayed for diagnosis, but never certify the rerun.
    for g in eligible:
        g['native_roster_snapshot']=board_receipts[g['game_id']]['native_inputs']['roster_snapshot']
    baseline_slate = eligible if mode == "run" else slate
    docs, blog = run_baseline(baseline_slate, date, mode, baseline_dir, out_dir, n, forecast)
    if mode == "run":
        blog += [{"game_id": g["game_id"], "rc": 4, "tail": ["Blocked by dual-board evidence gate"]}
                 for g in slate if g not in eligible]
    games = []
    for g in slate:
        sim = summarize_sim(docs[g["game_id"]]) if g["game_id"] in docs else None
        a = assess_game(g, sim, lp, sl, layers)
        a["baseline_available"] = sim is not None
        a["baseline_source"] = "%s (file %s)" % (sim["source"], sim["pulled"]) if sim else "unknown"
        a["dual_board_receipt"] = board_receipts[g["game_id"]]
        a["native_acceptance"] = native_acceptance(g, docs.get(g["game_id"]), a["dual_board_receipt"])
        a["simulation_acceptance"] = a["native_acceptance"]
        a["spatial_intelligence"] = a["dual_board_receipt"].get("spatial_review", {"complete":False,"evidence_verified":False,"missing":a["dual_board_receipt"].get("issues",[])})
        a["breakdown_complete"] = bool(a["dual_board_receipt"]["research_complete"]
                                       and a["native_acceptance"]["accepted"])
        games.append(a)
    doc = {"schema": SCHEMA, "status": STATUS, "date": date, "season": season, "week": week, "dry_run": dry_run,
           "generated_et": now_et(), "baseline_mode": mode, "baseline_dir": rel(baseline_dir) if baseline_dir else None,
           "layers": layers, "baseline_log": blog,
           "breakdown_complete": all(g["breakdown_complete"] for g in games),
           "full_breakdown_complete": all(g["breakdown_complete"] for g in games), "projection_ready":False,
           "lessons": {"projection": {"notes": lp["notes"], "loader": lp["loader"], "groups_ord": lp.get("groups_ord"),
                                      "groups": lp["groups"], "player_count": len(lp["player"]), "defense_count": len(lp["defense"]),
                                      "registry_count": lp["registry_count"], "film_count": sum(len(v) for v in lp["film"].values()),
                                      "external_count": len(lp["external"])},
                       "slip": {"notes": sl["notes"], "rules": (sl["rules"] or {}).get("path"), "lesson_count": len(sl["lessons"])}},
           "slip_guardrails": slip_guardrails(sl), "games": games,
           "guards": {"weights_or_formulas_changed": False, "projection_ready": False, "weather_changes_numbers": False,
                      "slip_lessons_touch_projections": False, "picks_emitted": False}}
    if dry_run:
        doc["grading"] = grade(date, games)
    doc["runtime_seconds"] = round(time.time() - t0, 1)
    with open(os.path.join(out_dir, "breakdown.json"), "w") as f:
        json.dump(doc, f, indent=1, default=str)
    with open(os.path.join(out_dir, "breakdown.md"), "w") as f:
        f.write(render_md(doc))
    with open(os.path.join(out_dir, "layers.json"), "w") as f:
        json.dump(layers, f, indent=1)
    if repo_copy:
        rd = os.path.join(REPO, "runs", "sunday_breakdown", date)
        os.makedirs(rd, exist_ok=True)
        for fn in ("breakdown.md", "breakdown.json", "layers.json"):
            with open(os.path.join(out_dir, fn)) as src, open(os.path.join(rd, fn), "w") as dst:
                dst.write(src.read())
    return doc, out_dir


def readiness(date: str) -> dict:
    slate = find_slate(date)
    return {"date": date, "games": [g["game_id"] for g in slate], "layers": inventory_layers(date, slate) if slate else {}, "projection_ready":False,"spatial_intelligence":{g["game_id"]:{"complete":False,"evidence_verified":False,"missing":["READINESS_INVENTORY_ONLY_NOT_VALIDATED"]} for g in slate}}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Sunday full-game breakdown (shadow)")
    ap.add_argument("--date", required=True)
    ap.add_argument("--baseline", choices=["run", "archive", "skip"], default="run")
    ap.add_argument("--baseline-dir")
    ap.add_argument("--out-root", default="/workspace/nfl-runs")
    ap.add_argument("--n", type=int, default=100_000)
    ap.add_argument("--as-of", help="personnel cutoff passed to sim_v7 (default: execution time)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--readiness", action="store_true", help="only print layer readiness for --date")
    ap.add_argument("--no-repo-copy", action="store_true")
    ap.add_argument("--spatial-index")
    ap.add_argument("--spatial-index-sha")
    ap.add_argument("--opportunity-index")
    ap.add_argument("--opportunity-index-sha")
    a = ap.parse_args(argv)
    if a.readiness:
        print(json.dumps(readiness(a.date), indent=1))
        return 0
    doc, out = build(a.date, a.baseline, a.baseline_dir, a.out_root, a.n, a.as_of, a.dry_run, repo_copy=not a.no_repo_copy, spatial_index=a.spatial_index, spatial_index_sha=a.spatial_index_sha, opportunity_index=a.opportunity_index, opportunity_index_sha=a.opportunity_index_sha)
    ok = sum(1 for g in doc["games"] if g["baseline_available"])
    print("%s %s games=%d baseline=%d runtime=%ss" % ("DONE" if doc["breakdown_complete"] else "INCOMPLETE_RESEARCH_ONLY", out, len(doc["games"]), ok, doc["runtime_seconds"]))
    return 0 if doc["breakdown_complete"] else 4


if __name__ == "__main__":
    sys.exit(main())


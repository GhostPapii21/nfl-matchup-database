"""Week 14 native grading supplement. Research only, not validated, not betting advice.

grading.grade (the native packet grader) already grades flagged props, player baselines (receiving yards,
receptions, targets, rushing yards, carries, passing yards and attempts), team points/total/margin and team
markets from the newest packet generated before kickoff in git history, plus locked 100k snapshot team summaries.
This supplement adds, from the same original packet commit:
  * provenance: GitHub server-side push time of the packet commit vs ESPN kickoff
  * game script: first-half and quarter points, half-time leader, home-win probability (packet matchup_pair)
  * combined rushing+receiving yards derived from a player's two baseline means (sum of means, not a quantile)
  * the executed MIN_NE official 100k sim: player box means vs actuals and vs_market probabilities (Brier vs book no-vig)
  * an execution class per game (official sim executed / official sim failed its gate / no sim)
External inputs: the nflverse weekly player file (--nflverse) and a GitHub push-activity export (--activity,
tsv of after_sha, timestamp, type from GET /repos/{owner}/{repo}/activity).
"""
from __future__ import annotations

import argparse, collections, gzip, hashlib, json, subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "grading" / "results"
TEAMS = {"LAR": "LA", "WSH": "WAS"}


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def ts(s):
    return datetime.fromisoformat(str(s).replace("Z", "+00:00"))


def sha_text(s):
    return hashlib.sha256(s.encode()).hexdigest()


def push_time(commit, pushes):
    for after, when in pushes:
        if after.startswith(commit) or subprocess.run(["git", "merge-base", "--is-ancestor", commit, after], cwd=ROOT,
                                                      capture_output=True).returncode == 0:
            return after, when
    return None, None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--nflverse", required=True)
    ap.add_argument("--activity", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    import pandas as pd
    nv = pd.read_csv(a.nflverse, low_memory=False)
    nv = nv[nv["week"] == 14]
    nv = nv.assign(T=nv["team"].map(lambda t: TEAMS.get(t, t)))
    pushes = sorted(((r.split("\t")[0], r.split("\t")[1]) for r in Path(a.activity).read_text().splitlines()
                     if r.count("\t") >= 2 and r.split("\t")[2].strip() == "push"), key=lambda x: x[1])

    def actual(team, short, col):
        hit = nv[(nv["T"] == team) & (nv["player_name"] == short)]
        return float(hit.iloc[0][col]) if len(hit) == 1 and pd.notna(hit.iloc[0][col]) else None

    games, script_rows, combined_rows, sim_rows, market_rows = [], [], [], [], []
    for summ_path in sorted(RES.glob("2026_14_*.summary.json")):
        gid = summ_path.name.split(".")[0]
        summ = json.loads(summ_path.read_text())
        _, commit, rel = summ["packet_source"].split(":", 2)
        raw = git("show", f"{commit}:{rel}")
        pk = json.loads(raw)
        box_path = ROOT / f"data/historical/pbp_log/2026/wk14/{gid}.espn.json.gz"
        comp = json.load(gzip.open(box_path, "rt"))["header"]["competitions"][0]
        kickoff = ts(comp["date"])
        lines = {TEAMS.get(q["team"]["abbreviation"], q["team"]["abbreviation"]): [float(x["displayValue"]) for x in q.get("linescores", [])]
                 for q in comp["competitors"]}
        away, home = pk["game"]["away"], pk["game"]["home"]
        # The grader may name a later commit that carries the same bytes (e.g. a merge). Provenance is the
        # earliest commit holding the identical blob, and GitHub's server-side push time of that commit.
        blob = git("rev-parse", f"{commit}:{rel}").strip()
        same = [c for c in git("log", "--format=%H", "--", rel).split() if
                subprocess.run(["git", "rev-parse", f"{c}:{rel}"], cwd=ROOT, capture_output=True, text=True).stdout.strip() == blob]
        first = same[-1] if same else commit
        after, pushed = push_time(first, pushes)
        ledger = ROOT / f"pipeline/ledgers/{gid}.sim100k.json"
        snaps = sorted((ROOT / "snapshots" / gid).glob("*/summary.json")) if (ROOT / "snapshots" / gid).exists() else []
        sim = json.loads(ledger.read_text()) if ledger.exists() else None
        if sim and sim.get("ran") and sim.get("ok"):
            klass = "official_100k_sim_executed"
        elif sim:
            klass = "official_100k_sim_failed_gate" + ("+locked_snapshot_sim_exists" if snaps else "")
        else:
            klass = "no_100k_sim_packet_engines_only"
        snap_info = []
        for p in snaps:
            c = git("log", "--reverse", "--format=%h %cI", "--", str(p.relative_to(ROOT))).split("\n")[0].split()
            ps = push_time(c[0], pushes)[1] if c else None
            snap_info.append({"path": str(p.relative_to(ROOT)), "commit": c[0] if c else None, "push_utc": ps,
                              "pushed_before_kickoff": bool(ps) and ts(ps) < kickoff})
        g = {"game_id": gid, "kickoff_utc": kickoff.isoformat(), "packet_commit": first, "grader_packet_source_commit": commit,
             "packet_git_blob": blob, "packet_sha256": sha_text(raw),
             "packet_generated_utc": pk.get("generated_utc"), "packet_commit_utc": git("log", "-1", "--format=%cI", first).strip(),
             "push_after_sha": after, "push_utc": pushed,
             "generated_before_kickoff": ts(pk["generated_utc"]) < kickoff,
             "pushed_before_kickoff": bool(pushed) and ts(pushed) < kickoff,
             "espn_box_sha256": hashlib.sha256(box_path.read_bytes()).hexdigest(),
             "execution_class": klass,
             "sim_gate_reasons": [str(x)[:160] for x in (sim or {}).get("reasons", [])[:2]] if sim and not sim.get("ok") else [],
             "locked_snapshot_sims": snap_info,
             "final": {away: sum(lines.get(away, [])), home: sum(lines.get(home, []))}}
        games.append(g)
        mp = (pk.get("team_projection") or {}).get("samplers", {}).get("matchup_pair") or {}
        for side, team in (("home", home), ("away", away)):
            ql = lines.get(team, [])
            if mp.get("first_half") and len(ql) >= 2:
                script_rows.append({"game_id": gid, "team": team, "metric": "first_half_points", "forecast": mp["first_half"][side], "actual": ql[0] + ql[1]})
            for i in range(4):
                q = (mp.get("by_quarter") or {}).get(f"q{i+1}")
                if q and len(ql) > i:
                    script_rows.append({"game_id": gid, "team": team, "metric": f"q{i+1}_points", "forecast": q[side], "actual": ql[i]})
        if mp.get("first_half") and len(lines.get(home, [])) >= 2:
            fh, fa = mp["first_half"]["home"], mp["first_half"]["away"]
            ah, aa = sum(lines[home][:2]), sum(lines[away][:2])
            if ah != aa and fh != fa:
                script_rows.append({"game_id": gid, "team": "GAME", "metric": "halftime_leader", "forecast": home if fh > fa else away,
                                    "actual": home if ah > aa else away, "hit": (fh > fa) == (ah > aa)})
        if "home_win" in mp and g["final"][home] != g["final"][away]:
            y = 1.0 if g["final"][home] > g["final"][away] else 0.0
            script_rows.append({"game_id": gid, "team": "GAME", "metric": "home_win_prob", "forecast": mp["home_win"], "actual": y,
                                "brier": round((mp["home_win"] - y) ** 2, 4)})
        proj = collections.defaultdict(dict)
        for line in (RES / f"{gid}.jsonl").read_text().splitlines():
            r = json.loads(line)
            if r["kind"] == "player_projection" and r["market_type"] in ("rushing_yards", "receiving_yards"):
                proj[(r["team"], r["player"])][r["market_type"]] = (r["projection"]["value"], r["actual"]["value"])
        for (team, player), m in proj.items():
            if len(m) == 2 and all(isinstance(v[1], (int, float)) for v in m.values()):
                f = round(m["rushing_yards"][0] + m["receiving_yards"][0], 1)
                y = m["rushing_yards"][1] + m["receiving_yards"][1]
                combined_rows.append({"game_id": gid, "team": team, "player": player, "metric": "rush_rec_yards_derived_mean",
                                      "forecast": f, "actual": y, "error": round(y - f, 1)})
        if klass == "official_100k_sim_executed":
            res = sim["result"]
            cols = {"carries": "carries", "rush_yds": "rushing_yards", "targets": "targets", "rec": "receptions",
                    "rec_yds": "receiving_yards", "pass_yds": "passing_yards", "pass_att": "attempts"}
            for team, players in res["player_box"]["summary"].items():
                for player, stats in players.items():
                    if player == "UNASSIGNED":
                        continue
                    for k, col in cols.items():
                        if k in stats:
                            y = actual(team, player, col)
                            sim_rows.append({"game_id": gid, "team": team, "player": player, "metric": col, "forecast": round(stats[k]["mean"], 2),
                                             "p10": stats[k].get("p10"), "p90": stats[k].get("p90"), "actual": y,
                                             "in_p10_p90": None if y is None else stats[k]["p10"] <= y <= stats[k]["p90"],
                                             "error": None if y is None else round(y - stats[k]["mean"], 2)})
            fin = g["final"]
            names = {"Minnesota Vikings": "MIN", "New England Patriots": "NE"}
            for m in res["summary"]["vs_market"]:
                if m.get("reference_only"):
                    continue
                side = str(m.get("side", ""))
                if m["market"] in ("moneyline", "spread"):
                    team = names.get(side, side)
                    other = home if team == away else away
                    if m["market"] == "moneyline":
                        y, p = float(fin[team] > fin[other]), m.get("p_model_win")
                    else:
                        marg = fin[team] - fin[other] + m["line"]
                        if marg == 0:
                            continue
                        y, p = float(marg > 0), m.get("p_model_cover")
                else:
                    tot = fin[home] + fin[away]
                    if tot == m["line"]:
                        continue
                    over = side.lower().startswith("over")
                    p = next((m[k] for k in ("p_model_over", "p_model_under", "p_model", "p_model_cover") if k in m), None)
                    if "p_model_under" in m and "p_model_over" not in m:
                        over = False
                    y = float((tot > m["line"]) == over)
                if p is None:
                    continue
                q = m["p_book_novig"]
                market_rows.append({"game_id": gid, "market": m["market"], "book": m["book"], "side": side, "line": m.get("line"),
                                    "p_model": round(p, 4), "p_book_novig": q, "outcome": y,
                                    "brier_model": round((p - y) ** 2, 4), "brier_book": round((q - y) ** 2, 4)})
    out = {"research_only": True, "validated": False, "projection_ready": False, "production_weight": 0.0,
           "breakout_candidates": {"original_pregame_records_found": 0,
                                   "note": "No Week 14 packet, sim ledger or snapshot contains a breakout list. The 31/60 breakout research (PR #316/#317) was built after the games and is retrospective."},
           "games": games, "game_script": script_rows, "combined_derived": combined_rows,
           "min_ne_sim_player_box": sim_rows, "min_ne_sim_vs_market": market_rows}
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"games": len(games), "script": len(script_rows), "combined": len(combined_rows),
                      "sim_players": len(sim_rows), "sim_markets": len(market_rows)}))


if __name__ == "__main__":
    main()

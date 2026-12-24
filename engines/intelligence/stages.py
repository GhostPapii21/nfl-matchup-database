"""The fourteen mandatory intelligence stages. Each takes the frozen inputs and the stages before it, and returns data
plus what evidence was missing. A stage that lacks evidence says so; it never fills the gap.

A stage changes a number only when validation.json marks its effect VALIDATED for the exact model code in use. Every
other effect is shown as context with "changes_the_forecast": false.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from engines.intelligence import history as H, model as M
from engines.intelligence.contract import Stage as S, digest
from engines.intelligence.facts import Facts, _r

ROOT = H.ROOT
VALIDATION = "research/intelligence_pipeline/validation.json"
APPROVED = ("fanduel", "draftkings", "pinnacle", "betmgm")
STAT = {"receiving_yards": "rec_yds", "alt_receiving_yards": "rec_yds", "receptions": "receptions", "rushing_yards": "rush_yds", "alt_rushing_yards": "rush_yds",
        "rush_rec_yards": "rush_rec_yds", "passing_yards": "pass_yds", "alt_passing_yards": "pass_yds", "passing_attempts": "pass_att", "rushing_attempts": "carries"}
POOL = {"targets": "targets", "receptions": "targets", "rec_yds": "targets", "carries": "carries", "rush_yds": "carries", "rush_rec_yds": "carries", "pass_att": "pass_att", "pass_yds": "pass_att"}
WEAK = 25                 # of 32: the bottom quarter of defenses for a metric or zone
DRAWS = 20_000


def validation(root=ROOT):
    """Component verdicts, honoured only when they were measured with this exact model code."""
    from engines.intelligence.backtest import code_hash
    p = Path(root) / VALIDATION
    if not p.is_file():
        return {"status": "NO_VALIDATION", "components": {c: "NOT_TESTED" for c in M.COMPONENTS}, "applied": []}
    raw = p.read_bytes()
    d = json.loads(raw)
    same = d.get("model_code_sha256") == code_hash()
    comp = d["components"] if same else {c: "STALE_VALIDATION" for c in M.COMPONENTS}
    use, live = [c for c, v in comp.items() if v == "VALIDATED"], d.get("live") or {}
    scored = live.get("status") == "VALIDATED" and set(live.get("components") or []) == set(use)      # the exact combination in use must have been scored too
    return {"status": "MODEL_CODE_CHANGED_SINCE_VALIDATION" if not same else "OK" if scored else "COMBINATION_NOT_VALIDATED", "sha256": digest(raw), "components": comp, "applied": use if scored else []}


def _utc(v):
    t = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    return t.replace(tzinfo=timezone.utc) if t.tzinfo is None else t.astimezone(timezone.utc)


class Context:
    """Frozen inputs for one game: the board, the recall, both rendered boards and earlier finished games."""

    def __init__(self, game_id, cutoff, board, recall, receipt, prices=None, qb_evidence=None, ledger=None, hist=None, artifacts=None, root=ROOT):
        season, week, self.away, self.home = int(game_id[:4]), int(game_id[5:7]), *game_id.split("_")[2:]
        self.game_id, self.season, self.week, self.cutoff, self.root = game_id, season, week, cutoff, Path(root)
        self.board, self.recall, self.receipt, self.prices, self.qb_evidence, self.ledger = board, recall or {}, receipt or {}, prices, qb_evidence, ledger or {}
        self.artifacts = artifacts or {}
        self.hist = hist or H.load()
        self.f = Facts(self.hist, season, week)
        self.valid = validation(root)
        self.teams = (self.home, self.away)
        self.opp = {self.home: self.away, self.away: self.home}
        self.side = {t: (board.get("sides") or {}).get(f"{t}_vs_{self.opp[t]}") or {} for t in self.teams}      # offense t, defense opp
        self.wet, self.wind = self._weather()
        self.names = self._names()
        self.qb = {t: self._qb(t) for t in self.teams}
        self.active = {t: self._active(t) for t in self.teams}

    def inputs(self):
        """What identifies the evidence. Any change here changes every input hash."""
        return {"board": digest(self.board), "recall": digest(self.recall), "dual_board_receipt": digest(self.receipt), "prices": digest(self.prices), "qb_evidence": digest(self.qb_evidence), "lessons": digest(self.ledger),
                "validation": self.valid.get("sha256"), "play_by_play": self.pbp_hashes(), "game_id": self.game_id, "cutoff": self.cutoff}

    def pbp_hashes(self):
        pins = json.loads((self.root / "engines/current_inputs.json").read_text())["inputs"]
        return {k: pins[k]["sha256"] for k in ("pbp_2024", "pbp_2025_full", "pbp_2026")}

    def timestamps(self, *keys):
        s = self.board.get("sources") or {}
        out = {k: (s.get(k) or {}).get("retrieved_utc") for k in keys if (s.get(k) or {}).get("retrieved_utc")}
        return out | {"board": self.board.get("board_built_utc")}

    def _weather(self):
        w = self.board.get("weather") or {}
        if w.get("status") == "INDOOR":
            return False, 0.0
        k = w.get("at_kickoff") or {}
        return (k.get("precip_chance_pct") or 0) >= 50, float(k.get("wind_mph") or 0)

    def _names(self):
        from rico_slips.boxscore import norm_name
        out = {}
        for t in self.teams:
            o = self.side[t].get("opportunity") or {}
            for r in [*(o.get("receivers") or []), *(o.get("rushers") or [])]:
                if r.get("player_id"):
                    out[norm_name(r["player"])] = (r["player_id"], t, r["pos"], r["player"])
        full = self._roster_names()
        for t in self.teams:
            for i, n, p in full.get(t, []):
                out.setdefault(norm_name(n), (i, t, p, n))
        return out

    def _roster_names(self):
        import pandas as pd
        pins = json.loads((self.root / "engines/current_inputs.json").read_text())["inputs"]
        d = pd.read_parquet(self.root / pins["roster_2026"]["path"], columns=["team", "gsis_id", "full_name", "position", "week"]).dropna(subset=["gsis_id"])
        d = d[d.team.isin(self.teams) & d.position.isin(["QB", "RB", "FB", "WR", "TE"])].sort_values("week").drop_duplicates("gsis_id", keep="last")
        return {t: list(zip(x.gsis_id, x.full_name, x.position.replace("FB", "RB"))) for t, x in d.groupby("team")}

    def resolve(self, name):
        from rico_slips.boxscore import norm_name
        return self.names.get(norm_name(name or ""))

    def status(self, team, name):
        from rico_slips.boxscore import norm_name
        for i in self.side[team].get("offense_injuries") or []:
            if norm_name(i.get("player") or "") == norm_name(name or ""):
                return {"status": i.get("espn") or i.get("game_status"), "level": i.get("status_level") or 0}
        return {"status": None, "level": 0}

    def _qb(self, team):
        """Reviewed evidence first, then the board's listed starter. A starter who is ruled out is never used silently."""
        e = ((self.qb_evidence or {}).get("team_qbs") or {}).get(team)
        name = ((self.board.get("game") or {}).get("listed_qbs") or {}).get(team)
        if e and e.get("player_id"):
            full = next((v[3] for v in self.names.values() if v[0] == e["player_id"]), None)
            return {"player_id": e["player_id"], "name": full, "source": "pregame/qb_evidence (dated reports, not an official announcement)", "confirmed": e.get("mode") == "confirmed", "listed": name}
        hit = self.resolve(name)
        st = self.status(team, name)
        return {"player_id": hit[0] if hit else None, "name": name, "source": "listed starter in the schedule feed", "confirmed": False, "listed": name, "injury_status": st["status"], "ruled_out": st["level"] >= 3}

    def _active(self, team):
        o = self.side[team].get("opportunity") or {}
        ids = [r["player_id"] for r in [*(o.get("receivers") or []), *(o.get("rushers") or [])] if r.get("player_id") and self.status(team, r["player"])["level"] < 3]
        if self.qb[team]["player_id"]:
            ids.append(self.qb[team]["player_id"])
        return list(dict.fromkeys(ids))

    def line(self):
        m = self.board.get("market") or {}
        return (-float(m["home_spread"]) if m.get("home_spread") is not None else None), m.get("total")

    def draw(self, use, *, n=DRAWS, actives=None, tag=""):
        spread, total = self.line()
        fc = M.Forecaster(self.hist, self.season, self.week, use)
        co = (self.board.get("game") or {}).get("coaches") or {}
        return fc.draw(self.game_id, self.home, self.away, spread, total, coaches=co, actives=actives or self.active, qbs={t: self.qb[t]["player_id"] for t in self.teams},
                       wet=self.wet, wind=self.wind, n=n, seed=M.seed_for(M.VERSION, self.game_id, tag))

    def effect(self, component):
        v = self.valid["components"].get(component, "NOT_TESTED")
        return {"component": component, "verdict": v, "changes_the_forecast": v == "VALIDATED"}


def quant(a):
    q = np.quantile(a, [.1, .25, .5, .75, .9])
    return {"mean": _r(a.mean(), 2), "p10": _r(q[0], 1), "p25": _r(q[1], 1), "median": _r(q[2], 1), "p75": _r(q[3], 1), "p90": _r(q[4], 1)}


# Every stage: fn(ctx, up) -> (data, missing evidence, critical blockers, unavailable but disclosed, source timestamps)

def recall(c, up):
    r, led = c.recall, {x["lesson_id"]: x for x in c.ledger.get("lessons") or []}
    dates = dict(zip(c.hist.plays.game_id, c.hist.plays.week))
    names = {c.home, c.away}
    rows = []
    for x in r.get("lessons") or []:
        l = led.get(x.get("lesson_id"), {})
        games = sorted(set(l.get("source_game_ids") or []))
        same = [g for g in games if names & set(g.split("_")[2:])]
        n, bad = x.get("source_game_count") or len(games), l.get("oppose_n")
        on = x.get("status") == "active" and x.get("disposition") not in ("rejected", "held")
        rows.append({"lesson_id": x["lesson_id"], "signal": x.get("signal_id"), "engine": x.get("engine"), "claim": l.get("claim"), "evidence_as_of": x.get("evidence_as_of"),
                     "original_games": [{"game_id": g, "season_week": g[:7], "week": int(dates.get(g, int(g[5:7])))} for g in (same or games)[-3:]], "games": n, "games_against_the_claim": bad,
                     "applicability": "same team" if same else "league-wide pattern", "similarities": [f"involves {', '.join(sorted(names & set(g.split('_')[2:])))}: {g}" for g in same[-3:]] or ["same situation type"],
                     "differences": ["evidence comes from other teams"] if not same else ["different opponent or personnel; not adjusted"], "confidence": x.get("confidence"), "validation_status": x.get("status"),
                     "failed_its_unseen_test": l.get("holdout_improved") is False, "disposition": x.get("disposition"), "reason": x.get("reason"), "authorized_to_change_numbers": bool(on and x.get("production_weight_changed"))})
    # Structured search beyond head-to-head: weather, line and team-quality neighbours among finished games.
    spread, total = c.line()
    t = c.f.teams[c.f.teams.home].dropna(subset=["margin", "spread", "total"])
    like = t[(t.spread - (spread or 0)).abs().le(2) & (t.total - (total or 44)).abs().le(3)]
    wx = t[t.wet] if c.wet else t[t.indoor] if (c.board.get("weather") or {}).get("status") == "INDOOR" else t[~t.wet & ~t.indoor]
    rem = t[((t.team == c.home) & (t.opp == c.away)) | ((t.team == c.away) & (t.opp == c.home))]
    coach = (c.board.get("game") or {}).get("coaches") or {}
    a = c.f.teams
    duel = a[(a.coach == coach.get(c.home)) & a.game_id.isin(a[a.coach == coach.get(c.away)].game_id)]
    brief = lambda x: [{"game_id": g.game_id, "home_line": -g.spread, "total_line": g.total, "home_margin": g.margin, "combined_passes": int(a[a.game_id == g.game_id].att.sum())} for g in x.tail(5).itertuples()]
    data = {"lessons": rows, "supporting": sum(not x["failed_its_unseen_test"] for x in rows), "counterevidence": sum(x["failed_its_unseen_test"] for x in rows),
            "authorized": [x["lesson_id"] for x in rows if x["authorized_to_change_numbers"]], "disabled_or_rejected": sum(x["disposition"] in ("rejected", "held") for x in rows),
            "game_search": {"previous_meetings": brief(rem), "same_head_coaches": brief(t[t.game_id.isin(duel.game_id)]), "similar_line_and_total": {"games": len(like), "home_margin_mean": _r(like.margin.mean(), 1), "examples": brief(like)},
                            "similar_weather": {"games": len(wx), "examples": brief(wx)}}, "recall_id": r.get("recall_id"), "memory_hash": r.get("memory_hash")}
    crit = [] if r.get("recall_id") and c.receipt.get("recall_verified") else ["mandatory lesson recall not verified"]
    return data, [], crit, ["scheme, archetype and slip-failure tags are not stored in lesson memory, so retrieval by those labels is not possible"], {"recall": r.get("recalled_at")}


def personnel(c, up):
    out, miss, crit = {}, [], []
    for t in c.teams:
        s, b = c.side[t], (c.board.get("teams") or {}).get(t) or {}
        inj = [{"player": i.get("player"), "position": i.get("position"), "status": i.get("espn") or i.get("game_status"), "level": i.get("status_level"), "snap_share": i.get("snap_share")}
               for i in s.get("offense_injuries") or [] if (i.get("status_level") or 0) >= 2 and (i.get("snap_share") or 0) >= .25]
        ol = [i for i in inj if i["position"] in ("T", "G", "C", "OL", "OT", "OG")]
        front = [i for i in inj if i["position"] in ("DT", "DE", "DL", "NT", "LB", "OLB", "ILB", "EDGE", "MLB")]
        sec = [i for i in inj if i["position"] in ("CB", "S", "SS", "FS", "DB")]
        form = c.f.team_form(t)
        co = ((c.board.get("game") or {}).get("coaches") or {}).get(t)
        out[t] = {"form": form, "coach": co, "coach_new_this_season": c.f.coach(co, t)["first_season_here"], "quarterback": c.qb[t], "injuries": inj, "offensive_line": ol, "front_seven": front, "secondary": sec,
                  "returning": [{"player": x.get("player"), "position": x.get("position"), "games_missed": x.get("games_missed"), "snap_pct_last_game": x.get("snap_pct_last_game"), "status": x.get("status")} for x in s.get("returning") or []],
                  "roster_moves": b.get("roster_moves"), "redistribution_last3_vs_before": c.f.share_changes(t), "identity": {"offense": _identity(form), "context": (c.board.get("context") or {}).get(t)}}
        if not c.qb[t]["player_id"] or c.qb[t].get("ruled_out"):
            crit.append(f"{t} starting quarterback unresolved")
        elif not c.qb[t]["confirmed"]:
            miss.append(f"{t} quarterback expected, not officially confirmed")
        if not s.get("official_inactives"):
            miss.append(f"{t} official inactives not published at the cutoff")
        if not c.active[t]:
            crit.append(f"{t} has no resolved active skill players")
    age = (_utc(c.cutoff) - _utc((c.board.get("sources") or {}).get("rosters", {}).get("retrieved_utc") or c.board.get("board_built_utc"))).total_seconds() / 3600
    if age > 48:
        crit.append(f"roster and injury evidence is {age:.0f} hours older than the cutoff")
    return {"teams": out, "evidence_age_hours": _r(age, 1), "effect": c.effect("personnel")}, miss, crit, ["snap restrictions are not published", "play-caller below head coach is not in the data"], c.timestamps("rosters", "injuries", "depth_charts", "snap_counts")


def _identity(form):
    a, b = form["season"], form["last5"]
    if not a or not b:
        return "too few games"
    d = b["pass_attempts"] - a["pass_attempts"]
    return f"{a['pass_attempts']} passes and {a['carries']} carries a game this season; {b['pass_attempts']} and {b['carries']} over the last five ({'more' if d > 0 else 'fewer'} passes)"


def environment(c, up):
    w, g = c.board.get("weather") or {}, c.board.get("game") or {}
    k = w.get("at_kickoff") or {}
    indoor = w.get("status") == "INDOOR"
    crit = [] if w.get("status") in ("OK", "INDOOR") else [f"weather status {w.get('status')}"]
    tests = c.f.weather_effect()
    now = [n for n, on in (("rain", c.wet), ("wind_15_plus", c.wind >= 15)) if on]
    data = {"stadium": g.get("stadium_id"), "roof": g.get("roof"), "surface": g.get("surface"), "indoor": indoor, "at_kickoff": k, "during_game": w.get("during_game"), "flags": w.get("flags"),
            "conditions_present": now, "historical_tests": tests, "supported_effects_now": [{"condition": n, **r} for n in now for r in tests[n] if r["verdict"] == "SUPPORTED"],
            "hypotheses_now": [{"condition": n, "measure": r["measure"]} for n in now for r in tests[n] if r["verdict"] != "SUPPORTED"], "effect": c.effect("weather"),
            "reading": "Rain is not assumed to mean an under or more rushing. Only effects found in both periods are called supported, and none changes a forecast until the full forecast improves with it."}
    gone = [] if indoor else ["wind gusts, humidity, rain intensity and field condition are not in the stored forecast", "forecast uncertainty is not published by the source"]
    return data, [], crit, gone + ["kicking and red-zone weather effects are not tested"], {"weather": w.get("retrieved_utc")} | c.timestamps()


def positional_defense(c, up):
    data = {t: c.f.defense(t) for t in c.teams}
    miss = [f"{t}: fewer than ten games" for t in c.teams if data[t]["WR"]["games"]["last10"] < 10]
    return {"defenses": data, "rank_meaning": "1 = strongest defense for that metric; 32 = weakest", "personnel_changes": {t: {"front_seven": up["team_personnel"]["teams"][t]["front_seven"], "secondary": up["team_personnel"]["teams"][t]["secondary"]} for t in c.teams},
            "effect": c.effect("matchup")}, miss, [], ["slot against outside splits need alignment data that is not in the play-by-play", "opponent-adjusted allowance has not been validated, so it is not shown"], c.timestamps("pbp")


def tactical(c, up):
    a, who = c.f.zones()
    out, miss = {}, [i.split(":", 1)[-1] for i in c.receipt.get("issues") or [] if any(k in i for k in ("zones", "SPATIAL"))]
    for d in c.teams:
        off = c.opp[d]
        rows = [{"zone": z, "targets": int(r.t), "yards_per_target": _r(r.ypt, 2), "touchdowns": int(r.td), "rank": int(r["rank"])} for z, r in a.loc[d].iterrows()] if d in a.index.get_level_values(0) else []
        weak = []
        for r in sorted((r for r in rows if r["rank"] >= WEAK and r["targets"] >= 12), key=lambda r: -r["rank"]):
            fit = []
            for pid in c.active[off]:
                if (pid, r["zone"]) in who.index:
                    mine = who.loc[pid]
                    fit.append({"player_id": pid, "player": _nm(c, pid), "targets_there": int(who.loc[(pid, r["zone"])].t), "share_of_his_targets": _r(who.loc[(pid, r["zone"])].t / mine.t.sum())})
            weak.append(r | {"production_allowed": "yards per target", "defenders": _defenders(c, off, r["zone"]), "players_who_work_there": sorted((x for x in fit if x["targets_there"] >= 3), key=lambda x: -x["targets_there"])[:4],
                             "limit": "The weakness alone is not a projection. It needs the player's own targets, set in the opportunity stage."})
        cov = c.side[off].get("coverage_profile") or {}
        out[d] = {"zones_allowed": rows, "weak_zones": weak, "coverage": {k: cov.get(k) for k in ("man_rate", "zone_rate", "pressure_rate", "blitz_this_season", "coverage_this_season")}, "opposing_quarterback": c.qb[off]}
    crit = [] if c.receipt.get("renderer_ready") and c.artifacts.get("tactical_v5") else ["Tactical V5 board not rendered"]
    return {"board": {"id": "GHOST6_TACTICAL_V5", "file": "tactical_v5/tactical_v5.html", "sha256": c.artifacts.get("tactical_v5"), "design": "canonical, unchanged"}, "defenses": out,
            "effect": c.effect("matchup")}, miss, crit, ["defender assignments are depth-chart positions, not measured coverage", "current routes and package rates are not available"], c.timestamps("pbp", "ftn_charting", "participation")


def _nm(c, pid):
    return next((v[3] for v in c.names.values() if v[0] == pid), None) or (c.hist.players[c.hist.players.player_id == pid].name.iloc[-1] if (c.hist.players.player_id == pid).any() else pid)


def _defenders(c, off, zone):
    d = c.side[off].get("defenders") or {}
    flat = [x for v in (d.values() if isinstance(d, dict) else [d]) for x in (v if isinstance(v, list) else [v]) if isinstance(x, dict)]
    want = ("CB", "S", "SS", "FS", "NB", "DB") if "1" in zone or "20" in zone else ("LB", "ILB", "MLB", "S", "SS", "NB")
    return [{k: x.get(k) for k in ("player", "position", "pos", "slot") if x.get(k)} for x in flat if str(x.get("position") or x.get("pos") or x.get("slot") or "").rstrip("0123456789") in want][:4]


def rushing(c, up):
    a, o, who = c.f.lanes()
    p = c.hist.players[(c.hist.players.season == c.season) & (c.hist.players.week < c.week)]
    out, miss = {}, [i.split(":", 1)[-1] for i in c.receipt.get("issues") or [] if "rushing_lanes" in i]
    for off in c.teams:
        d = c.opp[off]
        lanes = [{"lane": l, "defense_ypc": _r(r.ypc, 2), "defense_carries": int(r.n), "defense_rank": int(r["rank"]), "defense_explosive": int(r.ex), "offense_ypc": _r(o.ypc.get((off, l)), 2),
                  "offense_rank": int(o["rank"].get((off, l), 0)) or None} for l, r in a.loc[d].iterrows()]
        weak = {x["lane"] for x in lanes if x["defense_rank"] >= WEAK and x["defense_carries"] >= 15}
        backs = []
        for pid in c.active[off]:
            if c.hist.pos.get(pid) != "RB":
                continue
            g = p[p.player_id == pid]
            tc = p[p.team == off].groupby("week").carries.sum()
            mine = who.loc[pid] if pid in who.index.get_level_values(0) else None
            dist = {l: int(r.n) for l, r in mine.iterrows()} if mine is not None else {}
            backs.append({"player_id": pid, "player": _nm(c, pid), "games": len(g), "last7": [{"week": int(r.week), "carries": int(r.carries), "yards": int(r.rush_yds), "targets": int(r.targets)} for r in g.tail(7).itertuples()],
                          "yards_per_carry": _r(g.rush_yds.sum() / max(g.carries.sum(), 1), 2), "carries_sd": _r(g.carries.std(), 1), "backfield_share_last3": _r(g[g.week.isin(tc.index[-3:])].carries.sum() / max(tc[-3:].sum(), 1)),
                          "lane_carries": dist, "share_of_carries_in_weak_lanes": _r(sum(n for l, n in dist.items() if l in weak) / max(sum(dist.values()), 1)) if dist else None, "receiving_targets_pg": _r(g.targets.mean(), 1),
                          "carries_needed": {str(y): _r(y / max(g.rush_yds.sum() / max(g.carries.sum(), 1), 1), 1) for y in (50, 75, 100)} if len(g) else {}})
        out[off] = {"against": d, "lanes": lanes, "weak_lanes": sorted(weak), "running_backs": backs, "offensive_line_injuries": up["team_personnel"]["teams"][off]["offensive_line"], "defensive_front_injuries": up["team_personnel"]["teams"][d]["front_seven"]}
    crit = [] if c.receipt.get("renderer_ready") and c.artifacts.get("rushing_v4") else ["Rushing V4 board not rendered"]
    return {"board": {"id": "GHOST6_RUSHING_V4", "file": "rushing_v4/rushing_v4.html", "sha256": c.artifacts.get("rushing_v4"), "design": "canonical, unchanged"}, "offenses": out,
            "effect": c.effect("matchup")}, miss, crit, ["run concept and box counts are not in the play-by-play"], c.timestamps("pbp")


def situational(c, up):
    pace = c.f.pace()
    out = {}
    get = lambda rows, m: next(r["season"] for r in rows if r["metric"] == m)
    for off in c.teams:
        d = c.opp[off]
        o, a = c.f.situational(off, "offense"), c.f.situational(d, "defense")
        mid = lambda m: _r((get(o, m) + get(a, m)) / 2)
        good = [m for m in ("points_per_drive", "three_and_out_rate", "third_down_conversion", "early_down_success", "sack_rate") if next(r["league_rank"] for r in o if r["metric"] == m) <= next(33 - r["league_rank"] for r in a if r["metric"] == m)]
        q = c.side[off].get("qb") or {}
        out[off] = {"offense": o, "opposing_defense": a, "seconds_per_snap": {k: _r(v, 1) for k, v in pace.loc[off].items() if k != "other"},
                    "drive_sustainability": {"favorable_measures": good, "of": 5, "reading": "can sustain drives" if len(good) >= 4 else "mixed" if len(good) >= 2 else "likely to struggle", "basis": "offense rank against defense rank on five drive measures; descriptive"},
                    "quarterback_under_pressure": q, "red_zone": {"expected_trips": mid("red_zone_trips_pg"), "expected_plays": mid("red_zone_plays_pg"), "td_rate_offense": get(o, "red_zone_td_rate"), "td_rate_allowed": get(a, "red_zone_td_rate"),
                                 "tds_outside_red_zone_pg": get(o, "tds_outside_red_zone_pg"), "usage": c.f.red_zone_usage(off), "note": "Expected trips are the average of what this offense earns and this defense allows. Touchdown rates on this few trips are volatile."}}
    return {"offenses": out}, [], [], ["pressure is quarterback hits plus sacks; hurries are not in the play-by-play", "first-read targets are not available"], c.timestamps("pbp")


def breakout(c, up):
    rows = []
    mk = {"WR": ("rec_yds", 80), "TE": ("rec_yds", 60), "RB": ("rush_yds", 80)}
    fc = M.Forecaster(c.hist, c.season, c.week, M.COMPONENTS)
    for off in c.teams:
        d, w = c.opp[off], {x.get("player_id"): x for x in [*((c.side[off].get("watch") or {}).get("receivers") or []), *((c.side[off].get("watch") or {}).get("rushers") or [])]}
        zone = up["tactical_v5"]["defenses"][d]["weak_zones"]
        for r in fc.roster(off, c.active[off]):
            if r["pos"] not in mk or (r["raw_targets"] < 3 and r["raw_carries"] < 7):
                continue
            m, bar = mk[r["pos"]]
            q, vol = fc.rates(r, d), r["raw_carries"] if m == "rush_yds" else r["raw_targets"]
            per = q["ypc"] if m == "rush_yds" else q["catch"] * q["ypr"]
            tab = up["positional_defense"]["defenses"][d][r["pos"]]["rows"]
            rank = next(x["league_rank"] for x in tab if x["metric"] == ("rush_yards_pg" if m == "rush_yds" else "rec_yards_pg"))
            mech = [f"{d} ranks {rank} of 32 in {'rushing' if m == 'rush_yds' else 'receiving'} yards allowed to {r['pos']}s"] if rank >= WEAK else []
            mech += [f"{d} is weak at {z['zone']}, where he has {x['targets_there']} targets" for z in zone for x in z["players_who_work_there"] if x["player_id"] == r["player_id"] and m == "rec_yds"][:2]
            if m == "rush_yds":
                b = next((x for x in up["rushing_v4"]["offenses"][off]["running_backs"] if x["player_id"] == r["player_id"]), {})
                if (b.get("share_of_carries_in_weak_lanes") or 0) >= .3:
                    mech.append(f"{b['share_of_carries_in_weak_lanes']:.0%} of his carries go to lanes {d} defends poorly")
            mech += [f"{x['measure'].replace('_', ' ')} up {x['change']:.0%} over the last three games" for x in up["team_personnel"]["teams"][off]["redistribution_last3_vs_before"] if x["player_id"] == r["player_id"] and x["change"] > 0]
            need = bar / max(per, .1)
            rows.append({"player_id": r["player_id"], "player": _nm(c, r["player_id"]), "team": off, "position": r["pos"], "market": m, "threshold": bar, "mechanisms": mech, "comparables": c.f.comps(r["pos"], m, vol, d, bar - .5),
                         "required_opportunity": _r(need, 1), "usual_opportunity": _r(vol, 1), "required_efficiency_at_usual_volume": _r(bar / max(vol, .5), 1), "usual_efficiency": _r(per, 1),
                         "needs": f"about {need:.0f} {'carries' if m == 'rush_yds' else 'targets'} at his usual rate", "prevented_by": ["ordinary volume" if need > vol * 1.3 else "a below-average efficiency day", *(["rain lowers catch rate"] if c.wet and m == "rec_yds" else [])],
                         "board_probability": (w.get(r["player_id"]) or {}).get("p80") if bar == 80 else None, "status": "HYPOTHESIS" if mech else "NO_MECHANISM_FOUND"})
    return {"candidates": sorted(rows, key=lambda r: (-len(r["mechanisms"]), r["required_opportunity"] / max(r["usual_opportunity"], .1))), "note": "Hypotheses only. A weak defense does not confirm a breakout; simulated chances are added after the simulations."}, [], [], ["validated breakout probabilities do not exist yet"], c.timestamps("pbp")


def script(c, up):
    spread, total = c.line()
    if spread is None or total is None:
        return {"status": "NO_LINE"}, [], ["no spread or total at the cutoff"], [], c.timestamps()
    d = c.draw(M.COMPONENTS, tag="script")
    mt, ct = c.f.state_time()
    out = {}
    sit = up["situational_football"]["offenses"]
    for t in c.teams:
        x, fav = d["teams"][t], spread if t == c.home else -spread
        b = "favorite_7_plus" if fav > 6.4 else "favorite_3_to_6" if fav > 2.4 else "near_even" if fav > -2.5 else "dog_3_to_6" if fav > -6.5 else "dog_7_plus"
        out[t] = {"favored_by": fav, "final_margin_states": M.script_table(x), "pass_attempts": quant(x["pass_att"]), "carries": quant(x["carries"]), "plays_without_sacks": quant(x["pass_att"] + x["carries"]),
                  "share_of_snaps_by_score": {"bucket": b, "team_games": int(ct[b]), **{k: _r(v) for k, v in mt.loc[b].items()}}, "expected_possessions": _r((next(r["season"] for r in sit[t]["offense"] if r["metric"] == "possessions_pg") + next(r["season"] for r in sit[t]["opposing_defense"] if r["metric"] == "possessions_pg")) / 2, 1)}
    m = d["margin_home"]
    p = lambda k: _r(np.mean(k))
    data = {"spread_home_favored_by": spread, "total": total, "teams": out,
            "game": {"competitive_within_7": p(np.abs(m) <= 7), f"{c.home}_by_8_plus": p(m >= 8), f"{c.away}_by_8_plus": p(m <= -8), f"{c.home}_by_14_plus": p(m >= 14), f"{c.away}_by_14_plus": p(m <= -14)},
            "scoring_progression": {k: ((c.board.get("team_projection") or {}).get("samplers") or {}).get("matchup_pair", {}).get(k) for k in ("first_half", "by_quarter")},
            "influenced_by": [{"stage": "market line", "how": "sets the middle of the margin distribution; the spread is historical error around closing lines", "numeric": True},
                              {"stage": "situational_football", "how": "possession counts", "numeric": True}, {"stage": "team_personnel", "how": "recent pass and run volume of both teams", "numeric": True},
                              {"stage": "environment", "how": f"rain={c.wet}, wind={c.wind:.0f} mph enter the volume model shown here", "numeric": True},
                              *[{"stage": s, "how": "read as context; no tested effect on game script", "numeric": False} for s in ("historical_recall", "positional_defense", "tactical_v5", "rushing_v4", "breakout_environment")]],
            "effect": c.effect("script"), "uncertainty": "Margins come from closing-line errors since 2023. Using the script to move player numbers has not been proven to help, so it is used for stress tests only."}
    return data, [], [], ["scoring progression by quarter comes from a separate research engine"], c.timestamps("games")


def coaching(c, up):
    co, out = (c.board.get("game") or {}).get("coaches") or {}, {}
    st = up["game_script"].get("game") or {}
    for t in c.teams:
        x = c.f.coach(co.get(t), t)
        w, l = x["with_this_team"], x["league"]
        diff = {k: _r(w[k]["pass_rate"] - l[k]["pass_rate"]) for k in ("neutral_early_down", "leading_8_plus", "trailing_8_plus", "red_zone") if w[k]["pass_rate"] is not None}
        opp = st.get(f"{c.opp[t]}_by_8_plus") or 0
        mine = st.get(f"{t}_by_8_plus") or 0
        out[t] = x | {"pass_rate_vs_league": diff, "expected_response": {"most_likely_lopsided_script": "trailing" if opp > mine else "leading", "probability": max(opp, mine), "pass_rate_there": w["trailing_8_plus" if opp > mine else "leading_8_plus"]["pass_rate"]},
                      "backfield": "one lead back" if (x["lead_back_share_of_rb_carries"] or 0) >= .65 else "shared", "new_coach": x["first_season_here"]}
    miss = [f"{t} head coach not listed" for t in c.teams if not co.get(t)]
    return {"teams": out, "effect": c.effect("coaching"), "reading": "These are past tendencies. In our tests they did not make later forecasts better, so they change no number."}, miss, [], ["coordinators, formation plans and in-game adjustments are not in the data", "rematch adjustments have too few games to measure"], c.timestamps("pbp")


def opportunity(c, up):
    use = c.valid["applied"]
    live, stress = c.draw(use, tag="forecast"), c.draw(M.COMPONENTS, tag="stress")
    c.live, c.stress = live, stress
    snaps = _snaps(c)
    out = {}
    for t in c.teams:
        x, y = live["teams"][t], stress["teams"][t]
        o = c.side[t].get("opportunity") or {}
        brd = {r.get("player_id"): r for r in [*(o.get("receivers") or []), *(o.get("rushers") or [])]}
        rz = {r["player_id"]: r for r in up["situational_football"]["offenses"][t]["red_zone"]["usage"]}
        rows = []
        for pid, p in x["players"].items():
            v = p["targets"] + p["carries"]
            z = y["players"][pid]
            by = {k: {"targets": _r(z["targets"][m].mean(), 1), "carries": _r(z["carries"][m].mean(), 1)} for k, m in (("leading_8_plus", y["margin"] >= 8), ("within_7", np.abs(y["margin"]) <= 7), ("trailing_8_plus", y["margin"] <= -8)) if m.any()}
            a, b = by.get("leading_8_plus", {}), by.get("trailing_8_plus", {})
            swing = (abs((a.get("targets") or 0) + (a.get("carries") or 0) - (b.get("targets") or 0) - (b.get("carries") or 0))) / max(v.mean(), .5)
            rows.append({"player_id": pid, "player": _nm(c, pid), "position": p["pos"], "games_used": p["games"], "target_share": _r(p["target_share"]), "carry_share": _r(p["carry_share"]), "targets": quant(p["targets"]), "carries": quant(p["carries"]), "touch_chances": quant(v),
                         "snap_share_last3": snaps.get(pid), "red_zone": rz.get(pid), "volatility": _r(v.std() / max(v.mean(), .1), 2), "by_script": by, "script_dependency": _r(swing, 2), "injury_status": c.status(t, _nm(c, pid))["status"] if c.status(t, _nm(c, pid))["level"] >= 2 else None,
                         "board_expected": {k: (brd.get(pid) or {}).get(k) for k in ("targets_mean", "carries_mean")}})
        used = {k: _r(sum(p[k].mean() for p in x["players"].values()), 2) for k in ("targets", "carries")}
        out[t] = {"team_pass_attempts": quant(x["pass_att"]), "team_targets": quant(x["targets"]), "team_carries": quant(x["carries"]), "players": sorted(rows, key=lambda r: -r["touch_chances"]["mean"]),
                  "reconciliation": {"holds_in_every_draw": x["conserved"], "named_players": used, "left_for_others": {"targets": _r(x["targets"].mean() - used["targets"], 2), "carries": _r(x["carries"].mean() - used["carries"], 2)}},
                  "redistribution": up["team_personnel"]["teams"][t]["redistribution_last3_vs_before"], "coaching_dependency": up["coaching_decisions"]["teams"][t]["backfield"]}
    crit = [] if "opportunity" in use else ["opportunity model has no current validation"]
    crit += [f"{t} player opportunities do not reconcile to the team" for t in c.teams if "opportunity" in use and not live["teams"][t]["conserved"]]
    return {"teams": out, "applied_components": use, "effect": c.effect("opportunity"), "boards_used": {"tactical_v5": up["tactical_v5"]["board"]["sha256"], "rushing_v4": up["rushing_v4"]["board"]["sha256"]}}, [], crit, ["routes run are not published before kickoff"], c.timestamps("snap_counts", "pbp")


def _snaps(c):
    import pandas as pd
    pins = json.loads((c.root / "engines/current_inputs.json").read_text())["inputs"]
    d = pd.read_parquet(c.root / pins["snaps_2026"]["path"])
    r = pd.read_parquet(c.root / pins["roster_2026"]["path"], columns=["pfr_id", "gsis_id"]).dropna().drop_duplicates("pfr_id")
    d = d[(d.week < c.week) & d.team.isin(c.teams)].merge(r, left_on="pfr_player_id", right_on="pfr_id")
    return {i: _r(x.sort_values("week").offense_pct.tail(3).mean()) for i, x in d.groupby("gsis_id")}


def randomness(c, up):
    spread, _ = c.line()
    s = c.f.surprises(abs(spread or 0))
    st = c.stress["teams"]
    size = {}
    for t in c.teams:
        x = st[t]
        lo, hi = np.quantile(x["pass_att"] + x["carries"], [.1, .9])
        size[t] = {"plays_p10": _r(lo, 0), "plays_p90": _r(hi, 0), "passes_if_losing_by_14": _r(x["pass_att"][x["margin"] <= -14].mean(), 1), "carries_if_winning_by_14": _r(x["carries"][x["margin"] >= 14].mean(), 1)}
    quiet = ["unexpected pressure", "in-game injuries", "weather changing during the game", "one explosive play"]
    return {"observed_rates": s, "volume_range": size, "not_estimated": [{"event": q, "why": "no reliable pregame base rate in our data; no number is given"} for q in quiet],
            "note": "Rates are how often games with a similar line went this way since 2023, with 95% ranges. This is separate from the Game Randomness simulation."}, [], [], [], c.timestamps("pbp")


def price_rows(c):
    """Current quotes at approved books, matched to players. {(player_id, market, line, side): {book: american}}"""
    out, unknown = {}, set()
    p = c.prices or {}
    for r in p.get("rows") or []:
        m, b = STAT.get(r.get("market")), r.get("book")
        if not m or b not in APPROVED or r.get("american") is None or r.get("line") is None:
            continue
        name, side = r.get("player"), r.get("side") or ""
        if not name:
            name, _, side = side.rpartition(" ")
        who = c.resolve(name)
        if side not in ("Over", "Under"):
            continue
        if not who:
            unknown.add(name)
            continue
        out.setdefault((who[0], m, float(r["line"]), side.lower()), {})[b] = float(r["american"])
    return out, sorted(unknown)


def main_line(rows, pid, market):
    """The line most approved books quote on both sides, nearest to even money."""
    lines = {}
    for (i, m, l, s), b in rows.items():
        if (i, m) == (pid, market):
            lines.setdefault(l, {}).setdefault(s, {}).update(b)
    two = {l: len(set(v.get("over", {})) & set(v.get("under", {}))) for l, v in lines.items() if "over" in v and "under" in v}
    if not two:
        return None
    dist = lambda l: abs(np.mean([_be(a) for a in lines[l]["over"].values()]) - np.mean([_be(a) for a in lines[l]["under"].values()]))
    return min(two, key=lambda l: (-two[l], dist(l)))


def _be(a):
    return abs(a) / (abs(a) + 100) if a < 0 else 100 / (a + 100)


def requirements(c, up):
    rows, unknown = price_rows(c)
    fc = M.Forecaster(c.hist, c.season, c.week, c.valid["applied"])
    out = []
    for t in c.teams:
        d, x = c.opp[t], c.live["teams"][t]
        for pid, p in x["players"].items():
            q = p["rates"]
            for m in M.markets_of(p):
                ml = main_line(rows, pid, m)
                bars = sorted({l for (i, k, l, _) in rows if (i, k) == (pid, m)})
                own = ml if ml is not None else _r(np.median(p[m]), 0) + .5
                if ml is None and p[m].mean() < {"targets": 2.5, "carries": 4, "receptions": 1.7}.get(m, 15):
                    continue
                pool = POOL[m]
                vol = x["pass_att"] if pool == "pass_att" else p["carries"] + (p["targets"] if m == "rush_rec_yds" else 0) if pool == "carries" else p["targets"]
                per = {"targets": 1, "carries": 1, "pass_att": 1, "receptions": q.get("catch"), "rec_yds": q.get("catch", 0) * q.get("ypr", 0), "rush_yds": q.get("ypc"), "rush_rec_yds": q.get("ypc"),
                       "pass_yds": x["pass_yds"].mean() / x["pass_att"].mean()}[m] or .01
                chain = []
                for b in sorted({own, *bars}):
                    need = b / per
                    chain.append({"line": b, "is_main": b == ml, "volume_needed": _r(need, 1), "chance_of_that_volume": _r(np.mean(vol >= need)), "efficiency_needed": _r(b / max(vol.mean(), .5), 2),
                                  "efficiency_vs_usual": _r(b / max(vol.mean(), .5) / per, 2), "realistic": bool(need <= np.quantile(vol, .9))})
                h = c.hist.players[(c.hist.players.player_id == pid) & (c.hist.players.season == c.season) & (c.hist.players.week < c.week)]
                out.append({"player_id": pid, "player": _nm(c, pid), "team": t, "opponent": d, "position": p["pos"], "market": m, "main_line": ml, "opportunity_pool": pool, "projected_volume": quant(vol), "usual_efficiency": _r(per, 2),
                            "team_opportunity": {"targets": _r(x["targets"].mean(), 1), "carries": _r(x["carries"].mean(), 1)}, "thresholds": chain, "his_games_over_main_line": f"{int((h[m] > own).sum())} of {len(h)}" if m in h else None})
    priced = sum(r["main_line"] is not None for r in out)
    miss = [] if priced else ["no approved-book player prices at the cutoff"]
    return {"players": out, "unmatched_names": unknown, "priced_player_markets": priced, "touchdowns": {t: {"expected_red_zone_trips": up["situational_football"]["offenses"][t]["red_zone"]["expected_trips"], "usage": up["situational_football"]["offenses"][t]["red_zone"]["usage"][:6],
            "note": "touchdown chances are not calibrated; shown as usage only"} for t in c.teams}}, miss, [], ["route counts needed for each threshold"], {"prices": (c.prices or {}).get("retrieved_utc")} | c.timestamps()


def counterevidence(c, up):
    out = []
    fail = [x for x in up["historical_recall"]["lessons"] if x["failed_its_unseen_test"]]
    newco = {t: up["coaching_decisions"]["teams"][t]["new_coach"] for t in c.teams}
    opp = {p["player_id"]: p for t in c.teams for p in up["opportunity"]["teams"][t]["players"]}
    brk = {b["player_id"]: b for b in up["breakout_environment"]["candidates"]}
    for r in up["production_requirements"]["players"]:
        line = r["main_line"]
        if line is None:
            continue
        o = opp[r["player_id"]]
        th = next(x for x in r["thresholds"] if x["is_main"])
        vol = o["carries"]["mean"] if r["opportunity_pool"] == "carries" else r["projected_volume"]["mean"]
        comp = c.f.comps(r["position"], r["market"], vol, r["opponent"], line)
        flags = []
        if comp["hit_rate"] is not None and comp["hit_rate"] < .4:
            flags.append(f"similar players cleared this line in only {comp['hit_rate']:.0%} of {comp['games']} games")
        if not th["realistic"]:
            flags.append("needs more volume than his 90th-percentile game")
        if (th["efficiency_vs_usual"] or 0) > 1.15:
            flags.append("needs clearly better efficiency than usual at his projected volume")
        if (o["script_dependency"] or 0) > .35:
            flags.append("workload changes a lot with the score")
        if o["games_used"] < 4:
            flags.append(f"only {o['games_used']} recent games with this team")
        if newco[r["team"]]:
            flags.append("first-year head coach here, so older team habits may not hold")
        if o["injury_status"]:
            flags.append(f"injury status: {o['injury_status']}")
        b = brk.get(r["player_id"])
        if b and b["mechanisms"] and b["required_opportunity"] > 1.4 * b["usual_opportunity"]:
            flags.append("the breakout case needs far more volume than he usually gets")
        out.append({"player_id": r["player_id"], "player": r["player"], "market": r["market"], "line": line, "comparables": comp, "challenges": flags, "resolution": "preserved as uncertainty" if flags else "no strong contradiction found"})
    return {"players": out, "unreliable_lessons": [{"lesson_id": x["lesson_id"], "signal": x["signal"], "why": "made predictions worse on unseen games"} for x in fail][:20], "unreliable_lesson_count": len(fail),
            "weather_claims_not_supported": up["environment"]["hypotheses_now"], "script_risk": {k: up["game_randomness_intelligence"]["observed_rates"][k] for k in ("favorite_lost_outright", "lead_back_under_60pct_of_usual_carries", "lead_receiver_under_60pct_of_usual_targets")},
            "unproven_effects": [k for k, v in c.valid["components"].items() if v != "VALIDATED"]}, [], [], ["earlier wrong script and opportunity assumptions were not stored per game before this pipeline"], c.timestamps("pbp")


REGISTRY = ((S.RECALL, recall), (S.PERSONNEL, personnel), (S.WEATHER, environment), (S.DEFENSE, positional_defense), (S.TACTICAL, tactical), (S.RUSHING, rushing), (S.SITUATIONAL, situational),
            (S.BREAKOUT, breakout), (S.SCRIPT, script), (S.COACHING, coaching), (S.OPPORTUNITY, opportunity), (S.RANDOMNESS, randomness), (S.REQUIREMENTS, requirements), (S.COUNTEREVIDENCE, counterevidence))
assert tuple(s for s, _ in REGISTRY) == tuple(S)


def run(ctx, rec):
    """Every stage, in order. Each sees only the outputs already recorded."""
    base = ctx.inputs()
    for stage, fn in REGISTRY[len(rec.receipts):]:
        up = dict(rec.out)
        data, miss, crit, gone, src = fn(ctx, up)
        rec.record(stage, data, inputs={"frozen": base, "upstream": [r.output_hash for r in rec.receipts]}, missing=miss, critical=crit, unavailable=gone, sources={k: v for k, v in src.items() if v}, model=M.VERSION)
    return rec

"""End-to-end validation of the 2-legs-per-game correlated pod architecture on real repo data.

Research only. Not validated. Not betting advice. projection_ready = False.

Reads (read-only):
  * research/slip_practice/week14_2026-12-13/prices.json.gz  (Week 14 Sunday price snapshot)
  * pregame/direct_lines/2026_15_*.json and pregame/packets/2026_15_*/packet.json (Week 15 lines)
  * data/historical/nflverse/roster_weekly_2026_*.parquet (player -> team), depth_charts_2026.parquet (QB/RB/WR roles)
  * data/odds_history/clean/quotes_props.csv.gz (saved pregame prop quotes, 2026 weeks 3-14)
  * data/historical/nflverse/pbp_2025.parquet, pbp_2026_w1_14_*.parquet (outcomes)

No network calls, no Odds API calls. Approved books only: FanDuel, DraftKings, Pinnacle, BetMGM.

IMPORTANT PRICE LIMITATION: the repo holds NO sportsbook same-game-parlay (SGP) prices. Every pod in this
validation is priced at the product of its two straight-leg decimal prices (a PROXY, labeled
PROXY_STRAIGHT_PRODUCT_NOT_SGP_QUOTE), so the correlation-tax ratio is 1.0 by construction and pod EV
equals joint-probability EV at the straight-price product. Real SGP prices would usually be lower.

Marginal probabilities are the approved-book no-vig (multiplicative) probabilities of each straight leg,
i.e. market-implied, NOT model projections.
"""
from __future__ import annotations

import glob
import gzip
import json
import math
import re
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from betmath.odds import american_to_decimal, devig_multiplicative, implied_prob
from slips.pod_pricer import PodLeg, build_candidate_pods, SGPQuote
from slips.slip_assembler import assemble_slips, validate_slip_structure

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "validation"
APPROVED = {"fanduel": "FanDuel", "draftkings": "DraftKings", "pinnacle": "Pinnacle", "betmgm": "BetMGM"}
BOOK_PREF = ["FanDuel", "DraftKings", "BetMGM", "Pinnacle"]
PROXY = "PROXY_STRAIGHT_PRODUCT_NOT_SGP_QUOTE"
DISCLAIMER = "Research only. Not validated. Not betting advice."


def norm_name(s: str) -> str:
    s = str(s).lower()
    s = re.sub(r"[.'\-]", "", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


# ----------------------------------------------------------------- reference data
def load_rosters() -> pd.DataFrame:
    files = sorted(glob.glob(str(ROOT / "data/historical/nflverse/roster_weekly_2026_pulled_*.parquet")))
    r = pd.read_parquet(files[-1])
    r = r.dropna(subset=["full_name"]).copy()
    r["nname"] = r["full_name"].map(norm_name)
    return r


def team_lookup(rosters: pd.DataFrame, week: int, teams: set[str]):
    sub = rosters[(rosters.week <= week) & (rosters.team.isin(teams))]
    m: dict[str, set] = defaultdict(set)
    pos: dict[tuple[str, str], str] = {}
    gid: dict[tuple[str, str], str] = {}
    sub = sub.sort_values("week")
    for nn, team, position, gsis in zip(sub.nname.tolist(), sub.team.tolist(), sub.position.tolist(), sub.gsis_id.tolist()):
        m[nn].add(team)
        pos[(nn, team)] = position
        gid[(nn, team)] = gsis
    return m, pos, gid


def depth_roles() -> pd.DataFrame:
    d = pd.read_parquet(ROOT / "data/historical/nflverse/depth_charts_2026.parquet")
    d = d.dropna(subset=["player_name"]).copy()
    d["nname"] = d["player_name"].map(norm_name)
    return d


# ----------------------------------------------------------------- quote loading
def _pair_novig(over_odds, under_odds):
    if over_odds is None or under_odds is None:
        return None
    return devig_multiplicative([implied_prob(over_odds), implied_prob(under_odds)])[0]


def load_week14() -> tuple[list[dict], dict]:
    d = json.load(gzip.open(ROOT / "research/slip_practice/week14_2026-12-13/prices.json.gz"))
    rows = []
    for q in d["quotes"]:
        if q["book"] not in APPROVED or q.get("alternate"):
            continue
        rows.append({
            "game_id": q["game_id"], "book": APPROVED[q["book"]], "market": q["market"],
            "player": q["player_name"], "side": q["side"], "line": q["line"], "american": q["american_odds"],
        })
    meta = {"source": "research/slip_practice/week14_2026-12-13/prices.json.gz", "captured_at_utc": d["captured_at_utc"],
            "games": d["games"]}
    return rows, meta


def load_week15() -> tuple[list[dict], dict]:
    rows, retrieved = [], {}
    for f in sorted(glob.glob(str(ROOT / "pregame/direct_lines/2026_15_*.json"))):
        j = json.load(open(f))
        retrieved[j["game_id"]] = j["retrieved_utc"]
        for r in j["rows"]:
            if r["book"] not in APPROVED:
                continue
            if r["market"] not in {"receiving_yards", "receptions", "rushing_yards"}:
                continue
            rows.append({"game_id": j["game_id"], "book": APPROVED[r["book"]], "market": r["market"],
                         "player": r["player"], "side": r["side"], "line": r["line"], "american": r["american"]})
    # game lines from packets (approved books only)
    for f in sorted(glob.glob(str(ROOT / "pregame/packets/2026_15_*/packet.json"))):
        p = json.load(open(f))
        gid = p["game"]["game_id"]
        home, away = p["game"]["home"], p["game"]["away"]
        mk = p["books"].get("markets", {})
        sp = mk.get("spread")
        if sp:
            ref = sp["sides"][0]
            other = sp["sides"][1]
            for b, v in sp["books"].items():
                if b not in APPROVED or v.get("line") is None:
                    continue
                line_ref = float(v["line"])
                for team, line in ((ref, line_ref), (other, -line_ref)):
                    price = v["prices"].get(team)
                    if price is None:
                        continue
                    rows.append({"game_id": gid, "book": APPROVED[b], "market": "spread", "player": None,
                                 "side": team, "line": line, "american": price, "home": home, "away": away})
        for mkt in ("total", "moneyline"):
            mm = mk.get(mkt)
            if not mm:
                continue
            for b, v in mm["books"].items():
                if b not in APPROVED:
                    continue
                for side, price in v["prices"].items():
                    if price is None:
                        continue
                    rows.append({"game_id": gid, "book": APPROVED[b], "market": mkt, "player": None,
                                 "side": side, "line": v.get("line"), "american": price, "home": home, "away": away})
    return rows, {"source": "pregame/direct_lines/2026_15_*.json (props) + pregame/packets/2026_15_*/packet.json (game lines)",
                  "retrieved_utc": retrieved}


# ----------------------------------------------------------------- leg construction
def build_legs(rows: list[dict], week: int, rosters: pd.DataFrame, depth: pd.DataFrame):
    games = sorted({r["game_id"] for r in rows})
    legs: list[PodLeg] = []
    notes = defaultdict(int)
    unapproved_seen = 0
    for gid in games:
        parts = gid.split("_"); away, home = parts[-2], parts[-1]
        teams = {away, home}
        tmap, pos, _ = team_lookup(rosters, week, teams)
        g = [r for r in rows if r["game_id"] == gid]

        # player props: overs only, best approved-book price at the modal line
        props = defaultdict(list)
        for r in g:
            if r["market"] in {"receiving_yards", "receptions", "rushing_yards"} and r["player"]:
                props[(r["market"], r["player"])].append(r)
        cand = []
        for (mkt, player), rs in props.items():
            overs = [r for r in rs if str(r["side"]).lower() == "over"]
            if not overs:
                continue
            line = pd.Series([r["line"] for r in overs]).mode().iloc[0]
            overs = [r for r in overs if r["line"] == line]
            best = max(overs, key=lambda r: american_to_decimal(r["american"]))
            unders = [r for r in rs if str(r["side"]).lower() == "under" and r["line"] == line and r["book"] == best["book"]]
            p = _pair_novig(best["american"], unders[0]["american"] if unders else None)
            if p is None:
                notes["prop_without_under_side_skipped"] += 1
                continue
            nn = norm_name(player)
            tset = tmap.get(nn, set()) & teams
            if len(tset) != 1:
                notes["player_team_unresolved_skipped"] += 1
                continue
            team = next(iter(tset))
            cand.append((mkt, player, team, line, best, p, pos.get((nn, team), "")))

        # roles
        role = {}
        for mkt, player, team, line, best, p, position in cand:
            nn = norm_name(player)
            if mkt == "rushing_yards" and position == "RB":
                role[(mkt, player)] = "RB"
            elif mkt in {"receptions", "receiving_yards"}:
                role[(mkt, player)] = position or ""
        for team in teams:
            rbs = sorted([c for c in cand if c[2] == team and c[0] == "rushing_yards" and role.get((c[0], c[1])) == "RB"],
                         key=lambda c: -c[3])
            for i, c in enumerate(rbs):
                role[(c[0], c[1])] = "RB1" if i == 0 else "RB2"
            wrs = sorted([c for c in cand if c[2] == team and c[0] == "receptions" and c[6] in {"WR", "TE"}],
                         key=lambda c: -c[3])
            for i, c in enumerate(wrs):
                role[(c[0], c[1])] = f"WR{i+1}" if c[6] == "WR" else "TE1"

        for mkt, player, team, line, best, p, position in cand:
            legs.append(PodLeg(gid, mkt, player, team, "over", float(line), best["book"], float(best["american"]),
                               role=role.get((mkt, player), ""), marginal_prob=float(p)))

        # game lines
        def best_game(mkt, side_pred):
            rs = [r for r in g if r["market"] == mkt and side_pred(r)]
            if not rs:
                return None
            return max(rs, key=lambda r: (american_to_decimal(r["american"]), -BOOK_PREF.index(r["book"])))

        for team in (home, away):
            b = best_game("spread", lambda r, team=team: r["side"] == team)
            if b is None:
                continue
            opp = away if team == home else home
            o = best_game("spread", lambda r, opp=opp: r["side"] == opp and r["book"] == b["book"])
            p = _pair_novig(b["american"], o["american"] if o else None) or implied_prob(b["american"])
            legs.append(PodLeg(gid, "spread", f"{team} {float(b['line']):+g}", team, "home" if team == home else "away",
                               float(b["line"]), b["book"], float(b["american"]), role="GAME", is_game_market=True,
                               marginal_prob=float(p)))
            bm = best_game("moneyline", lambda r, team=team: r["side"] == team)
            if bm is not None:
                om = best_game("moneyline", lambda r, opp=opp: r["side"] == opp and r["book"] == bm["book"])
                pm = _pair_novig(bm["american"], om["american"] if om else None) or implied_prob(bm["american"])
                legs.append(PodLeg(gid, "moneyline", f"{team} ML", team, "home" if team == home else "away", 0.0,
                                   bm["book"], float(bm["american"]), role="GAME", is_game_market=True,
                                   marginal_prob=float(pm)))
        for side in ("Over", "Under"):
            bt = best_game("total", lambda r, side=side: str(r["side"]).lower() == side.lower())
            if bt is None:
                continue
            ot = best_game("total", lambda r, side=side: str(r["side"]).lower() != side.lower() and r["book"] == bt["book"])
            pt = _pair_novig(bt["american"], ot["american"] if ot else None) or implied_prob(bt["american"])
            legs.append(PodLeg(gid, "total", f"{away}@{home} Total", "GAME", side.lower(), float(bt["line"]), bt["book"],
                               float(bt["american"]), role="GAME", is_game_market=True, marginal_prob=float(pt)))
    return legs, dict(notes)


def proxy_lookup_factory(legs):
    dec = {l.label: l.decimal_odds for l in legs}

    def lookup(a: PodLeg, b: PodLeg):
        return SGPQuote(decimal_to_american_safe(a.decimal_odds * b.decimal_odds), a.book)
    return lookup


def decimal_to_american_safe(d: float) -> float:
    from betmath.odds import decimal_to_american
    return decimal_to_american(d)


# ----------------------------------------------------------------- reporting helpers
def pod_row(p) -> dict:
    return {
        "game_id": p.game_id, "archetype": p.archetype,
        "leg_a": p.legs[0].label, "leg_b": p.legs[1].label,
        "marginal_a": round(p.marginals[0], 4), "marginal_b": round(p.marginals[1], 4),
        "p_joint": round(p.p_joint, 4), "p_independent": round(p.p_independent, 4),
        "boost": round(p.correlation_boost, 4),
        "lift": round(p.lift_joint_over_independent, 3) if p.lift_joint_over_independent else None,
        "rho_prior": p.rho_used, "price_basis": PROXY, "price_american": round(p.sgp_american_odds),
        "corr_tax_ratio": round(p.correlation_tax_ratio, 3),
        "ev_joint": round(p.ev_per_dollar_joint, 4), "ev_independent": round(p.ev_per_dollar_independent, 4),
        "estimate_label": p.estimate_label,
    }


def slip_row(s) -> dict:
    return {
        "target_legs": s.target_legs, "structure": s.structure_code, "games": " ; ".join(s.games),
        "pods": " ; ".join(f"{p.game_id}:{p.archetype}[" + " + ".join(l.selection + " " + l.market + " " + l.side for l in p.legs) + "]" for p in s.pods),
        "extra_legs": " ; ".join(l.label for l in s.extra_legs),
        "price_basis": PROXY, "slip_american": round(s.slip_american_odds), "slip_decimal": round(s.slip_decimal_odds, 3),
        "p_slip_joint": round(s.p_slip_joint, 5), "p_slip_independent": round(s.p_slip_independent, 5),
        "boost": round(s.slip_correlation_boost, 5),
        "lift": round(s.slip_lift_joint_over_independent, 3) if s.slip_lift_joint_over_independent else None,
        "ev_joint": round(s.ev_per_dollar_joint, 4), "ev_independent": round(s.ev_per_dollar_independent, 4),
        "estimate_label": s.estimate_label, "five_leg_plus_one_note": s.five_leg_plus_one_note,
    }


def run_slate(name: str, rows: list[dict], week: int, rosters, depth) -> dict:
    legs, notes = build_legs(rows, week, rosters, depth)
    valid, rejected = build_candidate_pods(legs, proxy_lookup_factory(legs), n_trials=2_000, seed=20261221)
    # Bound combinatorics: keep only the single top-EV pod per game and at most 2 standalone/game-line extras per game.
    per_game: dict[str, list] = defaultdict(list)
    for pod in valid:
        per_game[pod.game_id].append(pod)
    valid_for_assembly = [max(per_game[gid], key=lambda p: p.ev_per_dollar_joint) for gid in sorted(per_game)]
    by_g: dict[str, list] = defaultdict(list)
    for l in legs:
        if l.is_player_prop and l.side == "over":
            by_g[l.game_id].append(l)
    standalones = [l for gid in sorted(by_g) for l in sorted(by_g[gid], key=lambda l: -(l.marginal_prob or 0))[:2]]
    gl_by_g: dict[str, list] = defaultdict(list)
    for l in legs:
        if l.is_game_market and l.market in {"spread", "moneyline", "total"} and not (l.market == "total" and l.side == "under"):
            gl_by_g[l.game_id].append(l)
    game_lines = [l for gid in sorted(gl_by_g) for l in sorted(gl_by_g[gid], key=lambda l: -(l.marginal_prob or 0))[:2]]
    slips = {
        5: assemble_slips(valid_for_assembly, standalone_legs=standalones, target_legs=5, top_n=5, five_leg_plus_one="player_prop"),
        6: assemble_slips(valid_for_assembly, target_legs=6, top_n=5),
        7: assemble_slips(valid_for_assembly, standalone_legs=game_lines, target_legs=7, top_n=5),
        8: assemble_slips(valid_for_assembly, standalone_legs=game_lines, target_legs=8, top_n=5),
    }
    rej_reasons = defaultdict(int)
    for r in rejected:
        for reason in r["reasons"]:
            rej_reasons[reason.split(" ")[0]] += 1
    return {
        "slate": name, "n_legs": len(legs), "n_games": len({l.game_id for l in legs}),
        "leg_build_notes": notes, "valid_pods": valid, "rejected": rejected,
        "rejected_reason_counts": dict(sorted(rej_reasons.items(), key=lambda kv: -kv[1])),
        "slips": slips,
    }

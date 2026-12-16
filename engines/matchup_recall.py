"""Mandatory pregame recall: before a game, pull back everything the loop learned about both sides.

For each side of each upcoming game this recalls, with no one asking:
- the opposing defense's role card (what it allows to WR1/WR2/WR3/TE/RB vs the players' own norms,
  the top-2-vs-everyone-else split, its leak flags, counterexamples, one-opponent caveats);
- the offense's CURRENT pregame role holders, so a lesson transfers by role, not by name;
- who the offense leans on in the fourth quarter (by score state) and near the goal line, its TD scorers;
- what the defense gives up late and in the end zone;
- quarterback continuity (usual starter or not) from the play-by-play;
- research intake notes for these teams (e.g. the Saints research from PR 291) with their status.

Fails closed: a card built from games at or after this week is refused (leakage), and a missing card
makes the receipt RECALL_FAILED with a non-zero exit, so a protected run cannot silently skip memory.
Recall only: it changes no projection or weight.

    python -m engines.matchup_recall --week 15                      # every week-15 game
    python -m engines.matchup_recall --week 15 --games 2026_15_NO_TB
"""
from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from engines import defense_role_memory as DRM
from engines import usage_reliance as UR

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research" / "pregame_recall"
INTAKE = ROOT / "research" / "learning_memory" / "research_intake"


def _sched(season):
    f = sorted(glob.glob(str(ROOT / "data/historical/nflverse" / f"games_{season}_pulled_*.csv")))[-1]
    return [r for r in csv.DictReader(open(f, newline="")) if r["season"] == str(season)]


def _timestamp(value):
    """Parse an aware timestamp. Missing or naive timestamps cannot prove availability."""
    try:
        parsed = value if isinstance(value, datetime) else datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            return None
        return parsed.astimezone(timezone.utc)
    except (AttributeError, TypeError, ValueError):
        return None


def kickoff_from_schedule(row):
    """nflverse gameday and gametime are Eastern local schedule values."""
    if not row:
        raise ValueError("game missing from schedule")
    try:
        local = datetime.fromisoformat(f"{row['gameday']}T{row['gametime']}")
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("schedule kickoff unavailable") from exc
    if local.tzinfo is not None:
        raise ValueError("schedule kickoff must be Eastern local time")
    return local.replace(tzinfo=ZoneInfo("America/New_York")).astimezone(timezone.utc)


def intake_notes(teams, as_of_ts=None):
    """Recall only notes whose recorded availability and source cutoffs precede the cutoff."""
    cutoff = _timestamp(as_of_ts)
    if cutoff is None:
        return []
    notes = []
    availability_keys = ("available_at", "created_at_utc", "reconciled_at")
    time_keys = availability_keys + ("updated_at_utc", "source_cutoff_utc")
    for f in sorted(INTAKE.glob("*.json")):
        d = json.loads(f.read_text())
        for n in d.get("notes", []):
            if not set(n.get("teams", [])) & set(teams):
                continue
            if not any(obj.get(k) for obj in (d, n) for k in availability_keys):
                continue
            stamps = [_timestamp(obj[k]) for obj in (d, n) for k in time_keys if obj.get(k)]
            if not stamps or any(t is None or t >= cutoff for t in stamps):
                continue
            notes.append({**n, "source_file": str(f.relative_to(ROOT))})
    return notes


def qb_continuity(pbp, team, week):
    prior = pbp[(pbp.posteam == team) & (pbp.week < week) & (pbp.qb_dropback == 1)]
    starters = prior.groupby(["week"]).passer_player_name.agg(lambda s: s.value_counts().index[0] if len(s.dropna()) else None).dropna()
    last3 = starters.tail(3).tolist()
    return {"recent_starters": last3, "changed_in_last_3": len(set(last3)) > 1,
            "note": "starter for this week comes from inactives / the pregame packet; this is the recent history"}


def recall_game(gid, season, week, cards, roles, rel, pbp, as_of_ts=None):
    _s, _w, away, home = gid.split("_")
    sides = []
    for off, de in ((away, home), (home, away)):
        rc = DRM.recall_matchup(cards, roles, off, de, week)
        sp = cards["cards"][de]["share_split"]
        sides.append({
            "offense": off, "defense": de,
            "defense_role_recall": rc,
            "defense_top2_vs_rest": {k: sp[k] for k in ("games_share_shifted_to_rest", "games_top2_squeezed_40", "share_shift_pattern", "of")},
            "offense_role_holders": roles[(roles.team == off) & (roles.week == week)][["role", "name", "prior_target_share", "prior_rec_avg", "prior_rush_avg", "new", "roster_week"]].head(10).to_dict("records"),
            "offense_reliance": {"q4_targets": rel["teams"][off]["last5"]["q4_targets"], "q4_carries": rel["teams"][off]["last5"]["q4_carries"],
                                 "q4_by_score_state": rel["teams"][off]["season"]["q4_by_score_state"],
                                 "red_zone_targets": rel["teams"][off]["season"]["red_zone_targets"], "red_zone_carries": rel["teams"][off]["season"]["red_zone_carries"],
                                 "touchdowns": rel["teams"][off]["season"]["touchdowns"]},
            "defense_late_and_end_zone": rel["defenses"][de],
            "qb_continuity": qb_continuity(pbp, off, week),
        })
    notes = intake_notes([away, home], as_of_ts)
    return {"game_id": gid, "week": week, "sides": sides, "research_intake": notes}


def memory_snapshot_id(*paths):
    h = hashlib.sha256()
    for p in paths:
        h.update(Path(p).read_bytes())
    return h.hexdigest()[:16]


def to_md(r):
    L = [f"# Pregame recall: {r['game_id']}", "", f"Recall receipt {r['receipt']['memory_snapshot_id']} at {r['receipt']['recalled_at']}. Recall only, no weight.", ""]
    for s in r["sides"]:
        rc = s["defense_role_recall"]
        L.append(f"## {s['offense']} offense vs {s['defense']} defense")
        sp = s["defense_top2_vs_rest"]
        L.append(f"- {s['defense']} pushed receiving share away from the top-2 WRs in {sp['games_share_shifted_to_rest']}/{sp['of']} recent games and held the top 2 40+ yds under norm in {sp['games_top2_squeezed_40']}/{sp['of']} (pattern={sp['share_shift_pattern']}).")
        if sp["share_shift_pattern"]:
            hold = [h for h in s["offense_role_holders"] if h["role"] in ("TE1", "TE2", "RB1", "WR3")]
            L.append(f"- So check {s['offense']}'s non-top-2 options this week (role by prior target share, not name): "
                     + "; ".join(f"{h['role']} {h['name']} (share {h['prior_target_share']:.0%}, rec avg {h['prior_rec_avg']})" for h in hold))
        for x in rc["recalled"]:
            L.append(f"- APPLIES: {s['defense']} leaks to {x['role']} ({x['games_over_norm']} over own norm, mean {x['mean_vs_norm']:+}). This week's {x['role']}: {x['this_week_player']} (own avg {x['this_week_prior_rec_avg']}). Counterexamples: {'; '.join(x['counterexamples']) or 'none'}")
        for x in rc["rejected"]:
            L.append(f"- NOT APPLIED: {x['role']} leak ({x['mean_vs_norm']:+}) because {x['reject_reason']}")
        rb = rc["rb_room_last5"]
        L.append(f"- {s['defense']} RB room allowed last 5: {rb['rush_yards_pg']} rush + {rb['rec_yards_pg']} rec = {rb['combined_pg']} per game")
        rel = s["offense_reliance"]
        L.append("- " + s["offense"] + " Q4 targets (last 5, incl. incompletions): " + "; ".join(f"{t['player']} {t['n']} ({t['share']:.0%})" for t in rel["q4_targets"]))
        L.append("- " + s["offense"] + " TD scorers: " + "; ".join(f"{t['player']} {t['tds']} in {t['games_with_td']} g, {t['multi_td_games']} multi" for t in rel["touchdowns"][:4]))
        d = s["defense_late_and_end_zone"]
        L.append(f"- {s['defense']} allowed {d['tds_allowed']} TDs ({d['rush_tds']} rush, {d['rec_tds']} rec) in weeks {d['weeks']}; multi-TD players: {', '.join(d['multi_td_players']) or 'none'}")
        q = s["qb_continuity"]
        L.append(f"- {s['offense']} recent starters: {q['recent_starters']} (changed: {q['changed_in_last_3']})")
        L.append("")
    if r["research_intake"]:
        L.append("## Research intake recalled")
        for n in r["research_intake"]:
            L.append(f"- [{n['status']}] {n['claim']} | verified: {n.get('verified_finding', 'pending')} | caveats: {n.get('caveats', '')}")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--games", nargs="*")
    a = ap.parse_args(argv)
    from postgame_review.pbp_log import load_season
    pbp = load_season(a.season, columns=sorted(set(DRM.PBP_COLS + UR.COLS + ["qb_dropback", "passer_player_name"])))
    pbp = pbp[pbp.week < a.week]
    schedule = _sched(a.season)
    by_id = {row["game_id"]: row for row in schedule}
    games = a.games or [r["game_id"] for r in schedule if r["week"] == str(a.week) and r.get("game_type", "REG") == "REG"]
    upcoming = [(t, a.week) for g in games for t in g.split("_")[2:]]
    cards, roles, _lines = DRM.build(a.season, a.week - 1, pbp=pbp, upcoming=upcoming)
    rel = UR.build(a.season, a.week - 1, pbp=pbp)
    od = OUT / f"{a.season}_wk{a.week:02d}"
    od.mkdir(parents=True, exist_ok=True)
    base_snap = hashlib.sha256(json.dumps([cards, rel], sort_keys=True, default=str).encode()).hexdigest()
    failed = 0
    for gid in games:
        kickoff = cutoff = None
        try:
            kickoff = kickoff_from_schedule(by_id.get(gid))
            cutoff = min(datetime.now(timezone.utc), kickoff)
            r = recall_game(gid, a.season, a.week, cards, roles, rel, pbp, cutoff)
            status = "RECALLED"
        except Exception as e:  # noqa: BLE001 - fail closed with the reason on the receipt
            r, status = {"game_id": gid, "sides": [], "research_intake": [], "error": f"{type(e).__name__}: {e}"}, "RECALL_FAILED"
            failed += 1
        r["receipt"] = {"status": status, "recalled_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "memory_snapshot_id": hashlib.sha256(json.dumps([base_snap, r["research_intake"]], sort_keys=True, default=str).encode()).hexdigest()[:16],
                        "kickoff_utc": kickoff.isoformat() if kickoff else None,
                        "intake_cutoff_utc": cutoff.isoformat() if cutoff else None, "cards_as_of_week": cards["as_of_week"], "reliance_as_of_week": rel["as_of_week"],
                        "evidence_cutoff": f"games before week {a.week}", "lessons_recalled": sum(len(s["defense_role_recall"]["recalled"]) for s in r["sides"]),
                        "lessons_rejected": sum(len(s["defense_role_recall"]["rejected"]) for s in r["sides"]),
                        "intake_notes": len(r["research_intake"]), "numeric_adjustments_applied": 0}
        (od / f"{gid}.json").write_text(json.dumps(r, indent=1, default=str) + "\n")
        if status == "RECALLED":
            (od / f"{gid}.md").write_text(to_md(r))
        print(f"{gid}: {status} ({r['receipt']['lessons_recalled']} applied, {r['receipt']['lessons_rejected']} rejected, {r['receipt']['intake_notes']} intake notes)")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

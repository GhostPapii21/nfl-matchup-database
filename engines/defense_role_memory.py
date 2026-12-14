"""Defensive role cards: what each defense allows to the offense's PREGAME roles.

Rico's Saints read (12-13): New Orleans keeps giving production to the third receiving
option because it is focused on the top two receivers. This module tests that kind of
read for all 32 defenses, every week, and keeps it in memory so it is recalled before the
next game against that defense without anyone asking.

Role is set BEFORE the game, never from the box score of the game itself:
- WR1/WR2/WR3 and TE1/TE2 = rank by season-to-date target share in the team's games
  before this week, among players on the weekly roster as active (ACT) for this week.
- RB1/RB2 = rank by season-to-date carries + targets the same way.
nflverse's 2026 depth chart file holds one snapshot (Oct 9), so it cannot give a weekly
depth-chart WR3. Prior-share rank is the closest pregame role we can prove. A player with
no prior game ranks after everyone with history (he is labeled `new`).

Opponent adjustment: every role line also carries the player's own pregame average, so
"WR3 got 60 yards" becomes "WR3 got 60 against his own 31 average" (+29 over his norm).
A defense is flagged as leaking to a role only when recent games beat the players' own
averages often enough (LEAK_MIN_GAMES of the last LEAK_WINDOW, mean >= LEAK_MIN_YARDS).
Every flag carries its counterexamples, the share of yards from the single longest play,
and how much one opponent contributed. Recall only: nothing here changes a projection.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
NV = ROOT / "data" / "historical" / "nflverse"
OUT = ROOT / "research" / "defense_role_cards"
ROLES = ("WR1", "WR2", "WR3", "TE1", "TE2", "RB1", "RB2")
RECEIVING_GROUPS = {"WR": ("WR1", "WR2", "WR3"), "TE": ("TE1", "TE2"), "RB": ("RB1", "RB2")}
LEAK_WINDOW = 5
LEAK_MIN_GAMES = 4
LEAK_MIN_YARDS = 12.0
EXPLOSIVE_REC = 20
EXPLOSIVE_RUSH = 15
PBP_COLS = [
    "game_id", "week", "posteam", "defteam", "play_type", "receiver_player_id", "receiver_player_name",
    "rusher_player_id", "rusher_player_name", "complete_pass", "receiving_yards", "rushing_yards",
    "pass_location", "air_yards", "yards_after_catch", "two_point_attempt", "touchdown", "td_player_id",
    "down", "yardline_100", "desc", "play_id",
]


def _roster(season):
    files = sorted(glob.glob(str(NV / f"roster_weekly_{season}_*pulled_*.parquet")),
                   key=lambda f: f.rsplit("pulled_", 1)[-1])  # newest pull, not alphabetical name
    if not files:
        raise FileNotFoundError(f"no weekly roster for {season} in {NV}")
    r = pd.read_parquet(files[-1], columns=["team", "position", "status", "full_name", "gsis_id", "week"])
    return r, Path(files[-1]).name


def _plays(season, pbp=None):
    if pbp is None:
        from postgame_review.pbp_log import load_season
        pbp = load_season(season, columns=PBP_COLS)
    p = pbp[pbp.play_type.isin(["pass", "run"]) & (pbp.two_point_attempt.fillna(0) == 0)].copy()
    return p


def player_games(plays):
    """One row per player per game: targets, receptions, rec yards, carries, rush yards, explosives, TDs."""
    tg = plays[plays.receiver_player_id.notna()]
    rec = tg.groupby(["game_id", "week", "posteam", "defteam", "receiver_player_id"]).agg(
        name=("receiver_player_name", "first"),
        targets=("play_id", "size"),
        receptions=("complete_pass", "sum"),
        rec_yards=("receiving_yards", lambda s: s.fillna(0).sum()),
        longest_rec=("receiving_yards", lambda s: s.fillna(0).max()),
        explosive_rec=("receiving_yards", lambda s: int((s.fillna(0) >= EXPLOSIVE_REC).sum())),
        deep_targets=("air_yards", lambda s: int((s >= 15).sum())),
        left=("pass_location", lambda s: int((s == "left").sum())),
        middle=("pass_location", lambda s: int((s == "middle").sum())),
        right=("pass_location", lambda s: int((s == "right").sum())),
        third_down_targets=("down", lambda s: int((s == 3).sum())),
        tipped=("desc", lambda s: int(s.fillna("").str.contains("tipped|deflect|batted", case=False, regex=True).sum())),
    ).reset_index().rename(columns={"receiver_player_id": "player_id"})
    ru = plays[plays.rusher_player_id.notna() & (plays.play_type == "run")]
    rush = ru.groupby(["game_id", "week", "posteam", "defteam", "rusher_player_id"]).agg(
        rname=("rusher_player_name", "first"),
        carries=("play_id", "size"),
        rush_yards=("rushing_yards", lambda s: s.fillna(0).sum()),
        longest_rush=("rushing_yards", lambda s: s.fillna(0).max()),
        explosive_rush=("rushing_yards", lambda s: int((s.fillna(0) >= EXPLOSIVE_RUSH).sum())),
    ).reset_index().rename(columns={"rusher_player_id": "player_id"})
    keys = ["game_id", "week", "posteam", "defteam", "player_id"]
    g = rec.merge(rush, on=keys, how="outer")
    g["name"] = g["name"].fillna(g.pop("rname"))
    for c in g.columns:
        if c not in keys + ["name"]:
            g[c] = g[c].fillna(0)
    tds = plays[plays.touchdown == 1].groupby(["game_id", "td_player_id"]).size().rename("tds").reset_index()
    g = g.merge(tds.rename(columns={"td_player_id": "player_id"}), on=["game_id", "player_id"], how="left")
    g["tds"] = g["tds"].fillna(0).astype(int)
    g["combined_yards"] = g.rec_yards + g.rush_yards
    return g


def pregame_roles(pg, roster, extra=()):
    """Role of every active WR/TE/RB for each team-week, from games BEFORE that week only.
    `extra` adds upcoming (team, week) pairs; if that week's roster is not posted, the latest earlier
    roster week stands in (roster_week is recorded on each row)."""
    pos = roster.drop_duplicates(["gsis_id", "week"]).set_index(["gsis_id", "week"])["position"]
    pairs = list(pg.groupby(["posteam", "week"]).size().index) + [tuple(x) for x in extra]
    out = []
    active = roster[roster.status == "ACT"]
    for team, week in pairs:
        prior = pg[(pg.posteam == team) & (pg.week < week)]
        team_targets = prior.targets.sum() or 1.0
        team_opps = (prior.targets + prior.carries).sum() or 1.0
        hist = prior.groupby("player_id").agg(targets=("targets", "sum"), carries=("carries", "sum"),
                                              rec_yards=("rec_yards", "sum"), rush_yards=("rush_yards", "sum"),
                                              games=("game_id", "nunique"), name=("name", "last"))
        rweeks = active[(active.team == team) & (active.week <= week)].week
        rweek = int(rweeks.max()) if len(rweeks) else None
        act = active[(active.team == team) & (active.week == rweek) & active.position.isin(["WR", "TE", "RB"])]
        for position, labels in RECEIVING_GROUPS.items():
            ids = act[act.position == position].gsis_id.unique()
            rows = []
            for pid in ids:
                h = hist.loc[pid] if pid in hist.index else None
                share = (h.targets / team_targets) if h is not None else 0.0
                opp = ((h.targets + h.carries) / team_opps) if h is not None else 0.0
                key = opp if position == "RB" else share
                rows.append({
                    "player_id": pid, "position": position, "rank_key": key, "has_history": h is not None and h.games > 0,
                    "prior_games": int(h.games) if h is not None else 0,
                    "prior_target_share": round(float(share), 3),
                    "prior_rec_avg": round(float(h.rec_yards / h.games), 1) if h is not None and h.games else None,
                    "prior_rush_avg": round(float(h.rush_yards / h.games), 1) if h is not None and h.games else None,
                    "name": act[act.gsis_id == pid].full_name.iloc[0],
                })
            rows.sort(key=lambda r: (not r["has_history"], -r["rank_key"]))
            for i, r in enumerate(rows):
                r["role"] = labels[i] if i < len(labels) else f"{position}{i + 1}"
                r["new"] = not r["has_history"]
                r.update(team=team, week=int(week), roster_week=rweek)
                out.append(r)
    roles = pd.DataFrame(out)
    if len(roles):
        roles["position_ok"] = [pos.get((p, w), None) for p, w in zip(roles.player_id, roles.week)]
    return roles


def role_lines(pg, roles):
    """What each defense allowed to each pregame role, game by game, with the player's own norm."""
    m = roles.merge(pg, left_on=["team", "week", "player_id"], right_on=["posteam", "week", "player_id"],
                how="left", suffixes=("", "_g"))
    games = pg.groupby(["posteam", "week"]).agg(game_id=("game_id", "first"), defteam=("defteam", "first")).reset_index()
    m = m.drop(columns=["game_id", "defteam", "posteam"], errors="ignore").merge(
        games, left_on=["team", "week"], right_on=["posteam", "week"], how="left")
    for c in ("targets", "receptions", "rec_yards", "carries", "rush_yards", "longest_rec", "longest_rush",
              "explosive_rec", "explosive_rush", "tds", "deep_targets", "left", "middle", "right",
              "third_down_targets", "tipped", "combined_yards"):
        m[c] = m[c].fillna(0)
    m["rec_vs_norm"] = (m.rec_yards - m.prior_rec_avg).round(1)
    m["combined_vs_norm"] = (m.combined_yards - (m.prior_rec_avg.fillna(0) + m.prior_rush_avg.fillna(0))).round(1)
    m["rec_yards_ex_longest"] = m.rec_yards - m.longest_rec
    m["name"] = m["name"].fillna(m.get("name_g"))
    keep = ["game_id", "week", "team", "defteam", "role", "player_id", "name", "new", "prior_games", "prior_target_share",
            "prior_rec_avg", "prior_rush_avg", "targets", "receptions", "rec_yards", "rec_vs_norm", "longest_rec",
            "rec_yards_ex_longest", "explosive_rec", "deep_targets", "left", "middle", "right", "third_down_targets",
            "tipped", "carries", "rush_yards", "longest_rush", "explosive_rush", "combined_yards", "combined_vs_norm", "tds"]
    return m[keep].sort_values(["defteam", "week", "role"]).reset_index(drop=True)


def _flag(sub, role, metric):
    """Leak flag for one defense and role over its last LEAK_WINDOW games."""
    sub = sub[sub[metric].notna()].sort_values("week")
    recent = sub.tail(LEAK_WINDOW)
    if len(recent) < LEAK_MIN_GAMES:
        return None
    over = recent[recent[metric] > 0]
    mean = float(recent[metric].mean())
    yards_col = "combined_yards" if metric == "combined_vs_norm" else "rec_yards"
    longest_col = "longest_rec" if metric == "rec_vs_norm" else None
    total = float(recent[yards_col].sum()) or 1.0
    by_opp = recent.groupby("team")[yards_col].sum().sort_values(ascending=False)
    return {
        "role": role,
        "metric": metric,
        "games": int(len(recent)),
        "games_over_norm": int(len(over)),
        "mean_vs_norm": round(mean, 1),
        "leak": bool(len(over) >= LEAK_MIN_GAMES and mean >= LEAK_MIN_YARDS),
        "weeks": [int(w) for w in recent.week],
        "evidence": [
            {"week": int(x.week), "opponent": x.team, "player": x["name"], "new_player": bool(x.new),
             "targets": int(x.targets), "receptions": int(x.receptions), "rec_yards": int(x.rec_yards),
             "rush_yards": int(x.rush_yards), "own_prior_rec_avg": x.prior_rec_avg, "vs_norm": x[metric],
             "longest": int(x.longest_rec if longest_col else max(x.longest_rec, x.longest_rush)),
             "tipped_or_deflected_noted": int(x.tipped)}
            for _, x in recent.iterrows()
        ],
        "counterexamples": [f"wk{int(x.week)} {x.team} {x['name']} {x[metric]:+.0f} vs own norm"
                            for _, x in recent[recent[metric] <= 0].iterrows()],
        "longest_play_share": round(float(recent[longest_col].sum()) / total, 2) if longest_col else None,
        "top_opponent_share": {"team": by_opp.index[0], "share": round(float(by_opp.iloc[0]) / total, 2)} if len(by_opp) else None,
    }


def _top2_split(sub):
    """Rico's 'they key on the top two receivers' read: receiving yards to WR1+WR2 versus everyone else
    (WR3+, every TE, every RB), each against the same players' own pregame averages."""
    rows = []
    for (week, team), g in sub.groupby(["week", "team"]):
        top = g[g.role.isin(["WR1", "WR2"])]
        rest = g[~g.role.isin(["WR1", "WR2"])]
        rows.append({"week": int(week), "opponent": team,
                     "top2_yards": int(top.rec_yards.sum()), "top2_vs_norm": round(float((top.rec_yards - top.prior_rec_avg.fillna(0)).sum()), 1),
                     "rest_yards": int(rest.rec_yards.sum()), "rest_vs_norm": round(float((rest.rec_yards - rest.prior_rec_avg.fillna(0)).sum()), 1),
                     "rest_top_player": (rest.sort_values("rec_yards").iloc[-1]["name"] + f" ({rest.rec_yards.max():.0f})") if len(rest) else None,
                     "rest_longest": int(rest.longest_rec.max()) if len(rest) else 0,
                     "rest_share": round(float(rest.rec_yards.sum()) / max(float(g.rec_yards.sum()), 1.0), 2),
                     "rest_usual_share": round(float(rest.prior_rec_avg.fillna(0).sum()) / max(float(g.prior_rec_avg.fillna(0).sum()), 1.0), 2)})
    recent = rows[-LEAK_WINDOW:]
    over = [r for r in recent if r["rest_vs_norm"] > 0 and r["rest_vs_norm"] > r["top2_vs_norm"]]
    shifted = [r for r in recent if r["rest_share"] - r["rest_usual_share"] >= 0.10]
    squeezed = [r for r in recent if r["top2_vs_norm"] <= -40]
    return {"rule": "rest = WR3+, all TEs and all RBs; top2 = pregame WR1+WR2; both vs the players' own averages",
            "games": recent, "games_rest_beat_top2_and_norm": len(over), "of": len(recent),
            "leak_beyond_top2": bool(len(recent) >= LEAK_MIN_GAMES and len(over) >= LEAK_MIN_GAMES),
            "games_share_shifted_to_rest": len(shifted), "games_top2_squeezed_40": len(squeezed),
            "share_shift_pattern": bool(len(recent) >= LEAK_MIN_GAMES and len(shifted) >= 3)}


def build_cards(lines, as_of_week):
    lines = lines[lines.week <= as_of_week]
    league = {}
    for role in ROLES:
        x = lines[lines.role == role]
        league[role] = {
            "rec_yards_per_game": round(float(x.rec_yards.mean()), 1) if len(x) else None,
            "targets_per_game": round(float(x.targets.mean()), 2) if len(x) else None,
            "rec_vs_norm_mean": round(float(x.rec_vs_norm.mean()), 1) if x.rec_vs_norm.notna().any() else None,
        }
    cards = {}
    for d, sub in lines.groupby("defteam"):
        card = {"defense": d, "as_of_week": int(as_of_week), "games": int(sub.game_id.nunique()), "windows": {}, "flags": []}
        weeks = sorted(sub.week.unique())
        for label, n in (("last5", 5), ("last10", 10), ("season", None)):
            wk = weeks if n is None else weeks[-n:]
            w = sub[sub.week.isin(wk)]
            card["windows"][label] = {
                role: {
                    "games": int(w[w.role == role].game_id.nunique()),
                    "targets_pg": round(float(w[w.role == role].targets.mean()), 2) if (w.role == role).any() else None,
                    "rec_yards_pg": round(float(w[w.role == role].rec_yards.mean()), 1) if (w.role == role).any() else None,
                    "rec_vs_norm_pg": round(float(w[w.role == role].rec_vs_norm.mean()), 1) if w[w.role == role].rec_vs_norm.notna().any() else None,
                    "explosive_rec_pg": round(float(w[w.role == role].explosive_rec.mean()), 2) if (w.role == role).any() else None,
                } for role in ROLES
            }
            rb = w[w.role.isin(["RB1", "RB2"])].groupby("game_id")[["rush_yards", "rec_yards"]].sum()
            card["windows"][label]["RB_room"] = {
                "games": int(len(rb)),
                "rush_yards_pg": round(float(rb.rush_yards.mean()), 1) if len(rb) else None,
                "rec_yards_pg": round(float(rb.rec_yards.mean()), 1) if len(rb) else None,
                "combined_pg": round(float((rb.rush_yards + rb.rec_yards).mean()), 1) if len(rb) else None,
                "note": "RB1+RB2 by pregame role only; other backs are not counted",
            }
        for role in ROLES:
            metric = "combined_vs_norm" if role.startswith("RB") else "rec_vs_norm"
            f = _flag(sub[sub.role == role], role, metric)
            if f:
                card["flags"].append(f)
        card["share_split"] = _top2_split(sub)
        tert = sub[sub.role.isin(["WR3", "TE1", "TE2"])].groupby("week").rec_vs_norm.max().tail(LEAK_WINDOW)
        card["tertiary_option"] = {
            "rule": "best of WR3/TE1/TE2 vs own norm per game (the third read, whoever it was)",
            "weeks": [int(w) for w in tert.index], "best_vs_norm": [None if pd.isna(v) else float(v) for v in tert.values],
            "games_over_norm": int((tert > 0).sum()), "leak": bool((tert > 0).sum() >= LEAK_MIN_GAMES and tert.mean() >= LEAK_MIN_YARDS),
        }
        cards[d] = card
    return {"as_of_week": int(as_of_week), "league": league, "cards": cards}


def recall_matchup(doc, roles, offense, defense, week):
    """Recall a defense's role flags against the offense's CURRENT pregame role holders (role, not name)."""
    card = doc["cards"].get(defense)
    if card is None:
        return {"defense": defense, "offense": offense, "recalled": [], "reason": "no card"}
    if card["as_of_week"] >= week:
        raise ValueError(f"card as of week {card['as_of_week']} cannot be used before week {week} kickoff")
    now = roles[(roles.team == offense) & (roles.week == week)] if roles is not None and len(roles) else pd.DataFrame()
    recalled, rejected = [], []
    for f in card["flags"]:
        holder = now[now.role == f["role"]].head(1)
        entry = {"role": f["role"], "leak": f["leak"], "mean_vs_norm": f["mean_vs_norm"],
                 "games_over_norm": f"{f['games_over_norm']}/{f['games']}",
                 "counterexamples": f["counterexamples"], "longest_play_share": f["longest_play_share"],
                 "top_opponent_share": f["top_opponent_share"],
                 "this_week_player": (holder.iloc[0]["name"] if len(holder) else None),
                 "this_week_player_new": (bool(holder.iloc[0]["new"]) if len(holder) else None),
                 "this_week_prior_rec_avg": (holder.iloc[0]["prior_rec_avg"] if len(holder) else None)}
        if not f["leak"]:
            continue
        if not len(holder):
            entry["reject_reason"] = f"{offense} has no active {f['role']} on the week {week} roster"
            rejected.append(entry)
        elif f["top_opponent_share"] and f["top_opponent_share"]["share"] >= 0.5:
            entry["reject_reason"] = f"one opponent ({f['top_opponent_share']['team']}) made {f['top_opponent_share']['share']:.0%} of the yards"
            rejected.append(entry)
        else:
            recalled.append(entry)
    t = card.get("tertiary_option", {})
    return {"defense": defense, "offense": offense, "week": int(week), "card_as_of_week": card["as_of_week"],
            "recalled": recalled, "rejected": rejected, "tertiary_option": t,
            "rb_room_last5": card["windows"]["last5"]["RB_room"], "use": "recall only; no projection weight"}


def build(season=2026, as_of_week=None, pbp=None, roster=None, upcoming=()):
    plays = _plays(season, pbp)
    if as_of_week is None:
        as_of_week = int(plays.week.max())
    plays = plays[plays.week <= as_of_week]
    if roster is None:
        roster, roster_file = _roster(season)
    else:
        roster_file = "supplied"
    pg = player_games(plays)
    roles = pregame_roles(pg, roster, extra=upcoming)
    lines = role_lines(pg, roles)
    doc = build_cards(lines, as_of_week)
    doc.update(season=season, roster_source=roster_file, method=__doc__.split("\n\n")[1].strip(),
               input_hash=hashlib.sha256(pd.util.hash_pandas_object(plays[["game_id", "play_id"]], index=False).values.tobytes()).hexdigest()[:16])
    return doc, roles, lines


def card_markdown(card, league):
    lines = [f"# {card['defense']} defensive role card (through week {card['as_of_week']})", "",
             "Roles are set before each game from prior target share (not the box score). "
             "`vs norm` = yards minus that player's own average before the game. Recall only.", ""]
    lines.append("| Role | last-5 yds/g | vs norm | season yds/g | league yds/g |")
    lines.append("|---|---|---|---|---|")
    for r in ROLES:
        l5, s = card["windows"]["last5"][r], card["windows"]["season"][r]
        lines.append(f"| {r} | {l5['rec_yards_pg']} | {l5['rec_vs_norm_pg']} | {s['rec_yards_pg']} | {league[r]['rec_yards_per_game']} |")
    rb = card["windows"]["last5"]["RB_room"]
    lines += ["", f"RB room last 5: {rb['rush_yards_pg']} rush + {rb['rec_yards_pg']} rec = {rb['combined_pg']} per game ({rb['games']} games).", ""]
    for f in card["flags"]:
        tag = "LEAK" if f["leak"] else "no leak"
        lines.append(f"**{f['role']} ({tag})**: over own norm in {f['games_over_norm']}/{f['games']}, mean {f['mean_vs_norm']:+}. "
                     f"Longest-play share {f['longest_play_share']}, top opponent {f['top_opponent_share']}.")
        for e in f["evidence"]:
            lines.append(f"- wk{e['week']} {e['opponent']} {e['player']}: {e['receptions']}/{e['targets']} for {e['rec_yards']} rec"
                         + (f", {e['rush_yards']} rush" if f['role'].startswith('RB') else "")
                         + f" (own avg {e['own_prior_rec_avg']}, {e['vs_norm']:+} vs norm, longest {e['longest']})")
        if f["counterexamples"]:
            lines.append(f"- counterexamples: {'; '.join(f['counterexamples'])}")
        lines.append("")
    sp = card["share_split"]
    lines.append(f"**Top-2 WRs vs everyone else** (rest beat both its own norm and the top 2 in {sp['games_rest_beat_top2_and_norm']}/{sp['of']}; share moved 10+ pts to the rest in {sp['games_share_shifted_to_rest']}/{sp['of']}; top 2 held 40+ under norm in {sp['games_top2_squeezed_40']}/{sp['of']}):")
    for g in sp["games"]:
        lines.append(f"- wk{g['week']} {g['opponent']}: top-2 {g['top2_yards']} yds ({g['top2_vs_norm']:+}), rest {g['rest_yards']} ({g['rest_vs_norm']:+}), rest share {g['rest_share']:.0%} vs usual {g['rest_usual_share']:.0%}, best other {g['rest_top_player']}, longest {g['rest_longest']}")
    lines.append("")
    t = card["tertiary_option"]
    lines.append(f"Third read (best of WR3/TE1/TE2) over own norm in {t['games_over_norm']} of last {len(t['weeks'])}: leak={t['leak']}.")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--as-of-week", type=int, default=None)
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    doc, roles, lines = build(a.season, a.as_of_week)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    wk = doc["as_of_week"]
    (out / f"cards_{a.season}_wk{wk:02d}.json").write_text(json.dumps(doc, indent=1, default=str) + "\n")
    lines.to_csv(out / f"role_lines_{a.season}.csv", index=False)
    roles.to_csv(out / f"pregame_roles_{a.season}.csv", index=False)
    prev = json.loads((out / "latest.json").read_text()).get("as_of_week", 0) if (out / "latest.json").exists() else 0
    if wk >= prev:  # a re-run of an older week never moves "latest" backwards
        (out / "latest.json").write_text(json.dumps({"file": f"cards_{a.season}_wk{wk:02d}.json", "as_of_week": wk}) + "\n")
    md = out / f"md_wk{wk:02d}"
    md.mkdir(exist_ok=True)
    for team, card in doc["cards"].items():
        (md / f"{team}.md").write_text(card_markdown(card, doc["league"]))
    leaks = [(t, f["role"], f["mean_vs_norm"]) for t, c in doc["cards"].items() for f in c["flags"] if f["leak"]]
    print(f"role cards as of week {wk}: {len(doc['cards'])} defenses, {len(leaks)} leak flags")
    for t, r, m in sorted(leaks):
        print(f"  {t} {r} {m:+}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

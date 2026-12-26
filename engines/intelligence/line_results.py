"""Did the player beat his line, and what did the game look like when he did?

    python -m engines.intelligence.line_results closing            # once: last saved line before each finished kickoff
    python -m engines.intelligence.line_results update [--write]   # daily: save coming lines, grade finished games, relearn

One row per player line. The columns come in two groups that are never mixed:
  pre_*  known before kickoff (defense so far, recent workload, spread, total). Only these can become a pattern to use.
  got_*  what happened (targets, carries, game script). These explain a result. They cannot predict one.

A pattern is learned on 2024 and 2025 and then checked on 2026. It HELD only when 2026 agrees and luck is an unlikely
reason after allowing for how many patterns were tried. Nothing here changes a forecast.
"""
from __future__ import annotations

import argparse
import gzip
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from engines.intelligence import history as H

ROOT = H.ROOT
QUOTES = "data/odds_history/clean/quotes_props.csv.gz"
QUOTES_W14 = "data/odds_history/clean/quotes_props_approved_2026_w14_15.csv.gz"
BASE = "data/historical/line_results/closing_lines.csv.gz"
STORE = "research/learning_state/line_results"
BOOKS = ("fanduel", "draftkings", "betmgm", "pinnacle", "williamhill_us", "caesars", "betrivers", "fanatics", "bovada", "betonlineag")
MARKETS = {"receiving_yards": "rec_yds", "receptions": "receptions", "rushing_yards": "rush_yds", "passing_yards": "pass_yds", "rush_rec_yards": "rush_rec_yds"}
VOLUME = {"rec_yds": "targets", "receptions": "targets", "rush_yds": "carries", "pass_yds": "pass_att", "rush_rec_yds": "touches"}
KEY = ["game_id", "market", "player"]
LINE_COLS = KEY + ["season", "week", "kickoff_utc", "book", "line", "over", "under", "snapshot_utc"]
LEARN, CHECK = (2024, 2025), 2026
MIN_N = 100


def prob(american):
    a = np.asarray(american, float)
    return np.where(a < 0, -a / (-a + 100), 100 / (a + 100))


def _norm(name):
    from rico_slips.boxscore import norm_name
    return norm_name(str(name))


# -- lines ------------------------------------------------------------------------------------------------------------

def closing(quotes):
    """The last two-sided main line saved before kickoff: one book per player and market, FanDuel first."""
    q = quotes[quotes.selection.isin(["over", "under"]) & quotes.book.isin(BOOKS) & quotes.line.notna() & quotes.player.notna()]
    q = q.assign(market=q.market.str.replace("player_", "", regex=False).map(MARKETS), snap=pd.to_datetime(q.snapshot_utc, format="ISO8601", utc=True),
                 ko=pd.to_datetime(q.kickoff_utc, format="ISO8601", utc=True))
    q = q[q.market.notna() & (q.snap < q.ko)]
    k = [*KEY, "book"]
    q = q[q.snap == q.groupby(k).snap.transform("max")]
    w = q.pivot_table(index=[*k, "season", "week", "kickoff_utc", "snapshot_utc", "line"], columns="selection", values="american", aggfunc="last").reset_index()
    w = w.reindex(columns=[*w.columns.difference(["over", "under"]), "over", "under"]).dropna(subset=["over", "under"])
    # some feeds mark alternate rungs as main lines: the real one is the most even
    w = w.assign(gap=abs(prob(w.over) - prob(w.under)), rank=w.book.map(BOOKS.index)).sort_values(["rank", "gap"], kind="stable")
    return w.drop_duplicates(KEY)[LINE_COLS].sort_values(KEY).reset_index(drop=True)


def finished_lines(root=ROOT):
    a, b = (pd.read_csv(Path(root) / f, low_memory=False) for f in (QUOTES, QUOTES_W14))
    q = pd.concat([a[~((a.season == 2026) & (a.week >= 14))], b], ignore_index=True)
    return closing(q[(q.pregame.astype(str) == "True") & (q.alt.astype(str) == "False")])


def saved_quotes(kickoffs, root=ROOT):
    """Quotes in the current price files, as the same table. A file captured at or after kickoff gives nothing."""
    rows, base = [], Path(root) / "pregame/direct_lines"
    names = {"rec_yards": "receiving_yards", "rec_yds": "receiving_yards", "rush_yards": "rushing_yards", "rush_yds": "rushing_yards",
             "pass_yards": "passing_yards", "pass_yds": "passing_yards"} | {k: k for k in MARKETS}
    for f in [*base.glob("20*_*_*_*.json"), *(base / "near_ko").glob("20*_*_*_*.json")]:
        d, ko = json.loads(f.read_text()), kickoffs.get(f.stem)
        if not ko or not d.get("retrieved_utc"):
            continue
        season, week = map(int, f.stem.split("_")[:2])
        rows += [dict(game_id=f.stem, season=season, week=week, kickoff_utc=ko, book=r["book"], market="player_" + names[r["market"]], player=r["player"],
                      selection=str(r["side"]).lower(), line=r["line"], american=r["american"], snapshot_utc=d["retrieved_utc"])
                 for r in d.get("rows", []) if r.get("market") in names and r.get("player") and r.get("american") is not None]
    return pd.DataFrame(rows)


def merge_lines(old, new):
    """Keep the later pre-kickoff line for each player and market. Nothing already saved is dropped."""
    d = pd.concat([x for x in (old, new) if x is not None and len(x)], ignore_index=True)
    d["_t"] = pd.to_datetime(d.snapshot_utc, format="ISO8601", utc=True)
    return d.sort_values("_t", kind="stable").drop_duplicates(KEY, keep="last").drop(columns="_t").sort_values(KEY).reset_index(drop=True)


# -- results and environment ------------------------------------------------------------------------------------------

def player_ids(root=ROOT):
    """{(season, team, plain name): id}. A name two players on one team share is left out rather than guessed."""
    base = Path(root) / H.NFLVERSE
    pins = json.loads((Path(root) / "engines/current_inputs.json").read_text())["inputs"]
    f = [pd.read_parquet(base / f"stats_player_week_{y}.parquet", columns=["team", "player_id", "player_display_name"]).assign(season=y).rename(columns={"player_display_name": "n", "player_id": "i"}) for y in (2024, 2025)]
    f += [pd.read_parquet(p, columns=["team", "gsis_id", "full_name", "position"]).assign(season=y).rename(columns={"full_name": "n", "gsis_id": "i"}).query("position in ['QB','RB','FB','WR','TE']")
          for p, y in ((base / "ros_2025.parquet", 2025), (Path(root) / pins["roster_2026"]["path"], 2026))]
    d = pd.concat(f)[["season", "team", "n", "i"]].dropna().drop_duplicates()
    d["n"] = d.n.map(_norm)
    d = d.drop_duplicates()
    d = d[~d.duplicated(["season", "team", "n"], keep=False)]
    return {(s, t, n): i for s, t, n, i in d.itertuples(index=False)}


def player_snaps(root=ROOT):
    """{(game, team): ids with an offensive snap}. There are no snap counts for 2024."""
    from engines.intelligence.backtest import actives
    return {k: set(v) for k, v in actives(root).items()}


def missing_chances(p, snaps):
    """{(game, team): (targets, carries) a game that belonged, over the last four weeks, to players who sat out}."""
    out = {}
    for (season, team), g in p[p.season >= 2025].groupby(["season", "team"]):
        for week, game in g[["week", "game_id"]].drop_duplicates().itertuples(index=False):
            q = g[(g.week < week) & (g.week >= week - 4)]
            if (game, team) in snaps and q.week.nunique() >= 2:
                gone = q[~q.player_id.isin(snaps[game, team])]
                out[game, team] = (gone.targets.sum() / q.week.nunique(), gone.carries.sum() / q.week.nunique())
    return out


def _prior(s, by, how):
    """A rolling value that never sees its own game."""
    return s.groupby(by, sort=False).transform(lambda v: how(v.shift(1)))


def environment(hist):
    """(player table, team table) with pre_ columns from earlier games of the same season only."""
    p = hist.players[hist.players.season >= min(LEARN)].copy()
    p["touches"] = p.targets + p.carries
    t = hist.teams[hist.teams.season >= min(LEARN)].copy()
    p = p.merge(t[["game_id", "team", "tgt", "car", "att"]], on=["game_id", "team"])
    ps = [p.season, p.player_id]
    for c in ("targets", "carries", "touches", "pass_att", "rec_yds", "receptions", "rush_yds", "pass_yds", "rush_rec_yds"):
        p[f"avg_{c}"] = _prior(p[c], ps, lambda v: v.expanding(3).mean())
        p[f"l3_{c}"] = _prior(p[c], ps, lambda v: v.rolling(3, min_periods=3).mean())
    # what each defense had given up to the position before this game, as a rank (1 = gives up the most)
    pos = p[p.pos.isin(["QB", "RB", "WR", "TE"])]
    for m in MARKETS.values():
        a = pos.groupby(["season", "week", "game_id", "opp", "pos"])[m].sum().reset_index().sort_values(["season", "week"])
        a["v"] = _prior(a[m], [a.season, a.opp, a.pos], lambda v: v.expanding(3).mean())
        # every defense's latest value going into the week, so a bye does not shrink the ranking
        g = a.pivot_table(index=["season", "pos", "week"], columns="opp", values="v").groupby(level=[0, 1]).ffill()
        r = g.rank(axis=1, ascending=False).stack().rename(f"def_{m}").reset_index()
        p = p.merge(r, on=["season", "pos", "week", "opp"], how="left")
    d = hist.plays[hist.plays.season >= min(LEARN)]
    led = d.assign(ahead=d.score_differential >= 1, behind=d.score_differential <= -1).groupby(["game_id", "posteam"])[["ahead", "behind"]].mean().reset_index().rename(columns={"posteam": "team"})
    return p, t.merge(led, on=["game_id", "team"], how="left")


def match(lines, teams, ids):
    """Adds player_id and team to each line, or None when the name does not belong to exactly one player of the two teams."""
    who = [next(((ids[s, x, _norm(n)], x) for x in teams.get(g, ()) if (s, x, _norm(n)) in ids), (None, None)) for g, s, n in zip(lines.game_id, lines.season, lines.player)]
    return lines.assign(player_id=[w[0] for w in who], team=[w[1] for w in who])


def grade(lines, hist, ids, snaps):
    """One row per line in a finished game. Returns (rows, counts of lines left out and why)."""
    p, t = environment(hist)
    teams = t.groupby("game_id").team.apply(list).to_dict()
    lines = lines[lines.game_id.isin(teams)].copy()
    out = {"lines": len(lines)}
    lines = match(lines, teams, ids)
    out["player_not_matched"] = int(lines.player_id.isna().sum())
    d = lines[lines.player_id.notna()].drop_duplicates(["game_id", "player_id", "market"])
    d = d.merge(p.drop(columns=["season", "week", "name", "opp"]), on=["game_id", "team", "player_id"], how="left")
    # no touch and no snap means he did not play: the book voids the bet, so it is neither a win nor a loss
    touched = d.touches.notna()
    snap = np.array([i in snaps.get((g, t), ()) for g, t, i in zip(d.game_id, d.team, d.player_id)], bool)
    out["did_not_play_or_unknown"] = int((~touched & ~snap).sum())
    d = d[touched | snap].reset_index(drop=True)
    d["pos"] = d.pos.fillna(d.player_id.map(hist.pos))
    pick = lambda pre: np.array([r[f"{pre}{m}"] for r, m in zip(d.to_dict("records"), d.market)], float)
    vol = d.market.map(VOLUME)
    pickv = lambda pre: np.array([r[f"{pre}{v}"] for r, v in zip(d.to_dict("records"), vol)], float)
    r = d[["season", "week", "game_id", "player_id", "player", "team", "pos", "market", "book", "line", "over", "under", "snapshot_utc"]].copy()
    r["actual"] = np.nan_to_num(pick(""))
    r["result"] = np.select([r.actual > r.line, r.actual < r.line], ["OVER", "UNDER"], "PUSH")
    po, pu = prob(r.over), prob(r.under)
    r["fair_over"] = (po / (po + pu)).round(4)
    r["got_volume"], r["pre_avg_volume"], r["pre_last3_volume"] = np.nan_to_num(pickv("")), pickv("avg_").round(2), pickv("l3_").round(2)
    r["pre_avg_stat"], r["pre_defense_rank"] = pick("avg_").round(2), pick("def_")
    x = r[["game_id", "team"]].merge(t[["game_id", "team", "opp", "home", "spread", "total", "margin", "att", "car", "ahead", "behind", "wind", "wet"]], on=["game_id", "team"], how="left")
    r["opp"], r["pre_home"], r["pre_spread"], r["pre_total"] = x.opp, x.home, x.spread, x.total
    r["pre_team_points"] = (x.total + x.spread) / 2
    r["pre_wind"], r["pre_wet"] = x.wind, x.wet
    gone = missing_chances(hist.players, snaps)
    r["pre_teammates_out"] = [round(gone.get((g, t), (np.nan, np.nan))[m == "rush_yds"], 2) for g, t, m in zip(r.game_id, r.team, r.market)]
    r["got_margin"], r["got_team_passes"], r["got_team_carries"] = x.margin, x.att, x.car
    r["got_share_ahead"], r["got_share_behind"] = x.ahead.round(3), x.behind.round(3)
    r["pre_line_vs_avg"] = (r.line / r.pre_avg_stat.replace(0, np.nan)).round(3)
    r["pre_trend"] = (r.pre_last3_volume / r.pre_avg_volume.replace(0, np.nan)).round(3)
    r["got_volume_vs_avg"] = (r.got_volume / r.pre_avg_volume.replace(0, np.nan)).round(3)
    own, now = r.pre_avg_stat / r.pre_avg_volume.replace(0, np.nan), r.actual / r.got_volume.replace(0, np.nan)
    r["got_efficiency_vs_avg"] = (now / own.replace(0, np.nan)).round(3)
    r["why"] = [why(*z) for z in zip(r.result, r.got_volume_vs_avg, r.got_efficiency_vs_avg)]
    out["graded"] = len(r)
    return r.sort_values(["season", "week", "game_id", "player_id", "market"]).reset_index(drop=True), out


def why(result, volume, efficiency):
    """What drove a beaten line, against the player's own average before the game (15 percent counts as clearly more)."""
    if result != "OVER":
        return ""
    if volume != volume or efficiency != efficiency:
        return "NO_HISTORY"
    v, e = volume >= 1.15, efficiency >= 1.15
    return "BOTH" if v and e else "MORE_VOLUME" if v else "MORE_PER_TOUCH" if e else "NORMAL_GAME"


# -- learning ---------------------------------------------------------------------------------------------------------

def conditions(r):
    """Every pattern that is checked, by name. All use pre_ columns only."""
    rec, run, big = r.market.isin(["rec_yds", "receptions"]), r.market == "rush_yds", r.pre_total >= 47.5
    soft, tough, up, down = r.pre_defense_rank <= 8, r.pre_defense_rank >= 25, r.pre_trend >= 1.15, r.pre_trend <= 0.85
    fav, dog = r.pre_spread >= 6.5, r.pre_spread <= -6.5
    low, high = r.pre_line_vs_avg <= 0.85, r.pre_line_vs_avg >= 1.15
    c = {"defense gives up a lot to his position": soft, "defense is tough on his position": tough, "workload rising": up, "workload falling": down,
         "line set below his average": low, "line set above his average": high, "team is a big favorite": fav, "team is a big underdog": dog,
         "team expected to score 26 or more": r.pre_team_points >= 26, "team expected to score under 19": r.pre_team_points < 19, "high total": big,
         "home": r.pre_home == True, "wind 15 mph or more": r.pre_wind >= 15,                                                        # noqa: E712
         "soft defense and rising workload": soft & up, "tough defense and falling workload": tough & down, "soft defense and line below his average": soft & low,
         "rising workload and line below his average": up & low, "running back on a big favorite": run & (r.pos == "RB") & fav,
         "receiver on a big underdog": rec & dog, "receiver with rising targets in a high total": rec & up & big,
         "teammates with 8 or more chances a game are out": r.pre_teammates_out >= 8}
    return {k: v.fillna(False).astype(bool) for k, v in c.items()}


def _z(v, games):
    """(mean, standard error) with each game counted as one cluster, because lines in a game move together."""
    v = np.asarray(v, float)
    s = pd.Series(v - v.mean()).groupby(np.asarray(games)).sum()
    return float(v.mean()), float(np.sqrt((s ** 2).sum()) / len(v))


def learn(r):
    """Each pattern: how much more often the line was beaten than usual, learned on LEARN and checked on CHECK."""
    from statistics import NormalDist
    d = r[r.result != "PUSH"].copy()
    d["y"] = (d.result == "OVER").astype(float)
    d["extra"] = d.y - d.groupby(["season", "market"]).y.transform("mean")
    out, cs = [], conditions(d)
    bar = NormalDist().inv_cdf(1 - 0.05 / len(cs))         # one-sided on the check season, since the direction is fixed beforehand
    for name, m in cs.items():
        a, b = d[m & d.season.isin(LEARN)], d[m & (d.season == CHECK)]
        row = {"pattern": name, "n_learn": len(a), "n_check": len(b)}
        if min(len(a), len(b)) < MIN_N:
            out.append(row | {"status": "TOO_FEW"})
            continue
        (ma, sa), (mb, sb) = _z(a.extra, a.game_id), _z(b.extra, b.game_id)
        first, second = abs(ma) > 1.96 * sa, ma * mb > 0 and abs(mb) > bar * sb
        status = "HELD" if first and second else "NO_PATTERN" if not first else "SAME_DIRECTION_NOT_PROVEN" if ma * mb > 0 else "DID_NOT_REPEAT"
        out.append(row | {"beat_rate_learn": round(a.y.mean(), 4), "beat_rate_check": round(b.y.mean(), 4), "extra_learn": round(ma, 4), "extra_check": round(mb, 4),
                          "margin_learn": round(1.96 * sa, 4), "margin_check": round(1.96 * sb, 4), "status": status})
    return {"schema": "ghost6-line-results/1", "learned_on": list(LEARN), "checked_on": CHECK, "check_through_week": int(d[d.season == CHECK].week.max()),
            "patterns": out, "changes_a_forecast": False}


# -- report -----------------------------------------------------------------------------------------------------------

NAMES = {"rec_yds": "Receiving yards", "receptions": "Receptions", "rush_yds": "Rushing yards", "pass_yds": "Passing yards", "rush_rec_yds": "Rush + rec yards"}


def _table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(map(str, x)) + " |" for x in rows), ""]


def repeat(r, season, half=9, hot=0.6):
    """Did the players who beat their lines early keep doing it? (number of players, later beat rate)"""
    d = r[(r.season == season) & (r.result != "PUSH")].assign(y=lambda x: x.result == "OVER")
    a = d[d.week <= half].groupby("player_id").y.agg(["mean", "size"])
    b = d[(d.week > half) & d.player_id.isin(a[(a["mean"] >= hot) & (a["size"] >= 10)].index)]
    return b.player_id.nunique(), f"{100 * b.y.mean():.0f}% ({len(b):,})" if len(b) else "none"


def report(r, learned, left_out):
    d = r[(r.season == CHECK) & (r.result != "PUSH")].assign(y=lambda x: x.result == "OVER")
    pct = lambda s: f"{100 * s.mean():.0f}% ({len(s):,})" if len(s) else "none"
    cut = lambda col, bins, labels: [(n, pct(d.y[g.index])) for n, g in d.groupby(pd.cut(d[col], bins, labels=labels, right=False), observed=True)]
    o = [f"# Who beat their line, {CHECK} weeks {d.week.min()} to {d.week.max()}", "",
         f"Built by `python -m engines.intelligence.line_results`. {len(d):,} lines in {d.game_id.nunique()} games; pushes and players who did not play are left out. "
         "The number in brackets is how many lines. No saved line exists for weeks 1 and 2.", "", "## How often", ""]
    o += _table(["Market", "Beat the line"], [("All", pct(d.y)), *((NAMES[m], pct(g.y)) for m, g in d.groupby("market"))])
    o += _table(["Week", "Beat the line"], [(w, pct(g.y)) for w, g in d.groupby("week")])
    o += ["## What happened in the game", "", "These explain a result after the fact. Nobody knows them before kickoff.", ""]
    o += _table(["Targets, carries or passes against his average", "Beat the line"], cut("got_volume_vs_avg", [0, .7, .85, 1.15, 1.4, 99], ["30% fewer or worse", "15 to 30% fewer", "about normal", "15 to 40% more", "40% more or better"]))
    o += _table(["Yards or catches per chance against his average", "Beat the line"], cut("got_efficiency_vs_avg", [0, .7, .85, 1.15, 1.4, 99], ["30% worse or more", "15 to 30% worse", "about normal", "15 to 40% better", "40% better or more"]))
    rows = []
    for name, m in (("Won by 9 or more", d.got_margin >= 9), ("One-score game", d.got_margin.abs() < 9), ("Lost by 9 or more", d.got_margin <= -9)):
        rows.append((name, *(pct(d.y[m & d.market.isin(k)]) for k in (["rush_yds"], ["rec_yds", "receptions"], ["pass_yds"]))))
    o += _table(["His team", "Rushing", "Receiving", "Passing"], rows)
    w = d[d.y & (d.why != "NO_HISTORY")].why.value_counts(normalize=True)
    o += _table(["Why a line was beaten", "Share of beaten lines"], [(n, f"{100 * w.get(k, 0):.0f}%") for k, n in (("MORE_VOLUME", "More chances, normal results"), ("MORE_PER_TOUCH", "Normal chances, better results"), ("BOTH", "Both"), ("NORMAL_GAME", "Ordinary game, low line"))])
    o += ["## What was known before the game", "", "Each pattern was learned on 2024 and 2025, then checked on 2026. HELD means 2026 agreed and luck is unlikely.", ""]
    f = lambda x: f"{100 * x:.0f}%"
    o += _table(["Known before kickoff", "2024 and 2025", "2026", "Verdict"], [(p["pattern"], f"{f(p['beat_rate_learn'])} ({p['n_learn']:,})", f"{f(p['beat_rate_check'])} ({p['n_check']:,})", p["status"]) if "beat_rate_learn" in p else (p["pattern"], p["n_learn"], p["n_check"], p["status"]) for p in learned["patterns"]])
    o += ["Teammates being out is known only once inactives are posted, about 90 minutes before kickoff, and is checked on 2025 alone.", ""]
    o += ["## Players who keep beating it", "", "Players with 15 or more lines. The repeat check below shows how much this says about the next game.", ""]
    g = d.groupby(["player_id", "player", "team"]).y.agg(["size", "sum", "mean"]).reset_index().query("size >= 15").sort_values(["mean", "size"], ascending=False)
    o += _table(["Most often", "Beat the line"], [(f"{x.player} ({x.team})", f"{x['sum']} of {x['size']}") for _, x in g.head(10).iterrows()])
    o += _table(["Least often", "Beat the line"], [(f"{x.player} ({x.team})", f"{x['sum']} of {x['size']}") for _, x in g.tail(10)[::-1].iterrows()])
    o += _table(["Season", "Players at 60% or better through week 9", "Same players from week 10 on"], [(y, *repeat(r, y)) for y in (*LEARN, CHECK)])
    o += ["## Left out", "", *(f"- {k.replace('_', ' ')}: {v:,}" for k, v in left_out.items()), ""]
    return "\n".join(o)


# -- commands ---------------------------------------------------------------------------------------------------------

def _write_csv(d, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(d.to_csv(index=False, lineterminator="\n").encode(), mtime=0))      # same rows, same bytes


def kickoffs():
    from ghost6.schedule import catalog
    return {k: g.kickoff_utc for k, g in catalog().items() if g.kickoff_utc}


def update(root=ROOT, write=False, kicks=None):
    root, now = Path(root), datetime.now(timezone.utc)
    base, saved = pd.read_csv(root / BASE), root / STORE / "saved_lines.csv.gz"
    new = saved_quotes(kickoffs() if kicks is None else kicks, root)
    new = closing(new) if len(new) else None
    have = pd.read_csv(saved) if saved.is_file() else None
    kept = merge_lines(have, new) if have is not None or new is not None else None
    hist = H.load(root)
    r, left = grade(merge_lines(base, kept), hist, player_ids(root), player_snaps(root))
    learned = learn(r)
    if write:
        if kept is not None:
            _write_csv(kept, saved)
        _write_csv(r, root / STORE / "results.csv.gz")
        (root / STORE / "patterns.json").write_text(json.dumps(learned, indent=1) + "\n")
        (root / STORE / "REPORT.md").write_text(report(r, learned, left))
    return {"at": now.isoformat(timespec="seconds"), "coming_lines_saved": 0 if kept is None else len(kept), **left, "through_week": learned["check_through_week"],
            "held": [p["pattern"] for p in learned["patterns"] if p["status"] == "HELD"]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["closing", "update"])
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "closing":
        d = finished_lines()
        _write_csv(d, ROOT / BASE)
        print(f"{len(d)} lines, {d.game_id.nunique()} games")
        return 0
    print(json.dumps(update(write=a.write), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

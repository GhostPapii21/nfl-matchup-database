"""Recent roles: the depth chart picks the lineup, and snap counts correct it where they clearly disagree.

A listed player moves up over a listed starter only when he had at least 20 points more of the snaps in the team's last game and over its last
two, and the starter played in both. A starter who just missed time keeps his spot: the chart knows he is back, and his snaps do not yet.
Snaps are counted on the side of the ball the spot is on, so a two-way player is judged once for each.
`python -m engines.coverage_map.roles` checks that rule against who really played (roles_check.json).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from .plug import norm

MARGIN = 0.20
VERDICT = Path(__file__).with_name("roles_check.json")
GROUPS = {"WR": (("WR",), 3), "TE": (("TE",), 1), "RB": (("RB",), 1), "CB": (("LCB", "RCB", "NB"), None), "S": (("FS", "SS"), None),
          "LB": (("LILB", "RILB", "MLB"), None)}


def usage(snaps: pd.DataFrame, gsis_by_pfr: dict, side: str, before_week: int = 99) -> pd.DataFrame:
    """side: "offense" or "defense". One row per team and player: share of those snaps in the team's last game (last), over its last two (last2) and in
    the four games he played before the last (prior); both = he played in each of the last two."""
    s = snaps[(snaps.game_type == "REG") & (snaps.week < before_week)]
    s = s.assign(gsis_id=s.pfr_player_id.map(gsis_by_pfr), pct=s[f"{side}_pct"]).dropna(subset=["gsis_id"])
    rows = []
    for t, g in s.groupby("team"):
        weeks = sorted(g.week.unique())
        for i, p in g[g.pct > 0].groupby("gsis_id"):
            by = p.groupby("week").pct.max()
            prior = by[by.index < weeks[-1]].tail(4)
            rows.append((t, i, float(by.get(weeks[-1], 0)), float(sum(by.get(w, 0) for w in weeks[-2:]) / len(weeks[-2:])),
                         float(prior.mean()) if len(prior) >= 2 else None, all(w in by.index for w in weeks[-2:]), int(by.index[-1]), int(weeks[-1])))
    return pd.DataFrame(rows, columns=["team", "gsis_id", "last", "last2", "prior", "both", "seen", "week"]).set_index(["team", "gsis_id"])


def swaps(ids: list, k: int, last: dict, last2: dict, both: dict, margin: float = MARGIN) -> list[tuple]:
    """[(who moves up, whose spot he takes)] for a group listed in chart order with k starting spots."""
    cur, out = list(ids[:k]), []
    for x in sorted(ids[k:], key=lambda i: -last2.get(i, 0)):
        played = [y for y in cur if both.get(y)]
        if not played:
            continue
        y = min(played, key=lambda i: last2.get(i, 0))
        if last2.get(x, 0) - last2.get(y, 0) >= margin and last.get(x, 0) - last.get(y, 0) >= margin:
            cur[cur.index(y)] = x
            out.append((x, y))
    return out


def group_ids(d: pd.DataFrame, spots: tuple, k: int | None) -> tuple[list, int]:
    """One team's chart: starters first (one per spot on defense, by rank on offense), then everyone else listed there."""
    c = d[d.pos_abb.isin(spots)].sort_values(["pos_rank", "pos_slot"])
    if k:
        return list(dict.fromkeys(c.gsis_id)), k
    first = []
    for s in spots:
        first += [i for i in c[c.pos_abb == s].gsis_id if i not in first][:1]
    return first + [i for i in dict.fromkeys(c.gsis_id) if i not in first], len(first)


def _chart(d: pd.DataFrame, offense: bool) -> pd.DataFrame:
    return d[d.pos_grp == "3WR 1TE"] if offense else d[d.pos_grp.str.contains("Base")]


def apply(depth: pd.DataFrame, use: dict, keep: set = frozenset()) -> tuple[pd.DataFrame, list[dict]]:
    """The chart with clear role changes swapped in, and the list of swaps. keep: players a plug file placed by hand."""
    d, moves = depth.copy(), []
    names = dict(zip(d.gsis_id, d.player_name))
    for t in d.team.unique():
        for g, (spots, k) in GROUPS.items():
            side = use["offense" if k else "defense"]
            if t not in side.index.get_level_values(0):
                continue
            u = side.loc[t]
            c = _chart(d[d.team == t], k is not None)
            ids, n = group_ids(c, spots, k)
            for x, y in swaps(ids, n, *(u[c_].to_dict() for c_ in ("last", "last2", "both"))):
                if x in keep or y in keep:
                    continue
                rows = c[c.pos_abb.isin(spots)]
                rx, ry = rows.index[rows.gsis_id == x], rows.index[rows.gsis_id == y]
                d.loc[rx, ["gsis_id", "player_name"]] = [y, names[y]]
                d.loc[ry, ["gsis_id", "player_name"]] = [x, names[x]]
                moves.append({"team": t, "pos": g, "up": names[x], "for": names[y], "up_pct": round(100 * u["last"][x]), "for_pct": round(100 * u["last"][y])})
    return d, moves


def tag(team: str, players: dict, use: pd.DataFrame, listed: dict) -> None:
    """role = [kind, last game %, usual %]: "up" or "down" by 20 points or more, "back" when he missed the team's last game, "new" when he
    has never taken a snap for this team. listed: {player name: ESPN row}, so a drop that came from an injury says so."""
    for p in players.values():
        if (r := listed.get(norm(p["name"]), {})).get("status") == "Questionable":
            said = (r.get("comment") or "").strip()
            said = said.rsplit(" ", 1)[0] + "..." if len(said) >= 200 else said          # the feed is cut at 200 characters
            p["q"] = [r["date"][:10], "" if said.lower() == "questionable" else said]
        if (team, p["pid"]) not in use.index:
            p["role"] = ["new", 0, None]
            p["note"] = words(p)
            continue
        u = use.loc[(team, p["pid"])]
        now, usual = round(100 * u["last"]), None if pd.isna(u.prior) else round(100 * u.prior)
        kind = "back" if u.seen < u.week else "same" if usual is None or abs(now - usual) < 100 * MARGIN else "up" if now > usual else "down"
        p["role"] = [kind, now, usual]
        p["note"] = words(p)


def words(p: dict) -> str | None:
    kind, now, usual = p["role"]
    said = {"up": f"bigger role, {now}% of snaps last game against {usual}% before", "down": f"smaller role, {now}% of snaps last game against {usual}% before",
            "back": "did not play a snap in the last game", "new": "no snaps for this team yet"}.get(kind)
    hurt = f"questionable (ESPN {p['q'][0]}{': ' + p['q'][1] if p['q'][1] else ''})" if p.get("q") else None
    return "; ".join(x for x in (said, hurt) if x) or None


def moved(m: dict) -> str:
    return (f"{m['up']} is drawn ahead of {m['for']}, who is higher on the depth chart: {m['up_pct']}% of snaps last game against {m['for_pct']}%, "
            "and a gap that wide over the last two.")


def check(depth: pd.DataFrame, snaps: pd.DataFrame, sched: pd.DataFrame, gsis_by_pfr: dict, first_week: int = 5) -> dict:
    """For every finished game: the last chart posted before noon ET that day, with and without the rule, against who led the group in snaps."""
    s = snaps[snaps.game_type == "REG"].assign(gsis_id=lambda x: x.pfr_player_id.map(gsis_by_pfr))
    charts, stamps, rows = dict(tuple(depth.groupby("dt"))), sorted(depth.dt.unique()), []
    done = sched[(sched.game_type == "REG") & sched.home_score.notna() & (sched.week >= first_week)]
    for w, G in done.groupby("week"):
        use = {x: usage(snaps, gsis_by_pfr, x, w) for x in ("offense", "defense")}
        for r in G.itertuples():
            known = [x for x in stamps if x[:16] < r.gameday + "T17:00"]
            for t in (r.home_team, r.away_team):
                now = s[(s.week == w) & (s.team == t)].dropna(subset=["gsis_id"]).set_index("gsis_id")
                if not known or now.empty or t not in use["offense"].index.get_level_values(0):
                    continue
                c = charts[known[-1]]
                c = c[(c.team == t) & c.gsis_id.isin(now.index)]
                for g, (spots, k) in GROUPS.items():
                    ids, n = group_ids(_chart(c, k is not None), spots, k)
                    if n == 0 or len(ids) <= n:
                        continue
                    side = "offense" if k else "defense"
                    u, share = use[side].loc[t], now[f"{side}_pct"]
                    truth, new = set(share.reindex(ids).sort_values(ascending=False).index[:n]), list(ids[:n])
                    for x, y in swaps(ids, n, *(u[c_].to_dict() for c_ in ("last", "last2", "both"))):
                        new[new.index(y)] = x
                    rows.append((g, n, len(set(ids[:n]) & truth), len(set(new) & truth), len(set(new) - set(ids[:n]))))
    r = pd.DataFrame(rows, columns=["g", "spots", "chart", "rule", "moved"])
    a = r.groupby("g").sum()
    a.loc["all"] = a.sum()
    return {"from_week": first_week, **{g: {"spots": int(v.spots), "moved": int(v.moved), "chart": round(v.chart / v.spots, 3), "with_snaps": round(v["rule"] / v.spots, 3)}
                                        for g, v in a.iterrows()}}


def main():
    from .build import id_map
    ap = argparse.ArgumentParser(description="Check the snap rule against who really played.")
    ap.add_argument("--work", type=Path, default=Path("/tmp/coverage_map_work"))
    ap.add_argument("--season", type=int, default=2026)
    a = ap.parse_args()
    sched = pd.read_csv(a.work / "games.csv", low_memory=False)
    r = check(pd.read_parquet(a.work / "depth.parquet"), pd.read_parquet(a.work / "snaps.parquet"), sched[sched.season == a.season], id_map())
    VERDICT.write_text(json.dumps(r, indent=1) + "\n")
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()

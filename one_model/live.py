"""Learn while the game is being played: the plays so far against the projections frozen before kickoff.

    python -m one_model.live GAME [--write]            one ESPN call; checks every quarter that has ended, and right now
    python -m one_model.live GAME --replay [--write]   the same checks on a finished game, labelled as replayed

A projection is for a whole game, so it is first cut down to this point of the game with the share of targets, catches and
yards that earlier games this season had by the same minute. What is left is scaled by the chances he is really getting.
Labels are about our number, not about the player: SPOT ON, WEAK (off, inside his 80% range), UNDERVALUED (heading above
the range), OVERVALUED (below it), TOO EARLY. Frozen projections are read and never written. Drafts are not lessons yet:
`one_model.learn` checks each one against the final.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FROZEN = "research/learning_state/brain/frozen"
STORE = "research/learning_state/one_model"
SCHEMA = "one_model_live/1"
MARKS = {"Q1": 900, "HALF": 1800, "Q3": 2700}
VOLUME = {"receptions": "targets", "rec_yds": "targets", "rush_yds": "carries", "pass_yds": "pass_att"}
WORD = {"targets": "targets", "receptions": "catches", "rec_yds": "receiving yards", "carries": "carries", "rush_yds": "rushing yards",
        "rush_rec_yds": "rushing plus receiving yards", "pass_att": "passes", "pass_yds": "passing yards"}
CLOSE = {"targets": 1, "receptions": 1, "carries": 2, "rec_yds": 10, "rush_yds": 10, "rush_rec_yds": 12, "pass_att": 4, "pass_yds": 25}
MARKETS = ("targets", "receptions", "rec_yds", "carries", "rush_yds", "pass_att", "pass_yds")
STEADY = 20          # chances' worth of belief in his usual yards per chance: one long play should not rewrite it
EARLY_CHANCES = 1.5  # fewer expected chances than this so far, and nothing extreme: too early to say
NOW_EVERY = 300      # seconds of game clock between two NOW checks


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# -- what has happened ------------------------------------------------------------------------------------------------

def tidy(plays):
    """Counted offensive plays with the game clock as seconds gone. Reads ESPN's log and nflverse's alike."""
    d = plays[plays.posteam.notna() & ((plays.pass_attempt == 1) | (plays.rush_attempt == 1)) & (plays.two_point_attempt != 1)].copy()
    if "play_type" in d:
        d = d[d.play_type != "no_play"]
    q = d.qtr.fillna(1).astype(int)
    d["gone"] = np.where(q > 4, 3600 + (q - 4) * 600 - d.game_seconds_remaining.fillna(0).clip(0, 600), 3600 - d.game_seconds_remaining.fillna(0))
    d["att"] = (d.pass_attempt == 1) & (d.sack != 1)
    d["car"] = (d.rush_attempt == 1) & ~d.att
    y = d.yards_gained.fillna(0.0)
    caught = d.att & (d.complete_pass == 1)
    d["air"] = np.where(caught, d.receiving_yards.fillna(y) if "receiving_yards" in d else y, 0.0)
    d["ground"] = np.where(d.car, d.rushing_yards.fillna(y) if "rushing_yards" in d else y, 0.0)
    d["caught"] = caught
    return d


def tally(d):
    """{player_id or 'team|name': {market: amount, name, team}} from tidy plays."""
    out = {}

    def add(part, who, cols):
        k = part[f"{who}_player_id"].where(part[f"{who}_player_id"].notna(), part.posteam + "|" + part[f"{who}_player_name"].astype(str))
        g = part[part[f"{who}_player_name"].notna()].assign(k=k).groupby("k")
        for i, x in g:
            r = out.setdefault(i, {**dict.fromkeys(MARKETS, 0.0), "name": x[f"{who}_player_name"].iloc[0], "team": x.posteam.iloc[0], "last": 0.0, "long": 0.0})
            for m, c in cols.items():
                r[m] += float(x[c].sum())
            r["last"], r["long"] = max(r["last"], float(x.gone.max())), max(r["long"], float(x[["air", "ground"]].max().max()) if who != "passer" else 0.0)

    add(d[d.att], "receiver", {"targets": "att", "receptions": "caught", "rec_yds": "air"})
    add(d[d.car], "rusher", {"carries": "car", "rush_yds": "ground"})
    add(d[d.att], "passer", {"pass_att": "att", "pass_yds": "air"})
    for r in out.values():
        r["rush_rec_yds"] = r["rush_yds"] + r["rec_yds"]
    return out


def pace(season, week, root=ROOT):
    """Share of a game's final volume reached by each minute, from this season's earlier weeks only."""
    base, frames = Path(root) / "data/historical/pbp_log" / str(season), []
    cols = ["posteam", "qtr", "game_seconds_remaining", "pass_attempt", "rush_attempt", "sack", "complete_pass", "yards_gained", "two_point_attempt", "play_type"]
    for f in sorted(base.glob("wk*/*.nflverse.parquet")):
        if int(f.parent.name[2:]) < week:
            frames.append(tidy(pd.read_parquet(f, columns=cols)))
    grid = np.arange(0, 3601, 60)
    if not frames:
        return {m: grid / 3600 for m in (*MARKETS, "rush_rec_yds")}
    d = pd.concat(frames, ignore_index=True)
    share = lambda c, k: np.array([d.loc[k & (d.gone <= t), c].sum() for t in grid], float) / max(float(d.loc[k, c].sum()), 1)
    a = {"targets": share("att", d.att), "receptions": share("caught", d.att), "rec_yds": share("air", d.att), "carries": share("car", d.car), "rush_yds": share("ground", d.car)}
    a |= {"pass_att": a["targets"], "pass_yds": a["rec_yds"], "rush_rec_yds": (a["rec_yds"] + a["rush_yds"]) / 2}
    return a


# -- against what we said ---------------------------------------------------------------------------------------------

def heading(so_far, projection, low, high, gone):
    """Where a count is heading: what he has, plus the rest of our number scaled by how fast the chances are coming."""
    sd = max(high - low, .5) / 2.56
    spread = max((sd ** 2 - projection) / max(projection, .5) ** 2, .05)       # how wrong a role can be, beyond plain luck
    k = 1 / spread
    return so_far + projection * (1 - gone) * (k + so_far) / (k + projection * gone)


def cause(have, want, vol_have, vol_want):
    a, e = np.log((vol_have + .5) / (vol_want + .5)), np.log(max(have, .5) / max(want, .5))
    return "chances" if a * e > 0 and abs(a) >= abs(e) / 2 else "yards per chance"


def label(row, on_track, so_far, early):
    p = row["projection"]
    if so_far > row["high"] or (on_track > row["high"] and not early):
        return "UNDERVALUED"
    if on_track < row["low"] and not early:
        return "OVERVALUED"
    if early:
        return "TOO EARLY"
    return "SPOT ON" if abs(on_track - p) <= max(CLOSE[row["market"]], .15 * p) else "WEAK"


def compare(rows, seen, curves, clock, final=False):
    """Every frozen projection against the plays so far."""
    gone = {m: 1.0 if final else float(np.interp(min(clock, 3600), np.arange(0, 3601, 60), c)) for m, c in curves.items()}
    by, out, track = {(r["player_id"], r["market"]): r for r in rows}, [], {}
    zero = dict.fromkeys((*MARKETS, "rush_rec_yds"), 0.0)
    order = sorted(rows, key=lambda r: ["targets", "carries", "pass_att"].index(r["market"]) if r["market"] in ("targets", "carries", "pass_att") else 5 if r["market"] == "rush_rec_yds" else 4)
    for r in order:
        i, m, p = r["player_id"], r["market"], float(r["projection"])
        s, g = seen.get(i, zero), gone[m]
        v = by.get((i, VOLUME.get(m)))
        if m == "rush_rec_yds":                                # the two parts, and our number's leftover for a part we did not project alone
            part = [k for k in ("rec_yds", "rush_yds") if (i, k) in track]
            t = sum(track[i, k] if k in part else s[k] for k in ("rec_yds", "rush_yds")) + max(p - sum(by[i, k]["projection"] for k in part), 0) * (1 - g) * (len(part) < 2)
        elif v is not None and v["projection"] > 0:
            vm = VOLUME[m]
            each = (STEADY * p / v["projection"] + s[m]) / (STEADY + s[vm])
            t = s[m] + max(track[i, vm] - s[vm], 0) * each
        else:
            u = 1 if m in ("targets", "receptions", "carries", "pass_att") else 8        # yards without a chances row: about 8 to a chance
            t = u * heading(s[m] / u, p / u, r["low"] / u, r["high"] / u, g)
        track[i, m] = t
        exp_v = (v["projection"] * gone[VOLUME[m]]) if v is not None else p * g if m in ("targets", "carries", "pass_att") else p * g / 8
        lab = label(r, t, s[m], not final and exp_v < EARLY_CHANCES)
        why = "chances" if m in ("targets", "carries", "pass_att") else cause(s[m], p * g, s[VOLUME[m]], v["projection"] * gone[VOLUME[m]]) if v is not None else "mixed"
        out.append({"player_id": i, "player": r["player"], "team": r["team"], "market": m, "projection": p, "low": r["low"], "high": r["high"], "expected_so_far": round(p * g, 1),
                    "so_far": round(s[m], 1), "heading_for": round(t, 1), "label": lab, "cause": why, "touched": i in seen})
    return out


def zones(d):
    """Throws by depth and side for each offense: where the ball is going."""
    x = d[d.att & d.pass_length.notna() & d.pass_location.notna()] if {"pass_length", "pass_location"} <= set(d) else d.iloc[:0]
    out = {}
    for (t, a, b), g in x.groupby(["posteam", "pass_length", "pass_location"]):
        out.setdefault(t, {})[f"{a} {b}"] = {"throws": len(g), "caught": int(g.caught.sum()), "yards": float(g.air.sum())}
    return out


def script(plays, d, home, away):
    """Score and how each side is choosing to move the ball."""
    s = plays[plays.posteam.notna() & plays.posteam_score_post.notna()]
    if s.empty:
        return {}
    e = s.iloc[-1]
    pts = {e.posteam: float(e.posteam_score_post), (home if e.posteam == away else away): float(e.defteam_score_post)}
    out = {}
    for t in (away, home):
        x = d[d.posteam == t]
        out[t] = {"points": pts[t], "plays": len(x), "pass_share": round(float((x.pass_attempt == 1).mean()), 2) if len(x) else None, "sacked": int((x.sack == 1).sum())}
    return out


def say(r, final=False):
    vm = VOLUME.get(r["market"])
    word, short = WORD[r["market"]], f"{r['projection']:g}"
    if final:
        return f"{r['player']} finished with {r['so_far']:g} {word}; we said {short}"
    if not r["touched"]:
        return f"{r['player']} has not been thrown to or handed the ball; we said {short} {word}. Check that he is playing"
    return f"{r['player']} has {r['so_far']:g} {word}, heading for about {r['heading_for']:.0f}; we said {short}" + (f" ({r['cause']})" if vm and r["label"] in ("UNDERVALUED", "OVERVALUED") else "")


def drafts(rows, seen, names, final=False):
    """One draft per player, from the number that says the most about him. Also anyone producing whom we never projected."""
    out = []
    for i in dict.fromkeys(r["player_id"] for r in rows):
        mine = [r for r in rows if r["player_id"] == i and r["label"] != "TOO EARLY"]
        off = [r for r in mine if r["label"] in ("UNDERVALUED", "OVERVALUED")]
        yards = [r for r in mine if r["market"] in ("pass_yds", "rec_yds", "rush_yds") and r["projection"] >= 15]
        if off:
            r = max(off, key=lambda r: (r["market"] in ("rec_yds", "rush_yds", "pass_yds"), abs(r["heading_for"] - r["projection"]) / max(r["high"] - r["low"], 1)))
        elif yards and all(r["label"] == "SPOT ON" for r in yards):
            r = max(yards, key=lambda r: r["projection"])
        else:
            continue
        out.append({k: r[k] for k in ("player_id", "player", "team", "market", "label", "cause", "projection", "so_far", "heading_for")} | {"text": say(r, final)})
    for i, s in seen.items():
        if i not in names and (s["targets"] >= 3 or s["carries"] >= 5):
            out.append({"player_id": i, "player": s["name"], "team": s["team"], "market": "targets" if s["targets"] >= 3 else "carries", "label": "NOT PROJECTED", "cause": "chances", "projection": None,
                        "so_far": s["targets"] if s["targets"] >= 3 else s["carries"], "heading_for": None,
                        "text": f"{s['name']} ({s['team']}) has {s['targets']:g} targets, {s['carries']:g} carries and {s['rush_rec_yds']:g} yards, and we had no projection for him"})
    return out


def frozen(game_id, root=ROOT):
    d = json.loads((Path(root) / FROZEN / f"{game_id}.json").read_text())
    if d["made_at"] >= d["kickoff_utc"].replace("Z", "+00:00"):
        raise ValueError(f"{game_id}: the saved projection was made after kickoff, so it cannot be checked against the game")
    return d


def check(game_id, plays, clock, doc=None, curves=None, final=False, root=ROOT):
    """One look at the game at `clock` seconds gone. Only plays up to the clock are read."""
    doc = doc or frozen(game_id, root)
    s, w, away, home = game_id.split("_")
    curves = curves or pace(int(s), int(w), root)
    d = tidy(plays)
    cut = d if final else d[d.gone <= clock]
    raw = plays if final else plays[(3600 - plays.game_seconds_remaining.fillna(0) <= clock) & (plays.qtr.fillna(1) <= 4)]
    seen = tally(cut)
    rows = compare(doc["players"], seen, curves, clock, final)
    n = pd.Series([r["label"] for r in rows]).value_counts().to_dict()
    return {"schema": SCHEMA, "game_id": game_id, "clock": int(clock), "projection_made_at": doc["made_at"], "counts": n, "teams": script(raw, cut, home, away),
            "zones": zones(cut), "drafts": drafts(rows, seen, {r["player_id"] for r in doc["players"]}, final), "rows": rows}


# -- where the plays come from ----------------------------------------------------------------------------------------

def saved(game_id, root=ROOT):
    s, w = game_id.split("_")[:2]
    f = Path(root) / f"data/historical/pbp_log/{s}/wk{w}"
    for kind in ("espn", "nflverse"):
        if (f / f"{game_id}.{kind}.parquet").is_file():
            return pd.read_parquet(f / f"{game_id}.{kind}.parquet")
    raise FileNotFoundError(f"{game_id}: no saved play-by-play")


def fetch(game_id):
    """(plays, seconds gone, state) from one ESPN call. state is pre, in or post."""
    from postgame_review import pbp_log as PL
    g = PL.games()
    r = g[g.game_id == game_id].iloc[0]
    js = json.loads(PL._get(PL.ESPN_SUMMARY.format(eid=int(r.espn)), timeout=60))
    st = js["header"]["competitions"][0]["status"]
    state = st["type"].get("state")
    if state == "pre":
        return pd.DataFrame(), 0, state
    q, c = int(st.get("period") or 1), PL._clock_secs(4, st.get("displayClock") or "0:00")
    gone = q * 900 - c if q <= 4 else 3600 + (q - 4) * 600 - c
    return PL.parse_espn(js, game_id, int(r.season), int(r.week), r.home_team, r.away_team, PL._name_map(int(r.season))), gone, state


def history(game_id, root=ROOT):
    f = Path(root) / STORE / game_id / "live.jsonl"
    return [json.loads(x) for x in f.read_text().splitlines() if x.strip()] if f.is_file() else []


def due(past, clock, over):
    """Quarters that ended and were not checked, a look at right now, and the final."""
    done = {r["checkpoint"] for r in past}
    out = [(k, t, False) for k, t in MARKS.items() if (over or clock >= t) and k not in done]
    last = max((r["clock"] for r in past), default=0)
    if over:
        return out + ([("FINAL", max(clock, 3600), True)] if "FINAL" not in done else [])
    return out + ([("NOW", clock, False)] if clock - max(last, max((t for _, t, _ in out), default=0)) >= NOW_EVERY else [])


def run(game_id, replay=False, write=False, root=ROOT):
    """Add the checks that are due. Lines already written are never changed."""
    plays, clock, state = (saved(game_id, root), 3600, "post") if replay else fetch(game_id)
    if state == "pre" or plays.empty:
        return []
    past, over = history(game_id, root), state == "post"
    todo = due(past, clock, over)
    if not todo:
        return []
    doc, (s, w) = frozen(game_id, root), game_id.split("_")[:2]
    curves, out = pace(int(s), int(w), root), []
    for name, t, final in todo:
        # a quarter first looked at after the game is a replay, however it was started
        out.append({"checkpoint": name, "made_at": now(), "replayed": replay or (over and name != "FINAL")} | check(game_id, plays, t, doc, curves, final, root))
    if write:
        f = Path(root) / STORE / game_id / "live.jsonl"
        f.parent.mkdir(parents=True, exist_ok=True)
        with f.open("a") as h:
            h.writelines(json.dumps(r, separators=(",", ":")) + "\n" for r in out)
    return out


def words(r):
    o = [f"{r['game_id']} {r['checkpoint']}" + (" (replayed after the game)" if r["replayed"] else "") + ": " + ", ".join(f"{t} {v['points']:g}" for t, v in r["teams"].items())]
    for k, head in (("SPOT ON", "Spot on"), ("UNDERVALUED", "Undervalued"), ("OVERVALUED", "Overvalued"), ("NOT PROJECTED", "Never projected")):
        x = [d["text"] for d in r["drafts"] if d["label"] == k]
        o += [f"  {head}:"] + [f"    {t}" for t in x] if x else []
    return "\n".join(o)


def in_progress(root=ROOT, at=None):
    """Games with a frozen projection that kicked off in the last five hours."""
    at, out = at or datetime.now(timezone.utc), []
    for f in sorted((Path(root) / FROZEN).glob("*.json")):
        k = datetime.fromisoformat(json.loads(f.read_text())["kickoff_utc"].replace("Z", "+00:00"))
        if 0 <= (at - k).total_seconds() <= 5 * 3600:
            out.append(f.stem)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("game", nargs="*", help="default: every game that kicked off in the last five hours")
    ap.add_argument("--replay", action="store_true")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    bad = 0
    for g in a.game or in_progress():
        try:
            r = run(g, a.replay, a.write)
        except (OSError, ValueError, KeyError, IndexError) as e:       # one game's feed must not stop the others
            print(f"{g}: LIVE_CHECK_FAILED {type(e).__name__}: {e}")
            bad = 1
            continue
        print("\n".join(words(x) for x in r) if r else f"{g}: nothing new to check")
    return bad


if __name__ == "__main__":
    raise SystemExit(main())

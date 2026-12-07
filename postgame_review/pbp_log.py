"""Play-by-play log for the post-game learning loop: every play of every game, kept and refreshed.

Store (never overwritten; raw stays raw):

  data/historical/nflverse/pbp_<season>.parquet / play_by_play_2024.parquet
        completed seasons, the full nflverse release (2018-2025 committed).
  data/historical/pbp_log/<season>/wk<NN>/<game_id>.nflverse.parquet
        current season, one file per game, written the first time nflverse posts the game.
  data/historical/pbp_log/<season>/wk<NN>/<game_id>.espn.json.gz      raw ESPN summary (plays, win prob)
  data/historical/pbp_log/<season>/wk<NN>/<game_id>.espn.parquet      ESPN plays parsed to nflverse columns
        PROVISIONAL: same-day log for games nflverse has not posted yet (it posts overnight). No EPA,
        air yards or FTN charting. The loader drops it as soon as the nflverse file for that game exists.
  data/historical/nflverse/{ftn_charting,snaps,roster_weekly}_<season>_pulled_<ts>.parquet (+ provenance)
  data/historical/nflverse/games_pulled_<ts>.csv                       schedule, scores, closing lines, weather
  data/historical/pbp_log/COVERAGE.md / coverage.json                  what is logged, by week

    python -m postgame_review.pbp_log refresh [--season 2026] [--no-espn]
    python -m postgame_review.pbp_log backfill --seasons 2019 2021 2023 2025
    python -m postgame_review.pbp_log coverage

nflverse data is CC-BY 4.0 (FTN charting CC-BY-SA 4.0). ESPN's public site API is read once per finished game.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
NV = ROOT / "data/historical/nflverse"
LOG = ROOT / "data/historical/pbp_log"
REL = "https://github.com/nflverse/nflverse-data/releases/download"
GAMES_URL = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
ESPN_SUMMARY = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={eid}"
ESPN_TO_NV = {"WSH": "WAS", "LAR": "LA"}
UA = {"User-Agent": "nfl-matchup-database pbp_log"}

# every season we keep in full: file name per season (2024 kept its older name)
SEASON_FILES = {2018: "pbp_2018.parquet", 2019: "pbp_2019.parquet", 2020: "pbp_2020.parquet", 2021: "pbp_2021.parquet",
                2022: "pbp_2022.parquet", 2023: "pbp_2023.parquet", 2024: "play_by_play_2024.parquet", 2025: "pbp_2025.parquet"}
SIDE = {"ftn_charting": "ftn_charting/ftn_charting_{s}", "snaps": "snap_counts/snap_counts_{s}",
        "roster_weekly": "weekly_rosters/roster_weekly_{s}", "participation": "pbp_participation/pbp_participation_{s}"}


def _now_tag() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%MZ")


def _get(url: str, timeout: int = 300) -> bytes:
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()


def _prov(path: Path, url: str, raw: bytes, **extra) -> None:
    rec = {"file": str(path.relative_to(ROOT)), "source_url": url, "publisher": extra.pop("publisher", "nflverse (CC-BY 4.0; FTN charting CC-BY-SA 4.0)"),
           "pulled_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "sha256": hashlib.sha256(raw).hexdigest(),
           "written_by": "python -m postgame_review.pbp_log", **extra}
    Path(str(path).rsplit(".", 1)[0] + ".provenance.json").write_text(json.dumps(rec, indent=1) + "\n")


def newest(pattern: str, base: Path = NV) -> Path | None:
    fs = sorted(base.glob(pattern), key=lambda f: f.name)
    return fs[-1] if fs else None


# ---------------------------------------------------------------- schedule
def games(refresh: bool = False, season: int = 2026) -> pd.DataFrame:
    """Schedule, scores, closing spread/total, roof, wind, temp, ESPN event id. Past seasons from the committed
    games.csv; the current season from the newest saved pull (games_<season>_pulled_<ts>.csv, only that season)."""
    if refresh:
        raw = _get(GAMES_URL)
        g = pd.read_csv(io.BytesIO(raw), low_memory=False)
        cur = g[g.season == season].to_csv(index=False).encode()
        prev = newest(f"games_{season}_pulled_*.csv")
        if prev is None or prev.read_bytes() != cur:
            out = NV / f"games_{season}_pulled_{_now_tag()}.csv"
            out.write_bytes(cur)
            _prov(out, GAMES_URL, cur, publisher="nflverse nfldata (CC-BY 4.0)", season=season,
                  note="current-season rows only; scores fill in as games finish")
    base = pd.read_csv(NV / "games.csv", low_memory=False)
    f = newest(f"games_{season}_pulled_*.csv")
    if f is not None:
        base = pd.concat([base[base.season != season], pd.read_csv(f, low_memory=False)], ignore_index=True)
    return base


# ---------------------------------------------------------------- nflverse
def backfill(seasons) -> list[str]:
    done = []
    for s in seasons:
        out = NV / SEASON_FILES.get(s, f"pbp_{s}.parquet")
        if out.exists():
            done.append(f"{s}: already stored ({out.name})"); continue
        url = f"{REL}/pbp/play_by_play_{s}.parquet"
        raw = _get(url)
        out.write_bytes(raw)
        p = pd.read_parquet(out, columns=["game_id", "week"])
        _prov(out, url, raw, season=s, rows=len(p), games=int(p.game_id.nunique()), weeks_present=sorted(int(w) for w in p.week.unique()))
        done.append(f"{s}: {p.game_id.nunique()} games, {len(p)} plays -> {out.name}")
    return done


def log_nflverse_games(season: int) -> tuple[list[str], set]:
    """Split the current nflverse season release into one file per game; write only games not yet logged."""
    url = f"{REL}/pbp/play_by_play_{season}.parquet"
    raw = _get(url)
    p = pd.read_parquet(io.BytesIO(raw))
    new = []
    sched = games()
    sched = sched[(sched.season == season) & (sched.game_type == "REG")]
    for wk, gw in p.groupby("week"):
        wk = int(wk)
        d = LOG / str(season) / f"wk{wk:02d}"
        d.mkdir(parents=True, exist_ok=True)
        weekf = d / f"wk{wk:02d}.nflverse.parquet"
        if weekf.exists():
            continue
        if set(sched[sched.week == wk].game_id) <= set(gw.game_id) and len(sched[sched.week == wk]):
            # week complete: one file for the week (far smaller than one per game); per-game copies are then redundant
            gw.to_parquet(weekf, index=False, compression="zstd")
            new += sorted(set(gw.game_id) - nflverse_game_ids(season))
            for f in d.glob("*.nflverse.parquet"):
                if f != weekf:
                    f.unlink()
            continue
        for gid, g in gw.groupby("game_id"):
            out = d / f"{gid}.nflverse.parquet"
            if not out.exists():
                g.to_parquet(out, index=False, compression="zstd")
                new.append(gid)
    (LOG / str(season)).mkdir(parents=True, exist_ok=True)
    (LOG / str(season) / "nflverse_release.json").write_text(json.dumps({
        "source_url": url, "pulled_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "release_sha256": hashlib.sha256(raw).hexdigest(), "games_in_release": int(p.game_id.nunique()),
        "weeks_in_release": sorted(int(w) for w in p.week.unique()), "columns": len(p.columns)}, indent=1) + "\n")
    return new, set(p.game_id)


def nflverse_files(season: int) -> list[Path]:
    return sorted((LOG / str(season)).glob("wk*/*.nflverse.parquet"))


def nflverse_game_ids(season: int) -> set:
    ids = set()
    for f in nflverse_files(season):
        ids |= {f.name.split(".")[0]} if not f.name.startswith("wk") else set(pd.read_parquet(f, columns=["game_id"]).game_id)
    return ids


def pull_side(season: int) -> dict:
    """FTN charting, snap counts, weekly rosters, participation: a new dated file only when the release changed."""
    st = {}
    for name, rel in SIDE.items():
        url = f"{REL}/{rel.format(s=season)}.parquet"
        try:
            raw = _get(url)
        except Exception as e:  # 404 = nflverse has not posted it (2026 participation)
            st[name] = f"NOT REACHABLE: {url} ({type(e).__name__}: {str(e)[:60]})"; continue
        prev = newest(f"{name}_{season}_pulled_*.parquet", NV)
        h = hashlib.sha256(raw).hexdigest()
        if prev is not None and json.loads(Path(str(prev).rsplit(".", 1)[0] + ".provenance.json").read_text()).get("sha256") == h:
            st[name] = f"unchanged ({prev.name})"; continue
        out = NV / f"{name}_{season}_pulled_{_now_tag()}.parquet"
        out.write_bytes(raw)
        d = pd.read_parquet(out)
        wk = sorted(int(w) for w in d.week.dropna().unique()) if "week" in d else []
        _prov(out, url, raw, season=season, rows=len(d), weeks_present=wk)
        st[name] = f"new {out.name} (weeks {wk[0] if wk else '-'}-{wk[-1] if wk else '-'})"
    return st


# ---------------------------------------------------------------- ESPN provisional log
NAME = r"([A-Z][A-Za-z]?\.\s?(?:St\.\s)?[A-Z][a-zA-Z'\-]+(?:\s(?:Jr|Sr|II|III|IV)\b\.?)?)"
RE_PASS = re.compile(NAME + r" pass (?:(incomplete) )?(short|deep)?\s?(left|middle|right)?(?: (?:to|intended for) " + NAME + r")?")
RE_SUM_PASS = re.compile(r"^([A-Z][\w'\.\- ]+?) \d+ Yd pass from ([A-Z][\w'\.\- ]+?) \(")
RE_SUM_RUN = re.compile(r"^([A-Z][\w'\.\- ]+?) \d+ Yd (?:Run|run) ")
# accepted fouls that replay the down: nflverse logs these plays as no_play (no target, no carry)
RE_REPLAY_FOUL = re.compile(r"PENALTY on [^,]+, (?:Defensive Pass Interference|Offensive Pass Interference|Illegal Contact|"
                            r"Defensive Holding|Offensive Holding|Illegal Use of Hands|Illegal Formation|Illegal Shift|"
                            r"Ineligible Downfield Pass|Illegal Block Above the Waist|Defensive Offside|Neutral Zone Infraction|Encroachment)", re.I)
RE_SACK = re.compile(NAME + r" sacked")
RE_SCR = re.compile(NAME + r" scrambles")
RE_RUSH = re.compile(r"^(?:\([^)]*\)\s*)*" + NAME + r" (?:up the middle|left|right|scrambles|kneels|to |for |\w+ (?:end|tackle|guard))")
RE_YDS = re.compile(r"for (-?\d+) yards?|for no gain")


def _clock_secs(period: int, clock: str) -> float:
    try:
        m, s = clock.split(":")
        left = int(m) * 60 + int(s)
    except Exception:
        left = 0
    return max(0, (4 - min(period, 4)) * 900) + left if period <= 4 else left


def _abbr(full: str) -> str:
    """'Rome Odunze' -> 'R.Odunze' (the play-text style both ESPN and nflverse use)."""
    w = full.strip().split()
    return f"{w[0][0]}.{' '.join(w[1:])}" if len(w) > 1 else full


def parse_espn(js: dict, game_id: str, season: int, week: int, home: str, away: str, idmap: dict) -> pd.DataFrame:
    teams = {c["team"]["id"]: ESPN_TO_NV.get(c["team"]["abbreviation"], c["team"]["abbreviation"])
             for c in js["header"]["competitions"][0]["competitors"]}
    wp = {w["playId"]: w["homeWinPercentage"] for w in js.get("winprobability", [])}
    rows = []
    for dr in js.get("drives", {}).get("previous", []):
        for pl in dr.get("plays", []):
            t, txt = pl["type"]["text"], re.sub(r"^\(\d+:\d+\)\s*", "", (pl.get("text") or "").strip())
            raw_txt = txt
            if "REVERSED" in txt:                     # replay reversal: the ruling after the review is what counted
                txt = txt.rsplit("REVERSED.", 1)[-1].strip()
            txt = re.sub(r"[A-Z][\w\.'\- ]{1,30} reported in as eligible\.\s*", "", txt).strip()
            pos = teams.get(((pl.get("start") or {}).get("team") or {}).get("id")) or teams.get((dr.get("team") or {}).get("id"))
            if pos is None:
                continue
            de = home if pos == away else away
            sm = RE_SUM_PASS.search(txt) or RE_SUM_RUN.search(txt)   # scoring-summary style text: full names
            if sm:
                txt = (f"{_abbr(sm.group(2))} pass short to {_abbr(sm.group(1))} for {pl.get('statYardage', 0)} yards, TOUCHDOWN"
                       if sm.re is RE_SUM_PASS else f"{_abbr(sm.group(1))} up the middle for {pl.get('statYardage', 0)} yards, TOUCHDOWN")
            is_pass = t in ("Pass Reception", "Pass Incompletion", "Passing Touchdown", "Pass Interception Return", "Interception Return Touchdown", "Sack", "Sack Opp Fumble Recovery") or " pass " in txt or " sacked" in txt
            is_rush = (t in ("Rush", "Rushing Touchdown") or t.startswith("Fumble")) and not is_pass
            foul = RE_REPLAY_FOUL.search(txt)
            no_play = t == "Penalty" or "No Play" in txt or (foul is not None and "declined" not in txt[foul.start():foul.start() + 120].lower())
            # ESPN folds the try into the touchdown's text: the TD play itself is not a two-point attempt
            if "Touchdown" in t and "TWO-POINT" in txt.upper():
                txt = txt[:txt.upper().index("TWO-POINT")].strip()
            two = "TWO-POINT" in txt.upper() or "two-point" in t.lower()
            ytxt = RE_YDS.search(txt)
            yds = 0.0 if (ytxt is None or ytxt.group(1) is None) else float(ytxt.group(1))
            r = dict(game_id=game_id, season=season, week=week, season_type="REG", home_team=home, away_team=away,
                     posteam=pos, defteam=de, play_id=int(pl["id"][-6:]) if str(pl["id"])[-6:].isdigit() else np.nan,
                     espn_play_id=pl["id"], qtr=pl.get("period", {}).get("number"), desc=raw_txt, espn_type=t,
                     play_type="no_play" if no_play else ("qb_kneel" if " kneels" in txt else ("pass" if is_pass else ("run" if is_rush else t.lower()))),
                     two_point_attempt=int(two),
                     yards_gained=0.0 if no_play else (yds if ytxt is not None and (is_pass or is_rush) else float(pl.get("statYardage", yds) or 0)),
                     yardline_100=(pl.get("start") or {}).get("yardsToEndzone"))
            r["game_seconds_remaining"] = _clock_secs(r["qtr"] or 1, (pl.get("clock") or {}).get("displayValue", "0:00"))
            hs, as_ = pl.get("homeScore", 0), pl.get("awayScore", 0)
            r["posteam_score_post"], r["defteam_score_post"] = (hs, as_) if pos == home else (as_, hs)
            r["score_differential"] = np.nan  # pre-snap, filled below from the previous row
            hw = wp.get(pl["id"])
            r["wp"] = np.nan if hw is None else (hw if pos == home else 1 - hw)
            sack = int(" sacked" in txt)
            m = RE_PASS.search(txt) if is_pass and not sack else None
            scr = RE_SCR.search(txt) if not is_pass else None
            r.update(pass_attempt=int(is_pass and not no_play), rush_attempt=int(is_rush and not no_play and " kneels" not in txt), sack=sack,
                     qb_dropback=int(is_pass and not no_play) or int(bool(scr)), qb_scramble=int(bool(scr)),
                     complete_pass=int(t in ("Pass Reception", "Passing Touchdown") or (m is not None and m.group(1) is None and m.group(5) is not None and "INTERCEPT" not in txt.upper())),
                     interception=int("INTERCEPTED" in txt.upper()), touchdown=int("TOUCHDOWN" in txt.upper() and not no_play),
                     fumble_lost=int("FUMBLE" in txt.upper() and "RECOVERED by " + de in txt))
            r["pass_touchdown"] = int(r["touchdown"] and is_pass and not r["interception"])
            r["rush_touchdown"] = int(r["touchdown"] and is_rush)
            passer = (m.group(1) if m else None) or (RE_SACK.search(txt).group(1) if sack and RE_SACK.search(txt) else None)
            recv = m.group(5) if m else None
            rusher = None
            if is_rush:
                mr = scr or RE_RUSH.search(txt)
                rusher = mr.group(1) if mr else None
            r["pass_length"], r["pass_location"] = (m.group(3), m.group(4)) if m else (None, None)
            for role, nm in (("passer", passer), ("receiver", recv), ("rusher", rusher)):
                nm = nm.strip().rstrip(".") if nm else None
                r[f"{role}_player_name"] = nm
                r[f"{role}_player_id"] = (idmap.get((pos, nm)) or idmap.get((pos, re.sub(r"\s(?:Jr|Sr|II|III|IV)\.?$", "", nm)))) if nm else None
            r["td_player_id"] = (r["receiver_player_id"] if r["pass_touchdown"] else r["rusher_player_id"] if r["rush_touchdown"] else None)
            rows.append(r)
    d = pd.DataFrame(rows)
    if d.empty:
        return d
    pre = d.groupby("game_id")[["posteam_score_post", "defteam_score_post"]].shift(1)
    # score_differential is pre-snap from the offense's view: use the previous play's score in this team's orientation
    hs = np.where(d.posteam == d.home_team, d.posteam_score_post, d.defteam_score_post)
    as_ = np.where(d.posteam == d.home_team, d.defteam_score_post, d.posteam_score_post)
    hs_pre, as_pre = pd.Series(hs).shift(1).fillna(0).values, pd.Series(as_).shift(1).fillna(0).values
    d["score_differential"] = np.where(d.posteam == d.home_team, hs_pre - as_pre, as_pre - hs_pre)
    for c in ("epa", "air_yards", "pass_oe"):
        d[c] = np.nan
    d["source"] = "espn_provisional"
    del pre
    return d


def _name_map(season: int) -> dict:
    """(team, 'J.Smith') -> gsis id from every play nflverse has already logged this season, plus rosters."""
    m = {}
    for f in nflverse_files(season):
        p = pd.read_parquet(f, columns=["posteam", "passer_player_name", "passer_player_id", "receiver_player_name",
                                        "receiver_player_id", "rusher_player_name", "rusher_player_id"])
        for role in ("passer", "receiver", "rusher"):
            for t, n, i in p[["posteam", f"{role}_player_name", f"{role}_player_id"]].dropna().drop_duplicates().itertuples(index=False):
                m[(t, n)] = i
    rw = newest(f"roster_weekly_{season}_pulled_*.parquet") or newest(f"roster_weekly_{season}*.parquet")
    if rw is not None:
        r = pd.read_parquet(rw, columns=["team", "first_name", "last_name", "gsis_id"]).dropna().drop_duplicates()
        for t, fn, ln, i in r.itertuples(index=False):
            m.setdefault((t, f"{fn[0]}.{ln}"), i)
    return m


def log_espn(season: int, have_nflverse: set, g: pd.DataFrame) -> list[str]:
    """Finished games nflverse has not posted: save the ESPN summary raw + parsed. Never re-pulls a saved game."""
    out = []
    idmap = _name_map(season)
    sched = g[(g.season == season) & (g.game_type == "REG")]
    today = datetime.now(timezone.utc).date().isoformat()
    for r in sched.itertuples():
        if r.game_id in have_nflverse or str(r.gameday) > today or pd.isna(r.espn):
            continue
        d = LOG / str(season) / f"wk{int(r.week):02d}"
        rawf = d / f"{r.game_id}.espn.json.gz"
        if rawf.exists():
            continue
        try:
            js = json.loads(_get(ESPN_SUMMARY.format(eid=int(r.espn)), timeout=60))
        except Exception as e:
            out.append(f"{r.game_id}: ESPN not reachable ({type(e).__name__})"); continue
        status = js["header"]["competitions"][0]["status"]["type"]
        if not status.get("completed"):
            if status.get("state") == "in":
                # in progress: a working copy of the plays so far (replaced each pull; the final log is kept for good)
                d.mkdir(parents=True, exist_ok=True)
                lp = parse_espn(js, r.game_id, season, int(r.week), r.home_team, r.away_team, idmap)
                lp.to_parquet(d / f"{r.game_id}.espn_live.parquet", index=False, compression="zstd")
                q = js["header"]["competitions"][0]["status"]
                out.append(f"{r.game_id}: LIVE, {len(lp)} plays logged so far (Q{q.get('period')} {q.get('displayClock')})")
            else:
                out.append(f"{r.game_id}: not started ({status.get('name')})")
            continue
        d.mkdir(parents=True, exist_ok=True)
        rawf.write_bytes(gzip.compress(json.dumps(js).encode()))
        p = parse_espn(js, r.game_id, season, int(r.week), r.home_team, r.away_team, idmap)
        p.to_parquet(d / f"{r.game_id}.espn.parquet", index=False, compression="zstd")
        (d / f"{r.game_id}.espn_live.parquet").unlink(missing_ok=True)
        named = p[p.play_type.isin(["pass", "run"])]
        miss = int((named.play_type.eq("run") & named.rusher_player_id.isna()).sum() + (named.play_type.eq("pass") & named.sack.eq(0) & named.receiver_player_name.notna() & named.receiver_player_id.isna()).sum())
        out.append(f"{r.game_id}: ESPN provisional, {len(named)} pass/run plays, {miss} with an unmatched player")
    return out


# ---------------------------------------------------------------- loader used by the loop
def load_season(season: int, columns=None) -> pd.DataFrame:
    """Every logged play of a season. Completed seasons: the full nflverse file. Current season: per-game nflverse
    files, plus ESPN provisional plays for games nflverse has not posted yet (marked source='espn_provisional')."""
    if season in SEASON_FILES and (NV / SEASON_FILES[season]).exists():
        cols = None if columns is None else [c for c in columns if c != "source"]
        return pd.read_parquet(NV / SEASON_FILES[season], columns=cols).assign(source="nflverse")
    base = LOG / str(season)
    nv = nflverse_files(season)
    have = nflverse_game_ids(season)
    es = [f for f in sorted(base.glob("wk*/*.espn.parquet")) if f.name.split(".")[0] not in have]
    parts = []
    for f in nv + es:
        x = pd.read_parquet(f)
        if columns is not None:
            x = x.reindex(columns=[c for c in columns if c != "source"])
        parts.append(x.assign(source="nflverse" if ".nflverse." in f.name else "espn_provisional"))
    if not parts:
        old = newest(f"pbp_{season}_w1_*_pulled_*.parquet")
        if old is None:
            raise FileNotFoundError(f"no play-by-play logged for {season}; run python -m postgame_review.pbp_log refresh --season {season}")
        return pd.read_parquet(old, columns=None if columns is None else [c for c in columns if c != "source"]).assign(source="nflverse")
    return pd.concat(parts, ignore_index=True)


def side_file(name: str, season: int) -> Path | None:
    """Newest pulled side file (ftn_charting / snaps / roster_weekly), else the older fixed-name file."""
    legacy = {"ftn_charting": NV / f"charting/ftn_charting_{season}.parquet", "snaps": NV / f"snaps_{season}.parquet",
              "roster_weekly": NV / f"roster_weekly_{season}.parquet"}
    f = newest(f"{name}_{season}_pulled_*.parquet")
    if f is None and name == "snaps":
        f = newest(f"snaps_{season}_w1_*_pulled_*.parquet")
    return f or (legacy.get(name) if legacy.get(name) and legacy[name].exists() else None)


# ---------------------------------------------------------------- coverage
def coverage(season_from: int = 2018, current: int = 2026) -> dict:
    g = games()
    g = g[g.game_type == "REG"]
    rep = {"written_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "seasons": {}, "current": {}}
    for s in range(season_from, current):
        f = NV / SEASON_FILES.get(s, f"pbp_{s}.parquet")
        if f.exists():
            p = pd.read_parquet(f, columns=["game_id", "season_type"])
            n = p[p.season_type == "REG"].game_id.nunique()
            rep["seasons"][s] = {"file": f.name, "reg_games": int(n), "scheduled": int((g.season == s).sum()),
                                 "all_games_incl_post": int(p.game_id.nunique()), "plays": len(p)}
        else:
            rep["seasons"][s] = {"file": None}
    sched = g[g.season == current]
    base = LOG / str(current)
    ftn = side_file("ftn_charting", current)
    ftn_g = set(pd.read_parquet(ftn, columns=["nflverse_game_id"]).nflverse_game_id) if ftn else set()
    sn = side_file("snaps", current)
    sn_g = set(pd.read_parquet(sn, columns=["game_id"]).game_id) if sn else set()
    nv_all = nflverse_game_ids(current)
    for w, x in sched.groupby("week"):
        played = x[x.home_score.notna()]
        nv = nv_all & set(x.game_id)
        es = {f.name.split(".")[0] for f in base.glob(f"wk{int(w):02d}/*.espn.parquet")} - nv
        if len(played) == 0 and not nv and not es:
            continue
        ids = set(x.game_id)
        rep["current"][int(w)] = {"scheduled": len(x), "final": len(played), "nflverse": len(nv & ids), "espn_provisional": len(es & ids),
                                  "missing": sorted(set(played.game_id) - nv - es), "ftn_charting": len(ftn_g & ids), "snaps": len(sn_g & ids)}
    from . import pfr_adv
    pfr = pfr_adv.coverage_rows(range(season_from, current + 1))
    pfr_cur = (pfr[-1].get("def") or {}).get("games_by_week", {})
    for w, v in rep["current"].items():
        v["pfr_adv"] = pfr_cur.get(int(w), 0)
    rep["pfr_advstats"] = pfr
    rep["files"] = {"ftn_charting": ftn.name if ftn else None, "snaps": sn.name if sn else None}
    LOG.mkdir(parents=True, exist_ok=True)
    (LOG / "coverage.json").write_text(json.dumps(rep, indent=1, default=str) + "\n")
    L = [f"# Play-by-play log coverage ({rep['written_utc']})", "",
         "Written by `python -m postgame_review.pbp_log coverage`. Loader: `postgame_review.pbp_log.load_season(season)`.", "",
         "## Completed seasons (full nflverse files)", "", "| season | file | regular-season games logged / scheduled | plays (incl. playoffs) |", "|---|---|---|---|"]
    for s, v in rep["seasons"].items():
        L.append(f"| {s} | {v.get('file') or 'NOT STORED'} | {v.get('reg_games', 0)} / {v.get('scheduled', '-')} | {v.get('plays', 0):,} |")
    L += ["", f"## {current} by week", "", "| week | scheduled | final | nflverse | ESPN provisional | missing | FTN charting | snap counts | PFR adv |", "|---|---|---|---|---|---|---|---|---|"]
    for w, v in rep["current"].items():
        L.append(f"| {w} | {v['scheduled']} | {v['final']} | {v['nflverse']} | {v['espn_provisional']} | {', '.join(v['missing']) or '-'} | {v['ftn_charting']} | {v['snaps']} | {v.get('pfr_adv', 0)} |")
    L += ["", "ESPN provisional = parsed from ESPN's play log the same night; no EPA, air yards or FTN charting until nflverse posts the game (usually overnight), then the nflverse file replaces it automatically.",
          "PFR adv = games with Pro Football Reference advanced stats (nflverse `pfr_advstats`: yards after contact, broken tackles, per-defender coverage allowed, missed tackles). Usually posted 1-2 days after the game.",
          f"Not reachable: nflverse `pbp_participation_{current}` (404, not published), so {current} has no per-play coverage/route/pressure charting. 2023-2025 participation is stored under `data/historical/nflverse/charting/`."]
    L += ["", "## Pro Football Reference advanced stats (one row per player per game)", "",
          "Loader: `postgame_review.pfr_adv` (`offense_games`, `defense_games`, `team_defense_games`). Files: `data/historical/nflverse/pfr_advstats/`.", "",
          "| season | rushing (contact yds, broken tackles) | receiving (broken tackles, drops) | defense (coverage allowed, missed tackles) | passing |", "|---|---|---|---|---|"]
    for r in pfr:
        cell = lambda k: "NOT STORED" if not r.get(k) else f"{r[k]['games']} games, wk1-{r[k]['max_week']}"
        L.append(f"| {r['season']} | {cell('rush')} | {cell('rec')} | {cell('def')} | {cell('pass')} |")
    (LOG / "COVERAGE.md").write_text("\n".join(L) + "\n")
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("refresh"); r.add_argument("--season", type=int, default=2026); r.add_argument("--no-espn", action="store_true")
    b = sub.add_parser("backfill"); b.add_argument("--seasons", type=int, nargs="+", required=True)
    sub.add_parser("coverage")
    a = ap.parse_args(argv)
    if a.cmd == "backfill":
        print("\n".join(backfill(a.seasons)))
    elif a.cmd == "refresh":
        g = games(refresh=True)
        new, have = log_nflverse_games(a.season)
        print(f"nflverse: {len(new)} new games logged ({', '.join(new[:20])}{' ...' if len(new) > 20 else ''})")
        for k, v in pull_side(a.season).items():
            print(f"{k}: {v}")
        from . import pfr_adv
        for k, v in pfr_adv.refresh(a.season).items():
            print(f"{k}: {v}")
        if not a.no_espn:
            for line in log_espn(a.season, have, g):
                print(line)
    rep = coverage(current=getattr(a, "season", 2026))
    for w, v in rep["current"].items():
        print(f"wk{w}: {v['final']}/{v['scheduled']} final, nflverse {v['nflverse']}, espn {v['espn_provisional']}, missing {v['missing'] or '-'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

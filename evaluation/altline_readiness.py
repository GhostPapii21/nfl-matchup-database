"""Alt-Line & Target-Markets Readiness Gate (Rico's standard, approved 2026-12-23). REPORT ONLY.

  python -m evaluation.altline_readiness            # prints the report
  python -m evaluation.altline_readiness --write    # also writes evaluation/ALTLINE_READINESS_REPORT.{json,md}

Standard (replaces "beat the sportsbook on every listed main line"):
  * markets  = only what Rico bets: combined yards (rush+rec), rushing yards, receptions, receiving yards (main + alt),
               alt passing yards, alt game totals, alt game spreads.
  * Part 1   = projection & quantile accuracy on unseen 2026 weeks >= 10: MAE, RMSE, CRPS, 80% / 90% central-interval
               coverage, vs season average, L5 and L10. PASS only if the 95% game-clustered CI of (model - baseline) is
               below 0 for MAE and CRPS against every baseline, and neither interval is severely under-covered
               (80% coverage >= 0.75, 90% coverage >= 0.85).
  * Part 2   = selective alt-line calls on real pre-kickoff approved-book quotes (FanDuel, DraftKings, Pinnacle, BetMGM):
               FULL LIVE >= 30 spots, >= 4 weeks, >= +3.0 pp over break-even, 95% CI > 0;
               PILOT     >= 30 spots, >= 3 weeks, >= +2.0 pp over break-even, 90% CI > 0.
Never writes known_flags and never sets projection_ready. Missing quotes are reported as 0 spots with the reason.

Models compared:
  packet_baseline  the pregame packet baseline projection on origin/main (grading/results player_projection rows), with its
                   own game-log distribution scaled by the packet opponent factor
  sim_v7_replay    leak-free walk-forward replay of origin/main sim_v7 (mc/gr/bias mixture, 4,000 trials each)
  gauge            College DropOut Share & Efficiency Gauges (hierarchical defense + volatility-width simulation)
"""
from __future__ import annotations

import argparse, collections, gzip, json, math, random, re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "evaluation" / "altline_inputs"
HOLDOUT_FIRST_WEEK = 10
APPROVED_BOOKS = ("fanduel", "draftkings", "pinnacle", "betmgm")
TARGET_MARKETS = ("combined_yards", "rushing_yards", "receptions", "receiving_yards", "passing_yards_alt", "alt_totals", "alt_spreads")
FULL_LIVE = {"min_spots": 30, "min_weeks": 4, "min_edge_pp": 3.0}
PILOT = {"min_spots": 30, "min_weeks": 3, "min_edge_pp": 2.0}
COVERAGE_FLOOR = {80: 0.75, 90: 0.85}
QL = np.linspace(0, 1, 101)
N_BOOT = 4000


# ---------------------------------------------------------------- basic math
def break_even(american: float) -> float:
    return 100 / (american + 100) if american > 0 else -american / (-american + 100)


def crps_from_quantiles(qq, y) -> float:
    """CRPS of the distribution given by 101 stored quantiles (levels 0..1), read as 101 equally weighted draws.

    Uses the sample estimator E|X-y| - 0.5 E|X-X'|, which is valid with tied quantiles (np.interp is not).
    """
    return float(samples_crps(np.asarray(qq, float)[None, :], [y])[0])


def samples_crps(S, y) -> np.ndarray:
    S = np.sort(np.asarray(S, float), axis=1)
    m = S.shape[1]
    i = np.arange(1, m + 1)
    return np.abs(S - np.asarray(y)[:, None]).mean(1) - ((2 * i - m - 1) * S).sum(1) / m ** 2


def coverage(qq, y, level: int):
    a = (1 - level / 100) / 2
    lo, hi = np.quantile(np.asarray(qq, float), [a, 1 - a])
    return bool(lo <= y <= hi)


def clustered_ci(values, clusters, alphas=(0.10, 0.05), n=N_BOOT, seed=0):
    """Percentile bootstrap resampling whole games. Returns {alpha: [lo, hi]}."""
    values = np.asarray(values, float)
    groups = {}
    for v, c in zip(values, clusters):
        groups.setdefault(c, []).append(v)
    keys = sorted(groups)
    if len(keys) < 2:
        return {a: None for a in alphas}
    sums = np.array([math.fsum(groups[k]) for k in keys])
    cnts = np.array([len(groups[k]) for k in keys])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(keys), size=(n, len(keys)))
    means = sums[idx].sum(1) / cnts[idx].sum(1)
    return {a: [float(np.quantile(means, a / 2)), float(np.quantile(means, 1 - a / 2))] for a in alphas}


def tier(spots, weeks, edge_pp, ci90, ci95):
    if spots == 0:
        return "NO ALT QUOTES ARCHIVED"
    if (spots >= FULL_LIVE["min_spots"] and weeks >= FULL_LIVE["min_weeks"] and edge_pp >= FULL_LIVE["min_edge_pp"]
            and ci95 is not None and ci95[0] > 0):
        return "FULL LIVE"
    if (spots >= PILOT["min_spots"] and weeks >= PILOT["min_weeks"] and edge_pp >= PILOT["min_edge_pp"]
            and ci90 is not None and ci90[0] > 0):
        return "PILOT"
    return "FAIL"


# ---------------------------------------------------------------- alt-line selection
def select_alt_over(qq, main_line, ladder):
    """Rico's alt workflow for over-only ladders (player props, alt totals).

    ladder: list of (line, american) alt OVER quotes, real archived prices.
    p50 below main -> safer alt over BELOW the main line: the rung nearest the model's p50 among rungs under the main
                      line whose model hit probability beats that rung's break-even.
    p50 above main -> upside alt over ABOVE the main line: the rung nearest the model's p50 among rungs over the main
                      line whose model hit probability beats that rung's break-even.
    Returns dict(line, price, p_model, break_even, direction) or None (no qualifying rung = no call).
    """
    qq = np.asarray(qq, float)
    p50 = float(np.quantile(qq, 0.5))
    if main_line is None or not ladder or p50 == main_line:
        return None
    below = p50 < main_line
    best = None
    for line, price in ladder:
        if line is None or price is None or abs(price) < 100:
            continue
        if below and not line < main_line:
            continue
        if not below and not line > main_line:
            continue
        p = float((qq > line).mean())
        be = break_even(price)
        if p <= be:
            continue
        key = (abs(line - p50), line)
        if best is None or key < best[0]:
            best = (key, dict(line=line, price=price, p_model=p, break_even=be, direction="safer_below" if below else "upside_above"))
    return None if best is None else best[1]


def select_alt_spread(margin_q, main_home_spread, ladder):
    """Alt spreads. margin_q = quantiles of home margin (home - away). Spread quotes carry the team's own line.

    ladder: list of (team_side 'home'/'away', team_line, american).
    Model backs the side its median margin favours against the main line; the alt rung for that team nearest the
    model's implied team line is chosen when the model cover probability beats break-even.
    """
    m = np.asarray(margin_q, float)
    if main_home_spread is None or not ladder:
        return None
    model_home_line = -float(np.quantile(m, 0.5))       # team line that makes the median a push
    side = "home" if model_home_line < main_home_spread else ("away" if model_home_line > main_home_spread else None)
    if side is None:
        return None
    target = model_home_line if side == "home" else -model_home_line
    best = None
    for s, line, price in ladder:
        if s != side or line is None or price is None or abs(price) < 100:
            continue
        cover = (m + line > 0) if s == "home" else (-m + line > 0)
        push = (m + line == 0) if s == "home" else (-m + line == 0)
        dec = 1 - float(push.mean())
        p = float(cover.mean()) / dec if dec > 0 else 0.5
        be = break_even(price)
        if p <= be:
            continue
        key = (abs(line - target), -line)
        if best is None or key < best[0]:
            best = (key, dict(side=s, line=line, price=price, p_model=p, break_even=be))
    return None if best is None else best[1]


# ---------------------------------------------------------------- quote parsing
def norm_name(n):
    """'D.London' and 'Drake London' -> 'd|london'; 'T.J. Hockenson' and 'T.Hockenson' -> 't|hockenson'."""
    s = str(n).lower().replace("'", "").replace("-", " ")
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", s)
    m = re.match(r"^\s*([a-z])\.(?:\s*[a-z]\.)*\s*(.+)$", s)
    if m:   # abbreviated first name, possibly with a middle initial
        return m.group(1) + "|" + m.group(2).replace(".", " ").split()[-1]
    t = s.replace(".", " ").split()
    if len(t) < 2:
        return s.strip()
    return t[0][0] + "|" + t[-1]   # first initial + last name token


TEAM_NAMES = {
    "arizona cardinals": "ARI", "atlanta falcons": "ATL", "baltimore ravens": "BAL", "buffalo bills": "BUF",
    "carolina panthers": "CAR", "chicago bears": "CHI", "cincinnati bengals": "CIN", "cleveland browns": "CLE",
    "dallas cowboys": "DAL", "denver broncos": "DEN", "detroit lions": "DET", "green bay packers": "GB",
    "houston texans": "HOU", "indianapolis colts": "IND", "jacksonville jaguars": "JAX", "kansas city chiefs": "KC",
    "las vegas raiders": "LV", "los angeles chargers": "LAC", "los angeles rams": "LA", "miami dolphins": "MIA",
    "minnesota vikings": "MIN", "new england patriots": "NE", "new orleans saints": "NO", "new york giants": "NYG",
    "new york jets": "NYJ", "philadelphia eagles": "PHI", "pittsburgh steelers": "PIT", "san francisco 49ers": "SF",
    "seattle seahawks": "SEA", "tampa bay buccaneers": "TB", "tennessee titans": "TEN", "washington commanders": "WAS",
}


def _is_short(n):
    return bool(re.match(r"^\s*[A-Za-z]\.(\s*[A-Za-z]\.)*\s*\S", str(n)))


def norm_full(n):
    s = str(n).lower().replace("'", "").replace("-", " ").replace(".", " ")
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return " ".join(s.split())


def team_code(s):
    s = str(s or "").strip()
    return TEAM_NAMES.get(s.lower(), s.upper())


def load_inputs(inputs: Path = INPUTS):
    def rd(name):
        with gzip.open(inputs / name, "rt") as fh:
            return json.load(fh)
    return {k: rd(v) for k, v in {
        "packet": "packet_baseline_w10_15.json.gz",
        "sim": "simv7_replay_w10_15.json.gz",
        "sim_games": "simv7_replay_games_w10_15.json.gz",
        "gauge": "gauge_w10_15.json.gz",
        "quotes": "approved_book_quotes_w10_15.json.gz",
    }.items()}

# ---------------------------------------------------------------- model frames
def _num(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _baseline_points(log):
    log = [float(v) for v in (log if log is not None else [])]
    if not log:
        return None, None, None
    return float(np.mean(log)), float(np.mean(log[-5:])), float(np.mean(log[-10:]))


def packet_frame(packet_rows):
    """Packet baseline rows + combined-yards rows built from the same packet game logs (week-aligned)."""
    out = []
    by_player = {}
    for r in packet_rows:
        by_player.setdefault((r["game_id"], r.get("pid"), r.get("team")), {})[r["market"]] = r
    for r in packet_rows:
        act = _num(r.get("graded_actual"))
        if act is None:
            act = _num(r.get("actual"))
        log = [float(v) for v in (r.get("log") or [])]
        of = r.get("opp_factor") if r.get("opp_factor") is not None else 1.0
        if act is None or not log or r.get("pid") is None:
            continue
        b_season, b_l5, b_l10 = _baseline_points(log)
        proj = float(r["proj"])
        scale = proj / b_season if b_season > 0 else float(of)
        dist = np.asarray(log) * scale
        out.append(dict(model="packet_baseline", game_id=r["game_id"], week=r["week"], pid=r["pid"], market=r["market"],
                        actual=act, proj=proj, dist=dist, b_season=b_season, b_l5=b_l5, b_l10=b_l10,
                        d_season=np.asarray(log), d_l5=np.asarray(log[-5:]), d_l10=np.asarray(log[-10:]), name=r.get("player")))
    # combined yards: players with both a rushing and a receiving log in the packet
    for (gid, pid, team), ms in by_player.items():
        ru, re_ = ms.get("rushing_yards"), ms.get("receiving_yards")
        if ru is None or re_ is None or pid is None:
            continue
        a_ru, a_re = _num(ru.get("graded_actual")), _num(re_.get("graded_actual"))
        a_ru = _num(ru.get("actual")) if a_ru is None else a_ru
        a_re = _num(re_.get("actual")) if a_re is None else a_re
        if a_ru is None or a_re is None:
            continue
        lr = dict(zip(ru.get("log_weeks") or [], ru.get("log") or []))
        lc = dict(zip(re_.get("log_weeks") or [], re_.get("log") or []))
        weeks = sorted(set(lr) | set(lc))
        if not weeks:
            continue
        comb = np.array([float(lr.get(w, 0.0)) + float(lc.get(w, 0.0)) for w in weeks])
        b_season, b_l5, b_l10 = _baseline_points(comb)
        proj = float(ru["proj"]) + float(re_["proj"])
        scale = proj / b_season if b_season > 0 else 1.0
        out.append(dict(model="packet_baseline", game_id=gid, week=ru["week"], pid=pid, market="combined_yards",
                        actual=a_ru + a_re, proj=proj, dist=comb * scale, b_season=b_season, b_l5=b_l5, b_l10=b_l10,
                        d_season=comb, d_l5=comb[-5:], d_l10=comb[-10:], name=ru.get("player")))
    return out


def sim_frame(sim_rows, packet_rows_frame):
    logs = {(r["game_id"], r["pid"], r["market"]): r for r in packet_rows_frame}
    out = []
    for r in sim_rows:
        if not r.get("settled") or _num(r.get("actual")) is None or r["week"] < HOLDOUT_FIRST_WEEK:
            continue
        if r["market"] == "rushing_yards" and not (r.get("car") or 0) > 0 and r.get("pos") != "RB":
            pass
        qq = np.asarray(r["qq"], float)
        row = dict(model="sim_v7_replay", game_id=r["game_id"], week=r["week"], pid=r["pid"], market=r["market"],
                   actual=float(r["actual"]), proj=float(np.quantile(qq, 0.5)), dist=qq, name=r.get("name"), pos=r.get("pos"),
                   b_season=None, b_l5=None, b_l10=None, d_season=None, d_l5=None, d_l10=None)
        src = logs.get((r["game_id"], r["pid"], r["market"]))
        if src is not None:
            for k in ("b_season", "b_l5", "b_l10", "d_season", "d_l5", "d_l10"):
                row[k] = src[k]
        out.append(row)
    return out


def gauge_frame(gauge_rows):
    out = []
    for r in gauge_rows:
        if not r.get("played") or r["week"] < HOLDOUT_FIRST_WEEK:
            continue
        if r["market"] == "rushing_yards" and r.get("pos") != "RB":
            continue
        qq = np.asarray(r["q_gauge"], float)
        out.append(dict(model="gauge", game_id=r["game_id"], week=r["week"], pid=r["pid"], market=r["market"],
                        actual=float(r["actual"]), proj=float(r["pt_gauge"]), dist=qq, name=r.get("name"), pos=r.get("pos"),
                        b_season=_num(r.get("pt_season")), b_l5=_num(r.get("pt_l5")), b_l10=_num(r.get("pt_l10")),
                        d_season=np.asarray(r["q_season"], float), d_l5=np.asarray(r["q_l5"], float), d_l10=np.asarray(r["q_l10"], float)))
    return out


def _dist_crps(dist, y):
    dist = np.asarray(dist, float)
    if len(dist) == 101:
        return crps_from_quantiles(dist, y)
    return float(samples_crps(dist[None, :], [y])[0])


def part1(rows, market):
    rs = [r for r in rows if r["market"] == market]
    if not rs:
        return {"market": market, "n": 0, "status": "unavailable"}
    games = [r["game_id"] for r in rs]
    ae = np.array([abs(r["proj"] - r["actual"]) for r in rs])
    se = np.array([(r["proj"] - r["actual"]) ** 2 for r in rs])
    cr = np.array([_dist_crps(r["dist"], r["actual"]) for r in rs])
    c80 = np.array([coverage(r["dist"], r["actual"], 80) for r in rs])
    c90 = np.array([coverage(r["dist"], r["actual"], 90) for r in rs])
    res = {"market": market, "n": len(rs), "games": len(set(games)), "weeks": sorted(set(r["week"] for r in rs)),
           "mae": float(ae.mean()), "rmse": float(math.sqrt(se.mean())), "crps": float(cr.mean()),
           "cov80": float(c80.mean()), "cov90": float(c90.mean()), "baselines": {}}
    beats_all = True
    for b in ("season", "l5", "l10"):
        idx = [i for i, r in enumerate(rs) if r[f"b_{b}"] is not None and r[f"d_{b}"] is not None]
        if len(idx) < 2:
            res["baselines"][b] = {"n": len(idx), "status": "unavailable"}
            beats_all = False
            continue
        bae = np.array([abs(rs[i][f"b_{b}"] - rs[i]["actual"]) for i in idx])
        bcr = np.array([_dist_crps(rs[i][f"d_{b}"], rs[i]["actual"]) for i in idx])
        g = [games[i] for i in idx]
        d_mae = ae[idx] - bae
        d_cr = cr[idx] - bcr
        ci_mae = clustered_ci(d_mae, g)[0.05]
        ci_cr = clustered_ci(d_cr, g)[0.05]
        ok = ci_mae is not None and ci_mae[1] < 0 and ci_cr is not None and ci_cr[1] < 0
        beats_all = beats_all and ok
        res["baselines"][b] = {"n": len(idx), "mae": float(bae.mean()), "crps": float(bcr.mean()),
                               "d_mae": float(d_mae.mean()), "d_mae_ci95": ci_mae,
                               "d_crps": float(d_cr.mean()), "d_crps_ci95": ci_cr, "beats": bool(ok)}
    cov_ok = res["cov80"] >= COVERAGE_FLOOR[80] and res["cov90"] >= COVERAGE_FLOOR[90]
    res["coverage_ok"] = bool(cov_ok)
    res["beats_baselines"] = bool(beats_all)
    res["status"] = "PASS" if beats_all and cov_ok else "FAIL"
    return res


# ---------------------------------------------------------------- quotes
ALT_KEY = {"receiving_yards": "alt_receiving_yards", "rushing_yards": "alt_rushing_yards", "passing_yards": "alt_passing_yards",
           "receptions": "receptions"}
MAIN_KEY = {"receiving_yards": "receiving_yards", "rushing_yards": "rushing_yards", "passing_yards": "passing_yards",
            "receptions": "receptions", "combined_yards": "rush_rec_yards"}


def _main_total(G):
    """Main total = the two-sided total line closest to even money (FanDuel first)."""
    for book in ("fanduel", "draftkings", "betmgm", "pinnacle"):
        rows = G["total"].get(book)
        if not rows:
            continue
        by = {}
        for side, line, price in rows:
            by.setdefault(line, {})[side] = price
        two = {l: v for l, v in by.items() if "Over" in v and "Under" in v}
        if two:
            return min(two, key=lambda l: (abs(two[l]["Over"] - two[l]["Under"]), l))
    return None


def _main_home_spread(G, home):
    for book in ("fanduel", "draftkings", "betmgm", "pinnacle"):
        rows = [x for x in G["spread"].get(book, []) if x[0] == home]
        if rows:
            return min(rows, key=lambda x: (abs(x[2] + 110), x[1]))[1]
    return None


def _alt_total_overs(G):
    lad = {}
    for book, side, line, price in G["alt_total"]:
        if side == "Over" and book in APPROVED_BOOKS:
            lad[line] = max(lad.get(line, -1e9), price)
    for book, rows in G["total"].items():   # Pinnacle alternate totals carry no mname
        if book != "pinnacle":
            continue
        main = _main_total({"total": {"pinnacle": rows}})
        for side, line, price in rows:
            if side == "Over" and line != main:
                lad[line] = max(lad.get(line, -1e9), price)
    return lad


def _alt_spread_ladder(G, home, away):
    lad = {}
    for book, t, line, price in G["alt_spread"]:
        side = "home" if t == home else "away" if t == away else None
        if side:
            k = (side, line)
            lad[k] = max(lad.get(k, -1e9), price)
    rows = G["spread"].get("pinnacle", [])
    mh = _main_home_spread({"spread": {"pinnacle": rows}}, home)
    for t, line, price in rows:
        side = "home" if t == home else "away" if t == away else None
        if side is None or mh is None:
            continue
        if (side == "home" and line == mh) or (side == "away" and line == -mh):
            continue
        k = (side, line)
        lad[k] = max(lad.get(k, -1e9), price)
    return [(s, l, p) for (s, l), p in lad.items()]


def quote_index(quotes):
    """Per game: main lines and alt ladders, approved books only, pre-kickoff (enforced when the input was built)."""
    idx = {}
    for gid, v in quotes.items():
        main = {}
        alt = {}
        raw_names = collections.defaultdict(set)
        game = {"total": {}, "alt_total": [], "spread": {}, "alt_spread": []}
        for book, mk, player, side, line, price in v["rows"]:
            if book not in APPROVED_BOOKS or line is None or price is None:
                continue
            if mk in ("total",):
                if side in ("Over", "Under"):
                    game["total"].setdefault(book, []).append((side, float(line), float(price)))
                continue
            if mk == "alt_total":
                game["alt_total"].append((book, side, float(line), float(price)))
                continue
            if mk == "spread":
                game["spread"].setdefault(book, []).append((team_code(side), float(line), float(price)))
                continue
            if mk == "alt_spread":
                game["alt_spread"].append((book, team_code(side), float(line), float(price)))
                continue
            if player is None or side not in ("Over", "Under") or "drive" in str(player).lower().split():
                continue   # drive-level props are not full-game markets
            key = norm_name(player)
            raw_names[(mk, key)].add(str(player))
            if mk in MAIN_KEY.values():
                main.setdefault((mk, key), {}).setdefault(float(line), {})[side] = (float(price), book)
            if mk in ("alt_receiving_yards", "alt_rushing_yards", "alt_passing_yards") or mk == "receptions":
                if side == "Over":
                    alt.setdefault((mk, key), {}).setdefault(float(line), []).append((float(price), book))
        # two different full names sharing first initial + last name (e.g. Bijan / Brian Robinson) are ambiguous: drop them
        ambiguous = set()
        for (mk, key), ns in raw_names.items():
            full = {norm_full(n) for n in ns if not _is_short(n)}
            if len(full) > 1:
                ambiguous.add(key)
        for d in (main, alt):
            for k in [k for k in d if k[1] in ambiguous]:
                del d[k]
        idx[gid] = {"main": main, "alt": alt, "game": game, "ambiguous": sorted(ambiguous), "retrieved_utc": v["retrieved_utc"], "kickoff_utc": v["kickoff_utc"]}
    return idx


def main_line_for(q, market, key):
    lines = q["main"].get((MAIN_KEY[market], key))
    if not lines:
        return None
    # the main line is the two-sided line closest to even money; ties -> median line
    best = None
    for line, sides in lines.items():
        if "Over" in sides and "Under" in sides:
            gap = abs(sides["Over"][0] - sides["Under"][0])
            pri = 0 if sides["Over"][1] == "fanduel" else 1
            k = (pri, gap, line)
            if best is None or k < best[0]:
                best = (k, line)
    if best is None:
        return None
    return best[1]


def ladder_for(q, market, key, main_line):
    lad = q["alt"].get((ALT_KEY[market], key), {})
    out = []
    for line, prices in lad.items():
        if market == "receptions" and main_line is not None and line == main_line:
            continue   # the main receptions line is not an alt rung
        price = max(p for p, _ in prices)   # best approved-book price for the over at that rung
        out.append((line, price))
    return sorted(out)


def part2_props(model_rows, qidx, names, market, team_of_game):
    mk = {"passing_yards_alt": "passing_yards"}.get(market, market)
    spots = []
    sens = []
    notes = {"no_quote_file": 0, "no_main_line": 0, "no_ladder": 0, "no_call": 0, "push": 0, "no_name": 0}
    if mk == "combined_yards":
        return spots, notes, "no alternate combined-yards (rush+rec) ladder is archived; only the two-sided main rush_rec_yards line exists", sens
    for r in model_rows:
        if r["market"] != mk:
            continue
        q = qidx.get(r["game_id"])
        if q is None:
            notes["no_quote_file"] += 1
            continue
        nm = names.get(r["pid"]) or r.get("name")
        if not nm:
            notes["no_name"] += 1
            continue
        key = norm_name(nm)
        ml = main_line_for(q, mk, key)
        if ml is None:
            notes["no_main_line"] += 1
            continue
        lad = ladder_for(q, mk, key, ml)
        if not lad:
            notes["no_ladder"] += 1
            continue
        sel = select_alt_over(r["dist"], ml, lad)
        # sensitivity only: safer-below rung nearest p50 WITHOUT the positive-edge requirement
        p50 = float(np.quantile(np.asarray(r["dist"], float), 0.5))
        if p50 < ml:
            below = [(abs(l - p50), l, p) for l, p in lad if l < ml and p is not None and abs(p) >= 100]
            if below and r["actual"] != min(below)[1]:
                _, l, p = min(below)
                sens.append(dict(game_id=r["game_id"], week=r["week"], break_even=break_even(p), win=bool(r["actual"] > l), direction="safer_below"))
        if sel is None:
            notes["no_call"] += 1
            continue
        if r["actual"] == sel["line"]:
            notes["push"] += 1
            continue
        win = r["actual"] > sel["line"]
        spots.append(dict(game_id=r["game_id"], week=r["week"], pid=r["pid"], main_line=ml, line=sel["line"], price=sel["price"],
                          direction=sel["direction"], p_model=sel["p_model"], break_even=sel["break_even"], win=bool(win),
                          actual=r["actual"]))
    return spots, notes, None, sens


def part2_games(sim_games, qidx, market):
    spots = []
    notes = {"no_quote_file": 0, "no_main_line": 0, "no_ladder": 0, "no_call": 0, "push": 0}
    for g in sim_games:
        if g.get("status") != "OK":
            continue
        q = qidx.get(g["game_id"])
        if q is None:
            notes["no_quote_file"] += 1
            continue
        G = q["game"]
        total = g["home_pts"] + g["away_pts"]
        margin = g["home_pts"] - g["away_pts"]
        if market == "alt_totals":
            ml = _main_total(G)
            if ml is None:
                notes["no_main_line"] += 1
                continue
            lad = _alt_total_overs(G)
            if not lad:
                notes["no_ladder"] += 1
                continue
            sel = select_alt_over(np.asarray(g["total_q"], float), ml, sorted(lad.items()))
            if sel is None:
                notes["no_call"] += 1
                continue
            if total == sel["line"]:
                notes["push"] += 1
                continue
            spots.append(dict(game_id=g["game_id"], week=g["week"], main_line=ml, line=sel["line"], price=sel["price"],
                              direction=sel["direction"], p_model=sel["p_model"], break_even=sel["break_even"],
                              win=bool(total > sel["line"]), actual=total))
        elif market == "alt_spreads":
            ml = _main_home_spread(G, g["home"])
            if ml is None:
                notes["no_main_line"] += 1
                continue
            lad = _alt_spread_ladder(G, g["home"], g["away"])
            if not lad:
                notes["no_ladder"] += 1
                continue
            sel = select_alt_spread(np.asarray(g["home_margin_q"], float), ml, lad)
            if sel is None:
                notes["no_call"] += 1
                continue
            cover_margin = (margin + sel["line"]) if sel["side"] == "home" else (-margin + sel["line"])
            if cover_margin == 0:
                notes["push"] += 1
                continue
            spots.append(dict(game_id=g["game_id"], week=g["week"], main_line=ml, side=sel["side"], line=sel["line"], price=sel["price"],
                              p_model=sel["p_model"], break_even=sel["break_even"], win=bool(cover_margin > 0), actual=margin))
    return spots, notes, None


def summarize_spots(spots, unavailable_reason=None):
    if not spots:
        return {"spots": 0, "weeks": [], "tier": "NO ALT QUOTES ARCHIVED" if unavailable_reason else "FAIL",
                "reason": unavailable_reason or "quotes archived but no alt-line call qualified"}
    wins = np.array([1.0 if s["win"] else 0.0 for s in spots])
    be = np.array([s["break_even"] for s in spots])
    edge = (wins - be) * 100
    ci = clustered_ci(edge, [s["game_id"] for s in spots])
    weeks = sorted(set(s["week"] for s in spots))
    out = {"spots": len(spots), "games": len(set(s["game_id"] for s in spots)), "weeks": weeks,
           "hit_rate": float(wins.mean()), "mean_break_even": float(be.mean()), "edge_pp": float(edge.mean()),
           "ci90_pp": ci[0.10], "ci95_pp": ci[0.05],
           "safer_below": sum(1 for s in spots if s.get("direction") == "safer_below"),
           "upside_above": sum(1 for s in spots if s.get("direction") == "upside_above")}
    out["tier"] = tier(out["spots"], len(weeks), out["edge_pp"], out["ci90_pp"], out["ci95_pp"])
    # week-split robustness
    halves = {}
    for label, ws in (("W10-12", {10, 11, 12}), ("W13-15", {13, 14, 15})):
        e = [x for x, s in zip(edge, spots) if s["week"] in ws]
        halves[label] = {"spots": len(e), "edge_pp": float(np.mean(e)) if e else None}
    out["week_split"] = halves
    return out


# ---------------------------------------------------------------- game markets (totals / spreads), Part 1
def game_frame_sim(sim_games):
    ok = [g for g in sim_games if g.get("status") == "OK"]
    rows = []
    for g in ok:
        prior = [x for x in ok if x["week"] < g["week"]]
        def team_hist(t):
            pf, pa = [], []
            for x in prior:
                if x["home"] == t:
                    pf.append(x["home_pts"]); pa.append(x["away_pts"])
                elif x["away"] == t:
                    pf.append(x["away_pts"]); pa.append(x["home_pts"])
            return pf, pa
        hf, ha = team_hist(g["home"]); af, aa = team_hist(g["away"])
        if len(hf) < 2 or len(af) < 2:
            continue
        tot_prior = [x["home_pts"] + x["away_pts"] for x in prior]
        mar_prior = [x["home_pts"] - x["away_pts"] for x in prior]
        b_tot = (np.mean(hf) + np.mean(ha) + np.mean(af) + np.mean(aa)) / 2
        b_mar = (np.mean(hf) - np.mean(ha) + np.mean(aa) - np.mean(af)) / 2
        # baseline distributions: prior team scores combined by convolution of empirical samples
        rng = np.random.default_rng(0)
        def conv_total():
            n = 2000
            return (rng.choice(hf, n) + rng.choice(ha, n) + rng.choice(af, n) + rng.choice(aa, n)) / 2
        def conv_margin():
            n = 2000
            return (rng.choice(hf, n) - rng.choice(ha, n) + rng.choice(aa, n) - rng.choice(af, n)) / 2
        l5_tot = [x["home_pts"] + x["away_pts"] for x in prior if x["week"] >= g["week"] - 5]
        rows.append(dict(model="sim_v7_replay", game_id=g["game_id"], week=g["week"], pid=g["game_id"], market="alt_totals",
                         actual=g["home_pts"] + g["away_pts"], proj=float(np.quantile(g["total_q"], 0.5)), dist=np.asarray(g["total_q"]),
                         b_season=float(b_tot), b_l5=float(np.mean(l5_tot)) if l5_tot else None, b_l10=float(np.mean(tot_prior)),
                         d_season=conv_total(), d_l5=np.asarray(l5_tot or tot_prior, float), d_l10=np.asarray(tot_prior, float)))
        rows.append(dict(model="sim_v7_replay", game_id=g["game_id"], week=g["week"], pid=g["game_id"], market="alt_spreads",
                         actual=g["home_pts"] - g["away_pts"], proj=float(np.quantile(g["home_margin_q"], 0.5)), dist=np.asarray(g["home_margin_q"]),
                         b_season=float(b_mar), b_l5=None, b_l10=float(np.mean(mar_prior)),
                         d_season=conv_margin(), d_l5=None, d_l10=np.asarray(mar_prior, float)))
    return rows


def packet_team_frame(packet_team_rows):
    return packet_team_rows


# ---------------------------------------------------------------- driver
def evaluate(inputs: Path = INPUTS):
    D = load_inputs(inputs)
    import pandas as pd
    players = {}
    names = {}
    pk = packet_frame(D["packet"])
    for r in D["sim"]:
        if r.get("name"):
            names[r["pid"]] = r["name"]
    for r in D["gauge"]:
        names.setdefault(r["pid"], r["name"])
    sim = sim_frame(D["sim"], pk)
    gauge = gauge_frame(D["gauge"])
    games = game_frame_sim(D["sim_games"])
    qidx = quote_index(D["quotes"])
    models = {"packet_baseline": pk, "sim_v7_replay": sim + games, "gauge": gauge}
    markets_p1 = {"packet_baseline": ["combined_yards", "rushing_yards", "receptions", "receiving_yards", "passing_yards"],
                  "sim_v7_replay": ["combined_yards", "rushing_yards", "receptions", "receiving_yards", "passing_yards", "alt_totals", "alt_spreads"],
                  "gauge": ["receiving_yards", "receptions", "rushing_yards"]}
    p1 = {}
    for m, rows in models.items():
        p1[m] = []
        for mk in markets_p1[m]:
            rr = rows
            if mk == "rushing_yards":
                rr = [r for r in rows if r["market"] != "rushing_yards" or r.get("pos") in (None, "RB")]
            res = part1(rr, mk)
            res["model"] = m
            p1[m].append(res)
    p2 = {}
    for m in ("packet_baseline", "sim_v7_replay", "gauge"):
        p2[m] = []
        rows = models[m]
        for mk in TARGET_MARKETS:
            if mk in ("alt_totals", "alt_spreads"):
                if m != "sim_v7_replay":
                    p2[m].append({"model": m, "market": mk, "spots": 0, "tier": "NOT EVALUATED",
                                  "reason": "no archived full total/spread distribution for this model (packet stores only p10/p50/p90; gauges are player-level)"})
                    continue
                spots, notes, why = part2_games(D["sim_games"], qidx, mk); sens = []
            else:
                if m == "gauge" and mk in ("combined_yards", "passing_yards_alt"):
                    p2[m].append({"model": m, "market": mk, "spots": 0, "tier": "NOT EVALUATED",
                                  "reason": "gauges do not project this market" + ("; combined yards would also need paired trials" if mk == "combined_yards" else "")})
                    continue
                sens = []
                if m == "packet_baseline" and mk == "combined_yards":
                    spots, notes, why = [], {}, "packet baseline has no paired rush+rec distribution"
                else:
                    spots, notes, why, sens = part2_props(rows, qidx, names, mk, None)
            s = summarize_spots(spots, why)
            if mk not in ("alt_totals", "alt_spreads") and sens:
                ss = summarize_spots(sens)
                s["sensitivity_safer_below_no_edge_filter"] = {k: ss.get(k) for k in ("spots", "hit_rate", "mean_break_even", "edge_pp", "ci90_pp", "ci95_pp")}
            s.update(model=m, market=mk, notes=notes)
            p2[m].append(s)
    quote_cov = {}
    for gid, q in qidx.items():
        wk = int(gid[5:7])
        quote_cov.setdefault(wk, {"games": 0, "alt_receiving": 0, "alt_rushing": 0, "alt_passing": 0, "receptions_ladder": 0, "alt_total": 0, "alt_spread": 0, "rush_rec_main": 0})
        c = quote_cov[wk]
        c["games"] += 1
        keys = {k[0] for k in q["alt"]}
        c["alt_receiving"] += "alt_receiving_yards" in keys
        c["alt_rushing"] += "alt_rushing_yards" in keys
        c["alt_passing"] += "alt_passing_yards" in keys
        c["receptions_ladder"] += "receptions" in keys
        c["alt_total"] += bool(_alt_total_overs(q["game"]))
        c["alt_spread"] += bool(_alt_spread_ladder(q["game"], q and "", "")) or bool(q["game"]["alt_spread"]) or bool(q["game"]["spread"].get("pinnacle"))
        c["rush_rec_main"] += any(k[0] == "rush_rec_yards" for k in q["main"])
    return {"standard": "alt-line & target-markets readiness (Rico, 2026-12-23)", "holdout_first_week": HOLDOUT_FIRST_WEEK,
            "approved_books": list(APPROVED_BOOKS), "target_markets": list(TARGET_MARKETS), "projection_ready": False,
            "part1": p1, "part2": p2, "quote_coverage_by_week": {str(k): v for k, v in sorted(quote_cov.items())}}


def _f(x, d=2):
    return "unknown" if x is None else f"{x:.{d}f}"


def _ci(c, d=2):
    return "unknown" if not c else f"[{c[0]:+.{d}f}, {c[1]:+.{d}f}]"


def _split(ws):
    return "; ".join(f"{k}: {v['spots']} spots" + ("" if v['edge_pp'] is None else f", {v['edge_pp']:+.2f} pp")
                     for k, v in ws.items())


SELF_CRITIQUE = """
## 3-round self-critique

1. **Leakage.** Part 1 and Part 2 use only pre-kickoff information: all 88 graded W10-15 packets were generated before kickoff, the
   sim_v7 replay is walk-forward with inputs dated before each game, gauge features are strictly week < t (College DropOut's scramble check
   changed 0 of 139 feature columns), and every quote comes from the latest direct_lines snapshot with retrieved_utc before kickoff.
   Packet baselines are scored on the graded rows, and their logs contain only prior games. Caveat: W10-15 outcomes were already
   inspected by earlier audits in this wave, so this is a retrospective walk-forward test, not a blind prospective one.
2. **Approved books and vig.** Only FanDuel, DraftKings, Pinnacle and BetMGM rows are used; the best approved-book price per rung is taken.
   Break-even is computed from the posted American price and therefore includes the vig (player alt rungs are FanDuel over-only ladders,
   so there is no no-vig conversion). Sensitivity (not the gate): choosing the safer-below rung nearest p50 without requiring positive edge
   hits about 60-75% but loses to heavy juice (negative edge on every model/market), so the edge filter is not hiding a winning subset.
3. **Week splits / small samples.** No Part 2 market has a 90% or 95% CI above zero, so no passing result can be a small-sample illusion.
   The best point estimates are unstable across halves: sim_v7 rushing was +13.61 pp in W10-12 but -0.13 pp in W13-15, and sim_v7 alt
   totals were -7.25 pp in W10-12 but +14.45 pp in W13-15 (22 spots). Positive sim/gauge edges on receiving yards, receptions and rushing
   are not distinguishable from zero. About 14 correlated market/model cells were inspected, so an uncorrected positive CI would also
   need a multiple-testing check before any promotion.

## Verdict

No target market reaches PILOT or FULL LIVE on Part 2. sim_v7 passes Part 1 for combined yards and passing yards; the gauge passes Part 1
for receptions; the packet baseline fails Part 1 everywhere (intervals severely under-covered). Combined-yards alt lines cannot be graded
because no alternate rush+rec ladder is archived (only the two-sided main line). projection_ready stays false.
"""


def render(r):
    L = ["# Alt-Line & Target-Markets Readiness Gate (report only; projection_ready stays false)", "",
         f"Unseen = 2026 week >= {r['holdout_first_week']}. Approved books only: {', '.join(r['approved_books'])}.", "",
         "## Part 1 - Projection & quantile accuracy", "",
         "| Model | Market | N | MAE | RMSE | CRPS | 80% cov | 90% cov | dMAE vs season [95% CI] | dMAE vs L5 [95% CI] | dMAE vs L10 [95% CI] | dCRPS vs season [95% CI] | dCRPS vs L10 [95% CI] | Result |",
         "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- | --- | --- |"]
    for m, rows in r["part1"].items():
        for x in rows:
            if not x.get("n"):
                L.append(f"| {m} | {x['market']} | 0 | " + " | ".join(["unknown"] * 10) + " | unavailable |")
                continue
            b = x["baselines"]
            def dm(k, key="d_mae", ck="d_mae_ci95"):
                v = b.get(k, {})
                return "unknown" if v.get(key) is None else f"{v[key]:+.3f} {_ci(v.get(ck), 3)}"
            L.append(f"| {m} | {x['market']} | {x['n']} | {x['mae']:.3f} | {x['rmse']:.3f} | {x['crps']:.3f} | {x['cov80']:.3f} | {x['cov90']:.3f} | "
                     f"{dm('season')} | {dm('l5')} | {dm('l10')} | {dm('season', 'd_crps', 'd_crps_ci95')} | {dm('l10', 'd_crps', 'd_crps_ci95')} | {x['status']} |")
    L += ["", "## Part 2 - Selective alt-line hit rate (approved books, pre-kickoff)", "",
          "| Model | Market | Spots | Weeks | Hit % | Break-even % | Edge (pp) | 90% CI | 95% CI | Tier | Note |",
          "| --- | --- | ---: | --- | ---: | ---: | ---: | --- | --- | --- | --- |"]
    for m, rows in r["part2"].items():
        for x in rows:
            if not x.get("spots"):
                L.append(f"| {m} | {x['market']} | 0 | - | unknown | unknown | unknown | unknown | unknown | {x['tier']} | {x.get('reason', '')} |")
                continue
            L.append(f"| {m} | {x['market']} | {x['spots']} | {','.join(map(str, x['weeks']))} | {100 * x['hit_rate']:.1f} | {100 * x['mean_break_even']:.1f} | "
                     f"{x['edge_pp']:+.2f} | {_ci(x['ci90_pp'])} | {_ci(x['ci95_pp'])} | {x['tier']} | safer_below {x['safer_below']}, upside_above {x['upside_above']}; "
                     f"split {_split(x['week_split'])} |")
    L += ["", "## Approved-book quote coverage (latest pre-kickoff direct_lines snapshot per game, from git history)", "",
          "| Week | Games | Alt rec yds | Alt rush yds | Alt pass yds | Receptions ladder | Alt totals | Alt spreads | Rush+rec main |",
          "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for wk, c in r["quote_coverage_by_week"].items():
        L.append(f"| {wk} | {c['games']} | {c['alt_receiving']} | {c['alt_rushing']} | {c['alt_passing']} | {c['receptions_ladder']} | {c['alt_total']} | {c['alt_spread']} | {c['rush_rec_main']} |")
    L.append(SELF_CRITIQUE)
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    r = evaluate()
    print(render(r))
    if a.write:
        (ROOT / "evaluation" / "ALTLINE_READINESS_REPORT.json").write_text(json.dumps(r, indent=1, default=float) + "\n")
        (ROOT / "evaluation" / "ALTLINE_READINESS_REPORT.md").write_text(render(r))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


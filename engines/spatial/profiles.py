"""League-wide QB, receiver (targeted-route) and defense spatial profiles from the shared dropback ledger.

Task 1 / QDRE-1: QB passing heatmaps + dropback-response profiles      -> qb_zone.csv.gz, qb_response.csv
Task 2:          receiver targeted-route + target-location profiles     -> receiver_routes.csv.gz, receiver_profile.csv
Task 3 / QDRE-2: defensive zone vulnerability + coverage/pressure       -> def_zone.csv.gz, def_tendency.csv

Windows are "last N games of that entity strictly before the cutoff" (may span seasons), plus `season` (current
season to date) and `prior_season` (full previous season; this is the only window with coverage/route charting when
the current season is 2026). Every row carries `n` so the reader can judge sample size; rates use the raw counts and a
Beta(1,1)-free Wilson interval; opponent-adjusted defensive numbers are shrunk residuals (see `_def_adjusted`).
Nothing here is fabricated: a split with no charting has no row (2026 coverage) and its absence is listed in
`coverage_manifest.json`.
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

from .charting import ledger, designed_qb_runs, ROUTE_FAMILIES
from .data import REPO
from .zones import ZONES

WINDOWS = (("L3", 3), ("L5", 5), ("L6", 6), ("L7", 7), ("L10", 10))
QB_SPLITS = ("all", "pressure", "pressure_proxy", "blitz", "four_man", "oop", "play_action", "man_zone", "coverage",
             "shell", "def_package")
DEF_SPLITS = ("all", "man_zone", "shell", "blitz", "pressure", "pressure_proxy")
NGS_PASS = "data/historical/nflverse/charting/ngs_passing_pulled_20261210T0509Z.parquet"


def _windows(df: pd.DataFrame, ent: str, cutoff: str, season: int, extra_windows=True) -> pd.DataFrame:
    """(entity, window, game_id) membership table."""
    g = df[[ent, "game_id", "game_date", "season"]].drop_duplicates([ent, "game_id"]).sort_values("game_date")
    out = []
    for e, x in g.groupby(ent):
        ids = x.game_id.tolist()
        for w, n in WINDOWS:
            out += [(e, w, gid) for gid in ids[-n:]]
        out += [(e, "season", gid) for gid in x.loc[x.season == season, "game_id"]]
        if extra_windows:
            out += [(e, "prior_season", gid) for gid in x.loc[x.season == season - 1, "game_id"]]
    return pd.DataFrame(out, columns=[ent, "window", "game_id"])


def _split_value(df, s):
    if s == "all":
        return pd.Series("all", index=df.index)
    v = df[s]
    if s in ("pressure", "blitz", "four_man", "oop", "play_action", "pressure_proxy"):
        return v.map({1.0: "yes", 0.0: "no", 1: "yes", 0: "no"}).fillna("unknown")
    return v.fillna("unknown").astype(str)


def _target_metrics(t: pd.DataFrame, keys) -> pd.DataFrame:
    g = t.groupby(keys, observed=True)
    m = g.agg(att=("cmp", "size"), cmp=("cmp", "sum"), yds=("rec_yds", "sum"), air=("air_yards", "sum"),
              yac=("yac", "sum"), td=("rec_td", "sum"), int_=("interception", "sum"), epa=("epa", "sum"),
              expl=("explosive", "sum"), games=("game_id", "nunique")).reset_index()
    m["cmp_pct"] = m.cmp / m.att
    m["ypa"] = m.yds / m.att
    m["epa_per_att"] = m.epa / m.att
    m["expl_rate"] = m.expl / m.att
    lo, hi = _wilson(m.cmp, m.att)
    m["cmp_pct_lo"], m["cmp_pct_hi"] = lo, hi
    return m.rename(columns={"int_": "int"})


def _wilson(k, n, z=1.645):
    k = np.asarray(k, float)
    n = np.asarray(n, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        p = k / n
        d = 1 + z * z / n
        c = (p + z * z / (2 * n)) / d
        h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


# ----------------------------------------------------------------------------------------------- QB
def qb_tables(cutoff: str, season: int):
    L = ledger(cutoff=cutoff)
    L = L[L.qb_id.notna()]
    W = _windows(L, "qb_id", cutoff, season)
    X = L.merge(W, on=["qb_id", "game_id"])
    T = X[X.outcome == "target"].copy()
    zr = []
    for s in QB_SPLITS:
        T["split"] = s
        T["split_value"] = _split_value(T, s)
        zr.append(_target_metrics(T, ["qb_id", "window", "split", "split_value", "zone_name"]))
        zr.append(_target_metrics(T.assign(zone_name="ALL"), ["qb_id", "window", "split", "split_value", "zone_name"]))
    Z = pd.concat(zr, ignore_index=True)
    # targeted receivers/positions per window (all-situations), plus by pressure/blitz/man-zone
    rec = []
    for s in ("all", "pressure", "pressure_proxy", "blitz", "man_zone"):
        T["split"] = s
        T["split_value"] = _split_value(T, s)
        r = T.groupby(["qb_id", "window", "split", "split_value", "receiver_player_id", "receiver_player_name",
                       "rec_pos"]).size().rename("targets").reset_index()
        r["share"] = r.targets / r.groupby(["qb_id", "window", "split", "split_value"]).targets.transform("sum")
        rec.append(r)
    R = pd.concat(rec, ignore_index=True)
    resp = _qb_response(X, cutoff, season, W)
    names = L.groupby("qb_id").qb_name.agg(lambda s: s.mode().iat[0] if len(s.mode()) else s.iat[0])
    team = L.sort_values("game_date").groupby("qb_id").posteam.last()
    for d in (Z, R, resp):
        d.insert(1, "qb_name", d.qb_id.map(names))
        d.insert(2, "team_latest", d.qb_id.map(team))
    return Z, R, resp


def _qb_response(X: pd.DataFrame, cutoff, season, W) -> pd.DataFrame:
    """Dropback outcome rates per QB-window: one ledger, mutually exclusive outcomes (QDRE-1)."""
    rows = []
    runs = designed_qb_runs(cutoff=cutoff)
    runs = runs.merge(W.rename(columns={"qb_id": "rusher_player_id"}), on=["rusher_player_id", "game_id"])
    for (q, w), d in X.groupby(["qb_id", "window"]):
        n = len(d)
        oc = d.outcome.value_counts()
        r = {"qb_id": q, "window": w, "games": d.game_id.nunique(), "dropbacks": n}
        for o in ("target", "sack", "scramble", "throwaway", "untargeted"):
            r[f"{o}_rate"] = oc.get(o, 0) / n
        r["epa_per_db"] = d.epa.mean()
        r["success_rate"] = d.success.mean()
        pa = d[d.pass_attempt == 1]
        r["cpoe"] = pa.cpoe.mean()
        for pcol in ("pressure", "pressure_proxy"):
            k = d[d[pcol].notna()]
            if len(k) == 0:
                r[f"{pcol}_n"] = 0
                continue
            pr = k[k[pcol] == 1]
            cl = k[k[pcol] == 0]
            r[f"{pcol}_n"] = len(k)
            r[f"{pcol}_rate"] = len(pr) / len(k)
            r[f"{pcol}_to_sack"] = (pr.outcome == "sack").mean() if len(pr) else np.nan
            r[f"{pcol}_to_scramble"] = (pr.outcome == "scramble").mean() if len(pr) else np.nan
            r[f"{pcol}_unpressured_scramble"] = (cl.outcome == "scramble").mean() if len(cl) else np.nan
            for lab, s in (("pressured", pr), ("clean", cl)):
                a = s[s.pass_attempt == 1]
                r[f"{pcol}_{lab}_cmp_pct"] = a.cmp.mean() if len(a) else np.nan
                r[f"{pcol}_{lab}_epa_db"] = s.epa.mean() if len(s) else np.nan
        for col, lab in (("blitz", "blitz"), ("four_man", "four_man"), ("oop", "out_of_pocket"), ("play_action", "play_action")):
            k = d[d[col].notna()]
            for v, nm in ((1.0, lab), (0.0, f"non_{lab}")):
                s = k[k[col] == v]
                r[f"{nm}_n"] = len(s)
                r[f"{nm}_epa_db"] = s.epa.mean() if len(s) else np.nan
                r[f"{nm}_cmp_pct"] = s[s.pass_attempt == 1].cmp.mean() if len(s) else np.nan
        for v in ("man", "zone"):
            s = d[d.man_zone == v]
            r[f"{v}_n"] = len(s)
            r[f"{v}_epa_db"] = s.epa.mean() if len(s) else np.nan
        for v in ("single_high", "split", "zero"):
            s = d[d.shell == v]
            r[f"shell_{v}_n"] = len(s)
            r[f"shell_{v}_epa_db"] = s.epa.mean() if len(s) else np.nan
        tt = d.time_to_throw.dropna()
        r["time_to_throw_ngs_playlevel"] = tt.mean() if len(tt) else np.nan
        r["time_to_pressure"] = np.nan          # BLOCKED: not published in any free source
        rz = d[d.red_zone == 1]
        r["rz_dropbacks"], r["rz_epa_db"] = len(rz), rz.epa.mean() if len(rz) else np.nan
        td = d[d.down == 3]
        r["third_down_dropbacks"] = len(td)
        r["third_down_success"] = td.success.mean() if len(td) else np.nan
        r["scramble_yds_per_game"] = d.scr_yds.sum() / max(r["games"], 1)
        qr = runs[(runs.rusher_player_id == q) & (runs.window == w)]
        r["designed_runs_per_game"] = len(qr) / max(r["games"], 1)
        r["designed_run_ypc"] = qr.yds.mean() if len(qr) else np.nan
        rows.append(r)
    out = pd.DataFrame(rows)
    # NGS weekly avg time-to-throw (covers 2026; attempt-weighted)
    try:
        ng = pd.read_parquet(os.path.join(REPO, NGS_PASS))
        ng = ng[(ng.season_type == "REG") & (ng.week > 0)]
        g = X[["qb_id", "window", "season", "week"]].drop_duplicates()
        m = g.merge(ng[["player_gsis_id", "season", "week", "attempts", "avg_time_to_throw", "aggressiveness",
                        "completion_percentage_above_expectation"]],
                    left_on=["qb_id", "season", "week"], right_on=["player_gsis_id", "season", "week"])
        agg = m.groupby(["qb_id", "window"]).apply(lambda d: pd.Series({
            "time_to_throw_ngs_weekly": np.average(d.avg_time_to_throw, weights=d.attempts),
            "aggressiveness_ngs": np.average(d.aggressiveness, weights=d.attempts),
            "cpoe_ngs": np.average(d.completion_percentage_above_expectation, weights=d.attempts)}),
            include_groups=False).reset_index()
        out = out.merge(agg, on=["qb_id", "window"], how="left")
    except Exception as e:  # pragma: no cover - optional enrichment
        out["ngs_note"] = f"NGS passing unavailable: {e}"
    return out


# ----------------------------------------------------------------------------------------------- receivers
def receiver_tables(cutoff: str, season: int):
    L = ledger(cutoff=cutoff)
    T = L[(L.outcome == "target")].copy()
    T["rid"] = T.receiver_player_id
    W = _windows(T.rename(columns={"rid": "_r"}).assign(rid=T.rid), "rid", cutoff, season)
    X = T.merge(W, on=["rid", "game_id"])
    ro = _target_metrics(X, ["rid", "window", "route_family"])
    ro["route_share_of_targets"] = ro.att / ro.groupby(["rid", "window"]).att.transform("sum")
    # route x man/zone (only where both charted)
    rc = _target_metrics(X[X.man_zone != "unknown"], ["rid", "window", "route_family", "man_zone"])
    prof = _target_metrics(X, ["rid", "window"])
    extra = X.groupby(["rid", "window"]).agg(
        adot=("air_yards", "mean"), rz_targets=("red_zone", "sum"), ez_targets=("end_zone_tgt", "sum"),
        catchable=("is_catchable_ball", "mean"), contested=("is_contested_ball", "mean"), drops=("is_drop", "sum"),
        screen_share=("is_screen_pass", "mean"), motion_play_share=("is_motion", "mean"),
        route_charted_share=("route_family", lambda s: (s != "unknown").mean())).reset_index()
    prof = prof.merge(extra, on=["rid", "window"])
    zone = _target_metrics(X, ["rid", "window", "zone_name"])
    zone["zone_share"] = zone.att / zone.groupby(["rid", "window"]).att.transform("sum")
    # NGS weekly separation / cushion / YAC over expected (measured tracking aggregates, all targets)
    try:
        ng = pd.read_parquet(os.path.join(REPO, data.NGS_REC))
        ng = ng[(ng.season_type == "REG") & (ng.week > 0)]
        g = X[["rid", "window", "season", "week"]].drop_duplicates()
        m = g.merge(ng, left_on=["rid", "season", "week"], right_on=["player_gsis_id", "season", "week"])
        agg = m.groupby(["rid", "window"]).apply(lambda d: pd.Series({
            "ngs_separation": np.average(d.avg_separation, weights=d.targets.clip(lower=1)),
            "ngs_cushion": np.average(d.avg_cushion, weights=d.targets.clip(lower=1)),
            "ngs_yac_oe": np.average(d.avg_yac_above_expectation.fillna(0), weights=d.receptions.clip(lower=1)),
            "ngs_weeks": len(d)}), include_groups=False).reset_index()
        prof = prof.merge(agg, on=["rid", "window"], how="left")
    except Exception as e:  # pragma: no cover
        prof["ngs_note"] = str(e)
    names = T.groupby("rid").receiver_player_name.last()
    pos = T.groupby("rid").rec_pos.last()
    team = T.sort_values("game_date").groupby("rid").posteam.last()
    for d in (ro, rc, prof, zone):
        d.insert(1, "name", d.rid.map(names))
        d.insert(2, "pos", d.rid.map(pos))
        d.insert(3, "team_latest", d.rid.map(team))
    prof["routes_run"] = np.nan             # BLOCKED: no free source of routes run (untargeted) for 2026
    prof["alignment_slot_outside"] = "unavailable"
    return ro, rc, prof, zone


# ----------------------------------------------------------------------------------------------- defense
def _league_expect(L: pd.DataFrame) -> pd.DataFrame:
    t = L[L.outcome == "target"]
    return t.groupby(["zone_name", "rec_pos"]).agg(e_cmp=("cmp", "mean"), e_yds=("rec_yds", "mean"),
                                                   e_epa=("epa", "mean")).reset_index()


def _def_adjusted(T: pd.DataFrame, k_off: float = 60.0) -> pd.DataFrame:
    """Opponent-adjusted residuals: r = y - E[zone,pos]; remove shrunk QB and receiver effects measured in their
    games against OTHER defenses before the cutoff (so a defense is not credited for facing weak passers)."""
    T = T.copy()
    for y in ("cmp", "yds", "epa"):
        T[f"r_{y}"] = T[{"cmp": "cmp", "yds": "rec_yds", "epa": "epa"}[y]] - T[f"e_{y}"]
    for ent in ("qb_id", "receiver_player_id"):
        for y in ("cmp", "yds", "epa"):
            s = T.groupby([ent, "defteam"])[f"r_{y}"].agg(["sum", "count"]).reset_index()
            tot = s.groupby(ent)[["sum", "count"]].transform("sum")
            other_sum, other_n = tot["sum"] - s["sum"], tot["count"] - s["count"]
            s[f"fx_{ent}_{y}"] = other_sum / (other_n + k_off)
            T = T.merge(s[[ent, "defteam", f"fx_{ent}_{y}"]], on=[ent, "defteam"], how="left")
    for y in ("cmp", "yds", "epa"):
        T[f"adj_{y}"] = T[f"r_{y}"] - T[f"fx_qb_id_{y}"].fillna(0) - T[f"fx_receiver_player_id_{y}"].fillna(0)
    return T


def defense_tables(cutoff: str, season: int, k_def: float = 40.0):
    L = ledger(cutoff=cutoff)
    E = _league_expect(L[L.season >= season - 1])
    T = L[L.outcome == "target"].merge(E, on=["zone_name", "rec_pos"], how="left")
    T = _def_adjusted(T)
    W = _windows(L, "defteam", cutoff, season)
    X = T.merge(W, on=["defteam", "game_id"])
    zr = []
    for s in DEF_SPLITS:
        X["split"] = s
        X["split_value"] = _split_value(X, s)
        for grp, sel in (("ALL", slice(None)),):
            pass
        for posg in ("ALL", "WR", "TE", "RB"):
            Y = X if posg == "ALL" else X[X.rec_pos == posg]
            for zn in ("by_zone", "ALL"):
                Yz = Y if zn == "by_zone" else Y.assign(zone_name="ALL")
                keys = ["defteam", "window", "split", "split_value", "zone_name"]
                m = _target_metrics(Yz, keys)
                a = Yz.groupby(keys).agg(adj_cmp=("adj_cmp", "sum"), adj_yds=("adj_yds", "sum"),
                                         adj_epa=("adj_epa", "sum"), yac_allowed=("yac", "mean")).reset_index()
                m = m.merge(a, on=keys)
                for y in ("cmp", "yds", "epa"):          # shrink toward 0 (league) with pseudo-count k_def
                    m[f"adj_{y}_per_tgt_shrunk"] = m[f"adj_{y}"] / (m.att + k_def)
                    m = m.drop(columns=f"adj_{y}")
                m.insert(2, "rec_pos", posg)
                zr.append(m)
    Z = pd.concat(zr, ignore_index=True)
    # tendencies (QDRE-2): pressure/blitz/coverage/package, scrambles and designed QB runs allowed
    XL = L.merge(W, on=["defteam", "game_id"])
    runs = designed_qb_runs(cutoff=cutoff).merge(W, on=["defteam", "game_id"])
    rows = []
    for (d, w), x in XL.groupby(["defteam", "window"]):
        g = x.game_id.nunique()
        r = {"defteam": d, "window": w, "games": g, "dropbacks": len(x),
             "sack_rate": (x.outcome == "sack").mean(), "scrambles_allowed_pg": (x.outcome == "scramble").sum() / g,
             "scramble_yds_allowed_pg": x.scr_yds.sum() / g}
        for pcol in ("pressure", "pressure_proxy"):
            k = x[x[pcol].notna()]
            r[f"{pcol}_n"] = len(k)
            if len(k):
                r[f"{pcol}_rate"] = k[pcol].mean()
                pr = k[k[pcol] == 1]
                r[f"{pcol}_sack_conversion"] = (pr.outcome == "sack").mean() if len(pr) else np.nan
                for c, lab in (("four_man", "four_man"), ("blitz", "blitz")):
                    s = k[k[c] == 1]
                    r[f"{pcol}_rate_{lab}"] = s[pcol].mean() if len(s) else np.nan
        b = x[x.blitz.notna()]
        r["blitz_rate"] = b.blitz.mean() if len(b) else np.nan
        r["four_man_rate"] = x.four_man.mean() if x.four_man.notna().any() else np.nan
        r["avg_box"] = x.n_defense_box.mean()
        c = x[x.man_zone != "unknown"]
        r["coverage_charted_n"] = len(c)
        if len(c):
            r["man_rate"] = (c.man_zone == "man").mean()
            for cv in ("COVER_0", "COVER_1", "COVER_2", "2_MAN", "COVER_3", "COVER_4", "COVER_6", "COVER_9"):
                r[f"rate_{cv}"] = (c.coverage == cv).mean()
            r["single_high_rate"] = (c.shell == "single_high").mean()
            r["split_safety_rate"] = (c.shell == "split").mean()
        p = x[x.def_package != "unknown"]
        if len(p):
            for pk in ("base", "nickel", "dime"):
                r[f"pkg_{pk}"] = (p.def_package == pk).mean()
        qr = runs[(runs.defteam == d) & (runs.window == w)]
        r["designed_qb_runs_allowed_pg"] = len(qr) / g
        r["designed_qb_run_yds_allowed_pg"] = qr.yds.sum() / g
        r["spy_usage"] = np.nan        # BLOCKED: no public spy charting
        r["pass_rusher_blocker_encounters"] = np.nan  # BLOCKED: licensed (PFF)
        rows.append(r)
    D = pd.DataFrame(rows)
    return Z, D


def coverage_manifest(cutoff: str) -> dict:
    L = ledger(cutoff=cutoff)
    out = {}
    for s, x in L.groupby("season"):
        t = x[x.outcome == "target"]
        out[int(s)] = {
            "dropbacks": int(len(x)), "targets": int(len(t)),
            "pressure_measured_share": float(x.pressure.notna().mean()),
            "blitz_charted_share": float(x.blitz.notna().mean()),
            "coverage_charted_share": float((x.man_zone != "unknown").mean()),
            "targeted_route_charted_share": float((t.route_family != "unknown").mean()) if len(t) else 0.0,
            "zone_known_share": float((t.zone_name != "UNK").mean()) if len(t) else 0.0,
            "time_to_throw_share": float(x.time_to_throw.notna().mean()),
        }
    out["not_available_anywhere_free"] = [
        "routes run by untargeted receivers (route participation) for 2026",
        "receiver pre-snap alignment (slot/outside/inline/backfield) at play level",
        "coverage type / man-zone / shell for 2026 (pbp_participation_2026 = HTTP 404)",
        "time to pressure, quick vs late pressure", "spy usage", "pass-rusher vs blocker matchups",
        "individual coverage assignments (who covered whom)", "press vs off alignment",
        "2026 measured pressure (only sack|qb_hit proxy)"]
    return out


def build(cutoff: str, season: int, out: str):
    os.makedirs(out, exist_ok=True)
    Z, R, resp = qb_tables(cutoff, season)
    Z.to_csv(os.path.join(out, "qb_zone.csv.gz"), index=False)
    R.to_csv(os.path.join(out, "qb_targets_by_receiver.csv.gz"), index=False)
    resp.to_csv(os.path.join(out, "qb_response.csv"), index=False)
    ro, rc, prof, zone = receiver_tables(cutoff, season)
    ro.to_csv(os.path.join(out, "receiver_routes.csv.gz"), index=False)
    rc.to_csv(os.path.join(out, "receiver_route_by_coverage.csv.gz"), index=False)
    prof.to_csv(os.path.join(out, "receiver_profile.csv"), index=False)
    zone.to_csv(os.path.join(out, "receiver_zone.csv.gz"), index=False)
    DZ, DT = defense_tables(cutoff, season)
    DZ.to_csv(os.path.join(out, "def_zone.csv.gz"), index=False)
    DT.to_csv(os.path.join(out, "def_tendency.csv"), index=False)
    man = coverage_manifest(cutoff)
    man["cutoff"] = cutoff
    man["season"] = season
    man["row_counts"] = {"qb_zone": len(Z), "qb_response": len(resp), "receiver_routes": len(ro),
                         "receiver_profile": len(prof), "def_zone": len(DZ), "def_tendency": len(DT)}
    man["qbs"] = int(resp.qb_id.nunique())
    man["defenses"] = int(DT.defteam.nunique())
    # Bind the output to exact input snapshots. Retrieval time is distinct from
    # data-through time, and the strict feature cutoff remains exclusive.
    from datetime import datetime, timezone
    from .data import provenance, pbp
    man["schema"] = "spatial-intelligence-profile/2"
    generated = datetime.now(timezone.utc)
    man["generated_utc"] = generated.isoformat()
    man["source_checksums_sha256"] = provenance()
    catalog_path = os.path.join(os.path.dirname(__file__), "DATA_MANIFEST.json")
    with open(catalog_path, encoding="utf-8") as f:
        catalog = {row["file"]: row for row in json.load(f)}
    source_meta = {}
    for rel, checksum in man["source_checksums_sha256"].items():
        src = catalog.get(rel, {})
        pulled = src.get("pulled_utc") or src.get("retrieved_utc")
        age_hours = None
        freshness = "unknown"
        source_seasons = src.get("seasons") or ([src["season"]] if src.get("season") else [])
        if pulled:
            try:
                stamp = datetime.fromisoformat(pulled.replace("Z", "+00:00"))
                age_hours = round((generated - stamp.astimezone(timezone.utc)).total_seconds() / 3600, 2)
                # Closed seasons are immutable historical evidence: their age
                # does not make them stale. Keep retrieval age for auditability.
                if source_seasons and max(source_seasons) < season:
                    freshness = "historical_complete"
                else:
                    freshness = "fresh" if age_hours <= 48 else "stale"
            except (TypeError, ValueError):
                freshness = "unknown"
        source_meta[rel] = {
            "source_url": src.get("source_url"), "publisher": src.get("publisher"),
            "source_last_modified_utc": src.get("source_last_modified_utc"),
            "retrieved_utc": pulled, "data_through_week": max(src.get("weeks_present") or [], default=None),
            "seasons": source_seasons,
            "weeks_present": src.get("weeks_present") or [],
            "age_hours_at_generation": age_hours, "freshness": freshness,
            "sha256": checksum,
        }
    man["source_metadata"] = source_meta
    man["source_data_through"] = {
        str(int(y)): {"max_game_date": str(g.game_date.max()), "max_week": int(g.week.max())}
        for y, g in pbp().groupby("season")
    }
    json.dump(man, open(os.path.join(out, "coverage_manifest.json"), "w"), indent=1)
    return man


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--cutoff", required=True)
    ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    print(json.dumps(build(a.cutoff, a.season, a.out), indent=1))


if __name__ == "__main__":
    main()

"""Combined Sunday card: the price scanner finds the price, our player models pick the side.

  python -m combined_card.build --feed-dir <engine_feed dir> [--rbg <rbg csv>] [--matchup <reads_matchup.csv>]
                                [--reads <parlay reads.csv>] [--now 2026-12-06T16:40:00Z] [--out combined_card/out]

Research only. Nothing is placed. For every scanner flag (soft-book price with EV >= +2% vs de-vigged Pinnacle under
all three de-vig methods, see market_scanner.scan) this attaches:
  * best price for the same pick across every book (the flag's book or any other), and FanDuel's quote
    (FanDuel on a different half point is re-priced with the model's own distribution, labelled "est.")
  * model chance the flagged side wins: sim_v7 MC + spatial blend (the blend graded best in the parlay-reads
    backtest), with RB-G (RB workload model) shown beside rushing picks
  * context: parlay action read (STEP UP / AGREE / FADE), receiver-type-vs-defense call
Read label (model chance of the flagged side): AGREE >= 53%, DISAGREE <= 47%, otherwise NO READ.
Backtest of the label on 100 past scanner flags (rec/rush yards, 2026 wk8-12, combined_card/README.md): the model
works as a veto at best (DISAGREE lost), not as a booster (AGREE won about what the price implied). Small sample.
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from market_scanner import today
from market_scanner.scan import norm_player
from betmath import odds as bo

ROOT = Path(__file__).resolve().parents[1]
FEED_MARKET = {"player_receptions": "receptions", "player_receiving_yards": "rec_yds",
               "player_rushing_yards": "rush_yds"}
AGREE, DISAGREE = 0.53, 0.47


# ---------- model distributions ----------
def _cdf_points(e: dict) -> tuple[np.ndarray, np.ndarray]:
    q = e.get("q") or {}
    pts = {}
    for k, v in q.items():
        p = 0.5 if k in ("median", "p50") else float(k.lstrip("p")) / 100
        pts[p] = float(v)
    if not pts:
        for k in ("p10", "p25", "median", "p75", "p90"):
            if e.get(k) is not None:
                pts[0.5 if k == "median" else float(k[1:]) / 100] = float(e[k])
    xs, ps = [], []
    for p in sorted(pts):                      # CDF(x) = largest p whose quantile is x (handles ties)
        x = pts[p]
        if xs and x <= xs[-1]:
            ps[-1] = p
            continue
        xs.append(x)
        ps.append(p)
    return np.array(xs), np.array(ps)


def p_over(e: dict, line: float) -> float | None:
    """P(stat > line) from one engine's summary. Exact exceedance from 'ex' when the line is k - 0.5."""
    if not isinstance(e, dict) or e.get("median") is None:
        return None
    ex = e.get("ex") or {}
    k = line + 0.5
    if float(k).is_integer() and str(int(k)) in ex:
        return float(ex[str(int(k))])
    xs, ps = _cdf_points(e)
    if len(xs) < 2:
        return None
    lo_p, hi_p = ps[0] / 2, 1 - (1 - ps[-1]) / 2           # tails beyond the listed quantiles
    cdf = float(np.interp(line, xs, ps, left=lo_p, right=hi_p))
    return 1 - cdf


class Models:
    def __init__(self, feed_dir: Path, rbg: Path | None, matchup: Path | None, reads: Path | None):
        self.feed = {}
        for f in sorted(Path(feed_dir).glob("*.json")):
            d = json.loads(f.read_text())
            for pl in d.get("players", []):
                self.feed[(d["game_id"], norm_player(pl["player"]))] = pl
        self.feed_built = {json.loads(f.read_text()).get("built_utc") for f in Path(feed_dir).glob("*.json")}
        self.rbg = pd.read_csv(rbg) if rbg and Path(rbg).exists() else None
        if self.rbg is not None:
            self.rbg["pkey"] = self.rbg.player.map(norm_player)
        ctx = pd.read_csv(matchup) if matchup and Path(matchup).exists() else (
            pd.read_csv(reads) if reads and Path(reads).exists() else None)
        if ctx is not None:
            ctx["pkey"] = ctx.player.map(norm_player)
        self.ctx = ctx

    def read(self, game_id: str, pkey: str, market: str, line: float) -> dict:
        out = {"p_mc": None, "p_sp": None, "p_rbg": None, "med_mc": None, "med_sp": None, "med_rbg": None,
               "action": None, "matchup_call": None}
        fm = FEED_MARKET.get(market)
        pl = self.feed.get((game_id, pkey))
        if fm and pl and fm in pl.get("markets", {}):
            m = pl["markets"][fm]
            out["p_mc"] = p_over(m.get("sim_v7_mc"), line)
            out["p_sp"] = p_over(m.get("spatial"), line)
            out["med_mc"] = (m.get("sim_v7_mc") or {}).get("median")
            out["med_sp"] = (m.get("spatial") or {}).get("median")
        if fm == "rush_yds" and self.rbg is not None:
            r = self.rbg[(self.rbg.game_id == game_id) & (self.rbg.pkey == pkey)]
            if len(r):
                r = r.iloc[0]
                xs = np.array([r.rush_p10, r.rush_med, r.rush_p90])
                out["p_rbg"] = 1 - float(np.interp(line, xs, [0.1, 0.5, 0.9], left=0.05, right=0.95))
                out["med_rbg"] = float(r.rush_med)
        if fm in ("rec_yds", "rush_yds") and self.ctx is not None:
            c = self.ctx[(self.ctx.game == "_".join(game_id.split("_")[2:4])) & (self.ctx.pkey == pkey)
                         & (self.ctx.stat == fm)]
            if len(c):
                c = c.iloc[0]
                out["action"] = c.get("action")
                fc = c.get("final_call")
                out["matchup_call"] = fc if isinstance(fc, str) and fc not in ("-", "") else None
        ps = [p for p in (out["p_mc"], out["p_sp"]) if p is not None]
        out["p_over_blend"] = float(np.mean(ps)) if ps else None
        return out


# ---------- card ----------
def _ev(p: float, american: float) -> float:
    return p * (bo.american_to_decimal(american) - 1) - (1 - p)


def build(now: str, models: Models, bankroll: float = 100.0) -> pd.DataFrame:
    priced, flags = today.card(now, bankroll)
    if flags.empty:
        return flags
    q = today.load_quotes()
    q = q[(q.kickoff_utc > now) & (q.snapshot_utc <= now)]
    fd = q[(q.book == "fanduel") & q.player.notna()].copy()
    fd["pkey"] = fd.player.map(norm_player)
    fd = fd[fd.snapshot_utc == fd.groupby("game_id").snapshot_utc.transform("max")]
    rows = []
    keys = ["game_id", "market", "pkey", "selection", "line"]
    for k, g in flags.groupby(keys, dropna=False, sort=False):
        game_id, market, pkey, sel, line = k
        f0 = g.iloc[0]
        same = priced[(priced.game_id == game_id) & (priced.market == market) & (priced.selection == sel)
                      & ((priced.line == line) if not pd.isna(line) else priced.line.isna())
                      & ((priced.pkey == pkey) if isinstance(pkey, str) else priced.pkey.isna())]
        if same.empty:
            same = g
        best = same.sort_values("ev", ascending=False).iloc[0]
        fair = float(best.p_win)
        r = dict(game_id=game_id, kickoff_utc=f0.kickoff_utc, market=market, player=f0.player, selection=sel,
                 line=line, fair_pinnacle=fair, best_book=best.book, best_price=best.american, best_ev=best.ev,
                 stake=float(g.stake.max()),
                 flagged_books=", ".join(f"{b} {int(a):+d}" for b, a in zip(g.book, g.american)),
                 method=f0.method)
        # model read
        m = models.read(game_id, pkey, market, line) if isinstance(pkey, str) else {}
        po = m.get("p_over_blend")
        r["p_model"] = None if po is None else (po if sel == "over" else 1 - po)
        for kk in ("p_mc", "p_sp", "p_rbg"):
            v = m.get(kk)
            r[kk] = None if v is None else (v if sel == "over" else 1 - v)
        for kk in ("med_mc", "med_sp", "med_rbg", "action", "matchup_call"):
            r[kk] = m.get(kk)
        pl = models.feed.get((game_id, pkey)) if isinstance(pkey, str) else None
        r["pos"] = pl.get("pos") if pl else None
        r["engines_split"] = (r["p_mc"] is not None and r["p_sp"] is not None and abs(r["p_mc"] - r["p_sp"]) >= 0.15)
        r["read"] = ("NO READ" if r["p_model"] is None else
                     "AGREE" if r["p_model"] >= AGREE else "DISAGREE" if r["p_model"] <= DISAGREE else "NO READ")
        # FanDuel quote for the same pick
        if isinstance(pkey, str):
            f = fd[(fd.game_id == game_id) & (fd.market == market) & (fd.pkey == pkey) & (fd.selection == sel)
                   & (~fd.alt.astype(bool))]
            fd_two = fd[(fd.game_id == game_id) & (fd.market == market) & (fd.pkey == pkey) & (~fd.alt.astype(bool))]
            two_sided = set(fd_two.groupby("line").selection.nunique().loc[lambda x: x == 2].index)
            f = f[f.line.isin(two_sided)] if two_sided else f
            quotes = []
            for f in f.drop_duplicates("line").sort_values("line").itertuples():
                fair_fd, note = fair, ""
                if f.line != line:
                    # shift Pinnacle's fair by the model's probability mass between the two lines
                    fair_fd = None
                    if po is not None and abs(f.line - line) <= 1.5 and market != "player_receptions":
                        pl = models.read(game_id, pkey, market, float(f.line)).get("p_over_blend")
                        if pl is not None:
                            fair_fd, note = fair + ((pl - po) if sel == "over" else (po - pl)), "est."
                ev = None if fair_fd is None else _ev(fair_fd, f.american)
                quotes.append(f"{f.line:g} {int(f.american):+d} (EV {_pct(ev, True)}{' ' + note if note else ''})")
                if f.line == line:
                    r["fd_ev_same_line"] = ev
            r["fanduel"] = " / ".join(quotes) if quotes else None
        rows.append(r)
    out = pd.DataFrame(rows)
    order = {"AGREE": 0, "NO READ": 1, "DISAGREE": 2}
    out["validated_method"] = out.method != "keynumber_reprice"
    out = out.sort_values(by=["validated_method", "read", "best_ev"], ascending=[False, True, False],
                          key=lambda s: s.map(order) if s.name == "read" else s)
    return out.reset_index(drop=True)


def _pct(x, signed=False):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "-"
    return f"{x:+.1%}" if signed else f"{x:.0%}"


def _et(utc: str) -> str:
    t = pd.Timestamp(utc).tz_convert("America/New_York")
    return t.strftime("%a %-I:%M %p")


def to_md(c: pd.DataFrame, now: str, models: Models) -> str:
    built = ", ".join(sorted(b for b in models.feed_built if b))
    L = ["# Combined card: best price + model side (research only, for human approval)", "",
         f"Prices as of {_et(now)} ET (latest saved snapshot). Engines built {built} UTC. Nothing is placed.", "",
         "How to read it: the scanner says the PRICE is soft (EV vs de-vigged Pinnacle). The model column says whether "
         "our player models also like that SIDE. AGREE = model gives the side 53%+, DISAGREE = 47% or less.", "",
         "Backtest (100 past flags, 2026 wk8-12, rec/rush yards only): AGREE 49 bets ROI +0.5% (CI -26% to +27%), "
         "DISAGREE 25 bets ROI -25% (CI -62% to +13%), NO READ 26 bets +17% (CI -20% to +53%). "
         "So use DISAGREE as a reason to skip, and do not size up on AGREE. Nothing here is proven at this sample.", ""]
    for name, sub in (("Take or consider (model agrees)", c[(c.read == "AGREE") & c.validated_method]),
                      ("Price only (model has no read)", c[(c.read == "NO READ") & c.validated_method]),
                      ("Skip (model disagrees with the flag)", c[(c.read == "DISAGREE") & c.validated_method]),
                      ("Not validated (spread re-priced off a different line; lost in the replay)",
                       c[~c.validated_method])):
        if sub.empty:
            continue
        L += [f"## {name}", "",
              "| Kickoff ET | Pick | Best price | Pinnacle fair | EV at best | FanDuel | Model (MC / spatial / RB-G) | Read | Context | Stake |",
              "|---|---|---|---:|---:|---|---|---|---|---:|"]
        for r in sub.itertuples():
            away, home = r.game_id.split("_")[2:4]
            if isinstance(r.player, str):
                mk = {"player_receptions": "rec", "player_receiving_yards": "rec yds",
                      "player_rushing_yards": "rush yds"}.get(r.market, r.market)
                pick = f"{r.player} {r.selection} {r.line:g} {mk} ({away}@{home})"
            else:
                team = {"home": home, "away": away}.get(r.selection, r.selection)
                pick = f"{team} {r.market} {'' if r.market == 'moneyline' else f'{r.line:g}'} ({away}@{home})"
            fdq = r.fanduel if isinstance(r.fanduel, str) else "-"
            meds = " / ".join("-" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v:g}"
                              for v in (r.med_mc, r.med_sp, r.med_rbg))
            model = (f"{_pct(r.p_model)} side (MC {_pct(r.p_mc)}, sp {_pct(r.p_sp)}"
                     + (f", RB-G {_pct(r.p_rbg)}" if r.p_rbg is not None and not pd.isna(r.p_rbg) else "")
                     + f"); medians {meds}") if r.p_model is not None and not pd.isna(r.p_model) else "no engine row"
            ctx = "; ".join(x for x in (
                "engines split" if r.engines_split else None,
                f"parlay read {r.action}" if isinstance(r.action, str) else None,
                f"matchup: {r.matchup_call}" if isinstance(r.matchup_call, str) else None) if x) or "-"
            stake = f"{r.stake:.2f}"
            L.append(f"| {_et(r.kickoff_utc)} | {pick} | {r.best_book} {int(r.best_price):+d} | {r.fair_pinnacle:.1%} | "
                     f"{_pct(r.best_ev, True)} | {fdq} | {model} | {r.read} | {ctx} | {stake} |")
        L.append("")
    L += _by_game(c)
    L += ["Stake = 0.25 Kelly at the flagged price, capped at 2% of a 100-unit bankroll. Re-check every price "
          "before acting: the edge is usually a soft book that has not moved yet. Re-run after inactives."]
    return "\n".join(L) + "\n"


def _by_game(c: pd.DataFrame) -> list[str]:
    L = ["## Every flag, game by game", ""]
    for gid, g in sorted(c.groupby("game_id"), key=lambda kv: (kv[1].kickoff_utc.iloc[0], kv[0])):
        away, home = gid.split("_")[2:4]
        L.append(f"**{away} @ {home}** ({_et(g.kickoff_utc.iloc[0])} ET)")
        for r in g.sort_values("best_ev", ascending=False).itertuples():
            mk = {"player_receptions": "rec", "player_receiving_yards": "rec yds",
                  "player_rushing_yards": "rush yds"}.get(r.market, r.market)
            if isinstance(r.player, str):
                pos = f" ({r.pos})" if isinstance(r.pos, str) else ""
                what = f"{r.player}{pos} {r.selection} {r.line:g} {mk}"
            else:
                team = {"home": home, "away": away}.get(r.selection, r.selection)
                what = f"{team} {r.market}{'' if r.market == 'moneyline' else f' {r.line:+g}' if r.market == 'spread' else f' {r.line:g}'}"
            note = " (spread re-priced, unvalidated)" if not r.validated_method else ""
            side = "" if r.p_model is None or pd.isna(r.p_model) else f", model {r.p_model:.0%}"
            L.append(f"- {r.read}: {what}, {r.best_book} {int(r.best_price):+d}, EV {r.best_ev:+.1%}{side}{note}")
        L.append("")
    return L


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--now", default=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    ap.add_argument("--feed-dir", required=True)
    ap.add_argument("--rbg")
    ap.add_argument("--matchup")
    ap.add_argument("--reads")
    ap.add_argument("--bankroll", type=float, default=100.0)
    ap.add_argument("--out", default=str(ROOT / "combined_card" / "out"))
    a = ap.parse_args(argv)
    models = Models(Path(a.feed_dir), a.rbg and Path(a.rbg), a.matchup and Path(a.matchup), a.reads and Path(a.reads))
    c = build(a.now, models, a.bankroll)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tag = pd.Timestamp(a.now).tz_convert("America/New_York").strftime("%Y-%m-%d_%H%MET")
    c.to_csv(out / f"combined_card_{tag}.csv", index=False)
    (out / f"combined_card_{tag}.md").write_text(to_md(c, a.now, models))
    print((out / f"combined_card_{tag}.md").read_text())


if __name__ == "__main__":
    main()

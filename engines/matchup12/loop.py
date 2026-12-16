"""Autonomous weekly learning loop for the 12-zone ceiling model, with champion / challenger, drift cap and rollback.

    python -m engines.matchup12.loop init       --season 2026 --train-through 8
    python -m engines.matchup12.loop tuesday    --season 2026 --week 14      # grade week 14 after MNF
    python -m engines.matchup12.loop wednesday  --season 2026 --week 14      # propose / validate / promote for wk 15
    python -m engines.matchup12.loop walkforward --season 2026 --start 9 --end 14   # replay the whole loop

Rules (params.json):
  * Champion = the deployed parameter set. Static baseline = usage-only model frozen at init; it never changes.
  * Wednesday after week t: two challengers are built from the champion, never from scratch:
      A "refit"  : refit on weeks <= t-1, every weight moved toward the refit by at most drift_cap (5%)
      B "scheme" : champion nudged only on the 12-zone / interaction weights, in the direction that reduces log loss on
                   week t-1's scheme_zone misses, same 5% cap
    Each is scored on week t (out of sample for both) against the champion's own week-t predictions.
    Promote the best challenger only if its top-10 hits beat the champion (q90 loss breaks a tie) AND its RMSE is not
    worse. The promoted set is then rebuilt with the same rule on weeks <= t before it is used for week t+1.
  * Rollback: if the champion's rolling 3-week top-10 hits fall below the static baseline's, the champion is reset to
    the last snapshot whose record was at or above baseline.
  * Weeks 15-18: usage shares weight the last 3 games x recency_boost_late (route participation is not in the data;
    snap share over the last 3 games is the stand-in).
Everything is appended to <state>/ledger.jsonl and summarized in <state>/MODEL_LOG.md.
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import features as F
from . import grid, model as M, taxonomy

RUNS = os.path.join(F.data.REPO, "runs/matchup12")


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Loop:
    def __init__(self, season: int, state_dir: str | None = None, params: dict | None = None):
        self.season = season
        self.p = params or F.load_params()
        self.dir = state_dir or os.path.join(RUNS, f"loop_{season}")
        os.makedirs(os.path.join(self.dir, "snapshots"), exist_ok=True)
        os.makedirs(os.path.join(self.dir, "weeks"), exist_ok=True)
        self._feat = None

    # ------------------------------------------------------------------ storage
    def _path(self, *a):
        return os.path.join(self.dir, *a)

    def save(self, name, obj):
        with open(self._path(name), "w") as f:
            json.dump(obj, f, indent=1, default=float)

    def load(self, name):
        p = self._path(name)
        return json.load(open(p)) if os.path.exists(p) else None

    def log(self, event: dict):
        event = {"utc": _now(), "season": self.season, **event}
        with open(self._path("ledger.jsonl"), "a") as f:
            f.write(json.dumps(event, default=float) + "\n")

    def ledger(self):
        p = self._path("ledger.jsonl")
        return [json.loads(l) for l in open(p)] if os.path.exists(p) else []

    def features(self, weeks) -> pd.DataFrame:
        cache = os.path.join(RUNS, f"features_{self.season}.parquet")
        if self._feat is None and os.path.exists(cache):
            self._feat = pd.read_parquet(cache)
        have = set() if self._feat is None else set(self._feat.week.unique())
        need = [w for w in weeks if w not in have]
        if need:
            new = F.build_range(self.season, need, self.p)
            self._feat = new if self._feat is None else pd.concat([self._feat, new], ignore_index=True)
            self._feat.to_parquet(cache)
        out = self._feat[self._feat.week.isin(list(weeks))].copy()
        if self.p.get("volume_efficiency", True) and len(out):
            from . import volume_efficiency as V
            out = V.attach(out, self.season)
        return out

    def snapshot(self, params: dict, tag: str):
        n = len(os.listdir(self._path("snapshots"))) + 1
        params = {**params, "version": f"v{n:03d}", "tag": tag, "created_utc": _now()}
        self.save(os.path.join("snapshots", f"{params['version']}.json"), params)
        return params

    # ------------------------------------------------------------------ steps
    @property
    def zone_features(self):
        return F.BASE + list(self.p.get("champion_extra", F.MATCHUP + F.INTERACT))

    def init(self, train_through: int):
        tr = self.features(range(3, train_through + 1))
        champ = self.snapshot(M.fit(tr, self.zone_features, self.p["ridge"]), f"init fit weeks 3-{train_through}")
        base = self.snapshot(M.fit(tr, F.BASE, self.p["ridge"]), f"static baseline weeks 3-{train_through}")
        self.save("champion.json", champ)
        self.save("baseline.json", base)
        self.log({"event": "init", "train_through": train_through, "champion": champ["version"],
                  "baseline": base["version"], "n_train": champ["n_train"]})
        return champ

    def pregame(self, week: int):
        """Freeze the champion's and baseline's predictions for `week` before it is played."""
        champ, base = self.load("champion.json"), self.load("baseline.json")
        df = self.features([week])
        out = df[["week", "game_id", "team", "opp", "player_id", "name", "pos"]].copy()
        pc, pb = M.predict(champ, df), M.predict(base, df)
        out = out.join(pc).join(pb.add_prefix("base_"))
        out["champion"] = champ["version"]
        out.to_csv(self._path("weeks", f"pregame_w{week:02d}.csv"), index=False)
        self.log({"event": "pregame", "week": week, "champion": champ["version"], "rows": int(len(out))})
        return out

    def tuesday(self, week: int):
        """Grade the frozen week-`week` predictions and tag misses."""
        pre_path = self._path("weeks", f"pregame_w{week:02d}.csv")
        if not os.path.exists(pre_path):
            self.pregame(week)
        pre = pd.read_csv(pre_path)
        df = self.features([week])
        d = df.merge(pre[["player_id", "game_id", "p_breakout", "q90_ppr", "mean_ppr", "base_p_breakout",
                          "base_q90_ppr", "base_mean_ppr", "champion"]], on=["player_id", "game_id"])
        k = self.p["k_top"]
        sc = M.score_week(d, d[["p_breakout", "q90_ppr", "mean_ppr"]], k)
        sb = M.score_week(d.drop(columns=["p_breakout", "q90_ppr", "mean_ppr"]),
                          d[["base_p_breakout", "base_q90_ppr", "base_mean_ppr"]].rename(columns=lambda c: c[5:]), k)
        prof = grid.player_profiles(self.season, week)
        weak = grid.defense_grid(self.season, week)
        miss = taxonomy.tag(d, self.season, k=k, profiles=prof, weak=weak)
        miss.to_csv(self._path("weeks", f"misses_w{week:02d}.csv"), index=False)
        top = d.sort_values("p_breakout", ascending=False).head(k)[["name", "pos", "team", "opp", "p_breakout",
                                                                     "q90_ppr", "ppr", "breakout"]]
        top.to_csv(self._path("weeks", f"top{k}_w{week:02d}.csv"), index=False)
        ev = {"event": "tuesday_grade", "week": week, "champion": d.champion.iloc[0], "champion_score": sc,
              "baseline_score": sb, "misses": miss.groupby(["miss", "cause"]).size().rename("n").reset_index().to_dict("records") if len(miss) else []}
        self.log(ev)
        self._check_rollback(week)
        return ev

    def _graded(self):
        return [e for e in self.ledger() if e["event"] == "tuesday_grade"]

    def _check_rollback(self, week):
        """Rolling check over the last `rollback_window` weeks THIS champion version was deployed (a fresh version
        gets its own 3 weeks before it can be judged, so one bad stretch cannot trigger repeated rollbacks)."""
        champ = self.load("champion.json")
        n = self.p["rollback_window"]
        g = [e for e in self._graded() if e["champion"] == champ["version"]][-n:]
        if len(g) < n:
            return
        ch = sum(e["champion_score"]["hits"] for e in g)
        bs = sum(e["baseline_score"]["hits"] for e in g)
        if ch < bs:
            target = self._last_valid_snapshot(exclude=champ["version"])
            target = {**target, "restored_utc": _now(), "restored_week": week}
            self.save("champion.json", target)
            self.log({"event": "rollback", "week": week, "from": champ["version"], "to": target["version"],
                      "rolling_hits_champion": ch, "rolling_hits_baseline": bs})
        else:
            self.log({"event": "valid", "week": week, "version": champ["version"], "rolling_hits_champion": ch,
                      "rolling_hits_baseline": bs})

    def _last_valid_snapshot(self, exclude):
        """Last snapshot that passed a rolling check; if none ever did, the static baseline itself (zone features
        off until a re-entry challenger proves them again)."""
        valid = [e["version"] for e in self.ledger() if e["event"] == "valid" and e["version"] != exclude]
        if valid:
            return self.load(os.path.join("snapshots", f"{valid[-1]}.json"))
        return self.load("baseline.json")

    def _scheme_step(self, champ, week):
        """Challenger B: gradient of log loss on last week's scheme_zone misses, matchup/interaction weights only."""
        mp = self._path("weeks", f"misses_w{week:02d}.csv")
        if not os.path.exists(mp):
            return None
        miss = pd.read_csv(mp)
        miss = miss[miss.cause == "scheme_zone"]
        if miss.empty:
            return None
        df = self.features([week])
        rows = df[df.player_id.isin(miss.player_id)]
        X, _, _ = M.matrix(rows, champ["features"], np.asarray(champ["mu"]), np.asarray(champ["sd"]))
        p = M.predict(champ, rows).p_breakout.values
        grad = X.T @ (p - rows.breakout.values) / len(rows)
        mask = np.array([f in F.MATCHUP + F.INTERACT for f in champ["features"]])
        w = np.asarray(champ["logit"]["w"])
        if not np.any(np.abs(grad[mask]) > 0):
            return None
        lim = self.p["drift_cap"] * np.maximum(np.abs(w), self.p["drift_floor"])
        step = -np.sign(grad) * lim * (np.abs(grad) / np.abs(grad[mask]).max())
        nw = w + np.where(mask, step, 0)
        out = json.loads(json.dumps(champ))
        out["logit"]["w"] = nw.tolist()
        out["n_scheme_rows"] = int(len(rows))
        return out

    def wednesday(self, week: int):
        """After grading `week`: build challengers, validate them on `week` (fit without it), promote or keep."""
        champ = self.load("champion.json")
        k = self.p["k_top"]
        test = self.features([week])
        train_prev = self.features(range(3, week))
        champ_sc = M.score_week(test, M.predict(champ, test), k)
        feats = champ["features"]
        cands = {"refit": M.capped_update(champ, M.fit(train_prev, feats, self.p["ridge"]), self.p["drift_cap"],
                                          self.p["drift_floor"]),
                 "scheme": self._scheme_step(champ, week - 1)}
        if feats != self.zone_features:   # zone features were rolled back: re-entry only by beating the champion
            cands["reentry"] = M.fit(train_prev, self.zone_features, self.p["ridge"])
        results = {}
        for name, c in cands.items():
            if c is None:
                continue
            results[name] = M.score_week(test, M.predict(c, test), k)
        tol = self.p["promotion_rmse_tolerance"]

        def better(s):
            return (s["hits"] > champ_sc["hits"] or (s["hits"] == champ_sc["hits"] and s["q90_loss"] < champ_sc["q90_loss"])) \
                and s["rmse"] <= champ_sc["rmse"] * (1 + tol)

        ok = {n: s for n, s in results.items() if better(s)}
        decision = {"event": "wednesday", "week": week, "champion": champ["version"], "champion_score": champ_sc,
                    "challengers": results}
        if ok:
            best = max(ok, key=lambda n: (ok[n]["hits"], -ok[n]["q90_loss"]))
            through = self.features(range(3, week + 1))
            if best == "refit":
                new = M.capped_update(champ, M.fit(through, feats, self.p["ridge"]), self.p["drift_cap"],
                                      self.p["drift_floor"])
            elif best == "reentry":
                new = M.fit(through, self.zone_features, self.p["ridge"])
            else:
                new = self._scheme_step(champ, week) or cands["scheme"]
            new = self.snapshot(new, f"promoted {best} after week {week}")
            self.save("champion.json", new)
            decision.update({"promoted": best, "new_champion": new["version"],
                             "max_weight_move": _max_move(champ, new)})
        else:
            decision.update({"promoted": None})
        self.log(decision)
        return decision

    def walkforward(self, start: int, end: int):
        for f in ("ledger.jsonl", "champion.json", "baseline.json"):
            if os.path.exists(self._path(f)):
                os.remove(self._path(f))
        for f in os.listdir(self._path("snapshots")):
            os.remove(self._path("snapshots", f))
        for f in os.listdir(self._path("weeks")):
            os.remove(self._path("weeks", f))
        self.init(start - 1)
        for w in range(start, end + 1):
            self.pregame(w)
            self.tuesday(w)
            self.wednesday(w)
        return self.summary()

    def weekly(self, weather_path=None):
        """What the scheduled job runs: grade the newest finished week (Tuesday), validate/promote (Wednesday), then
        write the next week's pre-game reports. Idempotent: a week already graded or decided is skipped."""
        from . import report
        sched = F.data.games(self.season)
        week = F.data.last_complete_week(self.season)
        if week is None:
            return {"status": "no finished week"}
        if self.load("champion.json") is None:
            self.walkforward(9, week)
        led = self.ledger()
        if not any(e["event"] == "tuesday_grade" and e["week"] == week for e in led):
            cache = os.path.join(RUNS, f"features_{self.season}.parquet")
            if self._feat is not None or os.path.exists(cache):       # rebuild the finished week with its results
                self.features([])
                self._feat = self._feat[self._feat.week != week]
            self.tuesday(week)
        if not any(e["event"] == "wednesday" and e["week"] == week for e in self.ledger()):
            self.wednesday(week)
        nxt = week + 1
        if (sched.week == nxt).any():
            report.build(self.season, nxt, weather_path, None, None, self.dir)
        return {"graded": week, "next": nxt, **self.summary().get("totals", {})}

    def summary(self) -> dict:
        g = self._graded()
        rows = [{"week": e["week"], "champion": e["champion"], "hits": e["champion_score"]["hits"],
                 "base_hits": e["baseline_score"]["hits"], "q90": e["champion_score"]["q90_loss"],
                 "base_q90": e["baseline_score"]["q90_loss"], "rmse": e["champion_score"]["rmse"],
                 "base_rmse": e["baseline_score"]["rmse"], "breakouts": e["champion_score"]["breakouts"],
                 "n": e["champion_score"]["n"]} for e in g]
        ev = [e for e in self.ledger() if e["event"] in ("wednesday", "rollback")]
        out = {"weeks": rows, "events": [{k: e.get(k) for k in ("event", "week", "promoted", "new_champion", "from", "to")} for e in ev]}
        if rows:
            t = pd.DataFrame(rows)
            out["totals"] = {"weeks": len(t), "calls": int(10 * len(t)), "hits": int(t.hits.sum()),
                             "base_hits": int(t.base_hits.sum()), "q90": float(t.q90.mean()),
                             "base_q90": float(t.base_q90.mean()), "rmse": float(t.rmse.mean()),
                             "base_rmse": float(t.base_rmse.mean())}
        self.save("summary.json", out)
        write_model_log(self, out)
        return out


def _max_move(old, new):
    a, b = np.asarray(old["logit"]["w"]), np.asarray(new["logit"]["w"])
    return float(np.max(np.abs(b - a) / np.maximum(np.abs(a), 1e-9))) if len(a) == len(b) else None


def write_model_log(loop: Loop, summ: dict):
    L = [f"# 12-zone ceiling model log ({loop.season})", "",
         "Written by `python -m engines.matchup12.loop`. Precision@10 = breakouts among the week's top 10 P(breakout).",
         "Static baseline = usage-only model frozen at init. Champion = deployed model with zone/interaction features.", ""]
    snaps = sorted(os.listdir(loop._path("snapshots")))
    L += ["## Versions", "", "| version | tag | created | n_train | features |", "|---|---|---|---|---|"]
    for s in snaps:
        v = loop.load(os.path.join("snapshots", s))
        L.append(f"| {v['version']} | {v['tag']} | {v['created_utc']} | {v.get('n_train')} | {len(v['features'])} |")
    L += ["", "## Weekly scores (out of sample)", "",
          "| week | champion | hits/10 | baseline hits/10 | q90 loss | baseline q90 | RMSE | baseline RMSE | breakouts / players |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in summ["weeks"]:
        L.append(f"| {r['week']} | {r['champion']} | {r['hits']} | {r['base_hits']} | {r['q90']:.3f} | {r['base_q90']:.3f} | "
                 f"{r['rmse']:.2f} | {r['base_rmse']:.2f} | {r['breakouts']} / {r['n']} |")
    L += ["", "## Promotions and rollbacks", ""]
    for e in summ["events"]:
        if e["event"] == "rollback":
            L.append(f"- week {e['week']}: ROLLBACK {e['from']} -> {e['to']}")
        else:
            L.append(f"- week {e['week']}: " + (f"promoted {e['promoted']} -> {e['new_champion']}" if e["promoted"] else "no challenger passed; champion kept"))
    with open(loop._path("MODEL_LOG.md"), "w") as f:
        f.write("\n".join(L) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["init", "pregame", "tuesday", "wednesday", "walkforward", "summary", "weekly"])
    ap.add_argument("--weather")
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--week", type=int)
    ap.add_argument("--train-through", type=int, default=8)
    ap.add_argument("--start", type=int, default=9)
    ap.add_argument("--end", type=int, default=14)
    ap.add_argument("--state")
    a = ap.parse_args(argv)
    lp = Loop(a.season, a.state)
    if a.step == "init":
        r = lp.init(a.train_through)["version"]
    elif a.step == "walkforward":
        r = lp.walkforward(a.start, a.end).get("totals")
    elif a.step == "weekly":
        r = lp.weekly(a.weather)
    elif a.step == "summary":
        r = lp.summary().get("totals")
    else:
        r = getattr(lp, a.step)(a.week)
        if isinstance(r, pd.DataFrame):
            r = {"rows": len(r)}
    print(json.dumps(r, indent=1, default=float))


if __name__ == "__main__":
    main()

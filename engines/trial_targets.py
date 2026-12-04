"""Versioned, immutable research export of row-aligned pass-opportunity counts."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

import numpy as np

# Missing receiver IDs are not proof of a throwaway. Preserve source uncertainty.
BUCKETS = ("throwaways", "spikes", "other_non_targets", "unclassified_attempts")


def _counts(x):
    x = np.asarray(x)
    if not (np.isfinite(x).all() and (x >= 0).all() and (x <= 65535).all()
            and (x == np.floor(x)).all()):
        raise ValueError("invalid per-trial count")
    return x.astype(np.uint16, copy=False)


def partition(player_ids, targets, other_targets, *, pass_attempts=None, non_targets=None,
              throwaways=None, spikes=None, other_non_targets=None, unclassified_attempts=None,
              batted_passes=None, receiver_target_budget=None):
    """Unknown component = omitted, not zero. Targets-only models have no attempts column."""
    ids = list(player_ids)
    t = _counts(targets)
    if t.ndim != 2 or t.shape[1] != len(ids) or len(ids) != len(set(ids)):
        raise ValueError("invalid receiver columns")
    team = _counts(t.sum(1) + _counts(other_targets))
    arrays = dict(receiver_targets=t, other_receiver_targets=_counts(other_targets), team_target_budget=team)
    pieces = dict(pass_attempts=pass_attempts, non_targets=non_targets, throwaways=throwaways,
                  spikes=spikes, other_non_targets=other_non_targets,
                  unclassified_attempts=unclassified_attempts, batted_passes=batted_passes,
                  receiver_target_budget=receiver_target_budget)
    for k, v in pieces.items():
        if v is not None:
            arrays[k] = _counts(v)
    if any(v.shape != (len(t),) for k, v in arrays.items() if k != "receiver_targets"):
        raise ValueError("unaligned opportunity counts")
    if receiver_target_budget is not None:
        if not np.array_equal(team, arrays["receiver_target_budget"]):
            raise ValueError("receiver allocation exceeds or undershoots the target budget")
        if non_targets is None:
            raise ValueError("pre-allocation export requires non-target attempts")
        arrays["non_target_attempts"] = arrays["non_targets"]
    if pass_attempts is not None:
        if non_targets is None or unclassified_attempts is None:
            raise ValueError("pass partition requires non-target and unclassified counts")
        if not np.array_equal(team.astype(np.int64) + arrays["non_targets"] +
                              arrays["unclassified_attempts"], arrays["pass_attempts"]):
            raise ValueError("pass-attempt conservation failed")
    known = [arrays[key].astype(np.int64) for key in (*BUCKETS[:3], "batted_passes") if key in arrays]
    if known:
        if non_targets is None or (sum(known) > arrays["non_targets"]).any() or (
                all(k in arrays for k in BUCKETS[:3]) and not np.array_equal(sum(known), arrays["non_targets"])):
            raise ValueError("non-target partition failed")
    return ids, arrays


def lower_primary_tail(ids, arrays):
    """Same-trial association only. No assumed bracket, coverage or causal effect."""
    t = arrays["receiver_targets"]
    if len(t) < 100 or not ids:
        return None
    i = int(t.mean(0).argmax())
    low = int(np.quantile(t[:, i], .20, method="inverted_cdf"))
    mask = t[:, i] <= low
    if mask.all():
        return None
    budget = arrays["team_target_budget"]
    # Match the low-primary sample's mix of exact team target budgets. If no
    # other trials share a budget, leave that stratum out and report support.
    freq = np.bincount(budget[mask], minlength=int(budget.max()) + 1)
    control = np.bincount(budget[~mask], minlength=len(freq))
    support = mask & (control[budget] > 0)
    weights = np.divide(freq, control, where=control > 0, out=np.zeros(len(freq)))[budget[~mask]]
    secondary = {}
    for j, pid in enumerate(ids):
        if j == i:
            continue
        v = t[:, j]
        item = dict(p90_targets=int(np.quantile(v, .90, method="inverted_cdf")),
                    p90_targets_given_low_primary=int(np.quantile(v[mask], .90, method="inverted_cdf")))
        if support.any():
            counts = np.bincount(v[~mask], weights=weights)
            item.update(p90_targets_low_primary_on_matched_budgets=int(
                np.quantile(v[support], .90, method="inverted_cdf")),
                p90_targets_other_trials_on_matched_budgets=int(
                    np.searchsorted(counts.cumsum(), .9 * counts.sum())))
        secondary[pid] = item
    return dict(primary_id=ids[i], primary_targets_at_most=low, selected_trials=int(mask.sum()),
                matched_low_primary_trials=int(support.sum()),
                mean_team_targets_all=float(budget.mean()),
                mean_team_targets_when_primary_low=float(budget[mask].mean()),
                secondary=secondary)


class Archive:
    """Stream one team/cell at a time, then publish without replacing an existing run."""
    def __init__(self, out_dir, game_id, engine, **origin):
        if not re.fullmatch(r"[A-Za-z0-9_]+", game_id):
            raise ValueError("invalid game ID")
        self.path = Path(out_dir) / f"{game_id}.{engine}.trial_targets.npz"
        if self.path.exists():
            raise FileExistsError(self.path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.manifest = dict(schema="trial-target-budgets/1", game_id=game_id, engine=engine,
                             projection_ready=False, row_order="native within cell; teams share trial index",
                             cells=[], **origin)
        self.tmp = tempfile.TemporaryFile()

    def __enter__(self):
        import zipfile
        self.zip = zipfile.ZipFile(self.tmp, "w", compression=zipfile.ZIP_DEFLATED)
        return self

    def add(self, team, method, scenario, basis, scores=None, unavailable=None):
        cell = dict(team=team, method=method, scenario=scenario, basis=basis)
        if unavailable:
            cell.update(status="UNAVAILABLE", reason=unavailable)
        else:
            ids, arrays = scores
            prefix = f"cell{len(self.manifest['cells'])}__"
            cell.update(status="EXPORTED", prefix=prefix, receiver_ids=ids,
                        trial_count=len(arrays["team_target_budget"]), columns=sorted(arrays),
                        low_primary_association=lower_primary_tail(ids, arrays))
            for key, a in arrays.items():
                with self.zip.open(f"{prefix}{key}.npy", "w") as f:
                    np.lib.format.write_array(f, a, allow_pickle=False)
        self.manifest["cells"].append(cell)

    def __exit__(self, typ, val, tb):
        try:
            if typ is None:
                self.zip.writestr("manifest.json", json.dumps(self.manifest, sort_keys=True))
            self.zip.close()
            if typ is None:
                import shutil
                self.tmp.seek(0)
                with tempfile.NamedTemporaryFile(dir=self.path.parent) as staged:
                    shutil.copyfileobj(self.tmp, staged)
                    staged.flush()
                    os.fsync(staged.fileno())
                    os.link(staged.name, self.path)
        finally:
            self.tmp.close()

    def receipt(self):
        with self.path.open("rb") as f:
            h = hashlib.sha256()
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        digest = h.hexdigest()
        return dict(path=self.path.name, sha256=digest, schema=self.manifest["schema"],
                    exported_cells=sum(c["status"] == "EXPORTED" for c in self.manifest["cells"]),
                    unavailable_cells=sum(c["status"] == "UNAVAILABLE" for c in self.manifest["cells"]))

"""Research integration contract. No readiness promotion."""
import hashlib
import math
from pathlib import Path

REQUIRED = (
    "pregame_inputs", "personnel_census", "team_opportunity",
    "defensive_opportunity", "qb_direction", "player_allocation",
    "conversion", "explosive_plays", "goal_line", "ceiling",
    "mc", "gr", "sp", "dooe", "calibration", "research_board",
)

def verify(game_id, run_id, receipts, root):
    """Require fresh run-bound receipts and actual artifact bytes."""
    errors = []
    root = Path(root).resolve()
    for name in REQUIRED:
        r = receipts.get(name, {})
        if r.get("game_id") != game_id or r.get("run_id") != run_id:
            errors.append(name + ": missing or wrong run identity")
            continue
        if r.get("status") != "EXECUTED":
            errors.append(name + ": not executed")
            continue
        try:
            p = (root / r["artifact"]).resolve()
            if not p.is_relative_to(root) or not p.is_file():
                raise ValueError("invalid artifact")
            h = hashlib.sha256()
            with p.open("rb") as f:
                for chunk in iter(lambda: f.read(1048576), b""):
                    h.update(chunk)
            if h.hexdigest() != r["sha256"] or p.stat().st_size == 0:
                raise ValueError("artifact hash or size")
            if name in ("mc", "gr", "sp", "dooe") and r.get("trials", 0) < 100000:
                raise ValueError("insufficient trials")
            if not math.isfinite(r["runtime_seconds"]) or r["runtime_seconds"] <= 0:
                raise ValueError("invalid runtime")
        except (KeyError, ValueError, TypeError, OSError) as e:
            errors.append(name + ": " + str(e))
    return {"game_id": game_id, "run_id": run_id,
            "receipt_contract_passed": not errors, "errors": errors,
            "projection_ready": False}

def validate_probabilities(row, tolerance=1e-6):
    values = [row.get(k) for k in ("p_over", "p_under", "p_push")]
    return all(isinstance(v, (int, float)) and not isinstance(v, bool)
               and math.isfinite(v) and 0 <= v <= 1 for v in values) and abs(sum(values)-1) <= tolerance

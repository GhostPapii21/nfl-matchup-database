import csv
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Never write test state into the repo's real Ghost6 state directory.
os.environ.setdefault("GHOST6_STATE_DIR", str(Path(os.environ.get("TMPDIR", "/tmp")) / "ghost6-test-default"))

GAME_COLS = ["game_id", "season", "game_type", "week", "gameday", "weekday", "gametime", "away_team", "away_score",
             "home_team", "home_score", "location", "stadium"]


@pytest.fixture
def store(tmp_path):
    from ghost6.memory import MemoryStore
    s = MemoryStore(tmp_path / "state", writer="test")
    yield s
    s.close()


@pytest.fixture
def extra_schedule(tmp_path, monkeypatch):
    """Synthetic future games (playoffs, international, holiday, Saturday) appended to the schedule."""
    rows = [
        ["2026_19_HOU_BUF", 2026, "WC", 19, "2027-01-16", "Saturday", "16:30", "HOU", "", "BUF", "", "Home", "Highmark Stadium"],
        ["2026_20_BUF_KC", 2026, "DIV", 20, "2027-01-24", "Sunday", "18:30", "BUF", "", "KC", "", "Home", "GEHA Field"],
        ["2026_21_KC_DEN", 2026, "CON", 21, "2027-01-31", "Sunday", "15:00", "KC", "", "DEN", "", "Home", "Empower Field"],
        ["2026_22_DEN_PHI", 2026, "SB", 22, "2027-02-07", "Sunday", "18:30", "DEN", "", "PHI", "", "Neutral", "Levi's Stadium"],
        ["2026_17_DAL_WAS", 2026, "REG", 17, "2026-12-25", "Friday", "13:00", "DAL", "", "WAS", "", "Home", "Northwest Stadium"],
        ["2026_18_JAX_NE", 2026, "REG", 18, "2027-01-02", "Saturday", "16:30", "JAX", "", "NE", "", "Home", "Gillette Stadium"],
        ["2026_16_MIA_NYJ", 2026, "REG", 16, "2026-12-27", "Sunday", "09:30", "MIA", "", "NYJ", "", "Neutral", "Tottenham Hotspur Stadium"],
    ]
    path = tmp_path / "extra_games.csv"
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(GAME_COLS)
        w.writerows(rows)
    monkeypatch.setenv("GHOST6_SCHEDULE_EXTRA", str(path))
    return path

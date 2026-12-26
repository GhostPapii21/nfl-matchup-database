import re
import subprocess
from pathlib import Path

from tools import model_routing as MR

ROOT = Path(__file__).resolve().parents[1]
MODELS = {"claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5", "claude-fable-5-2"}


def test_routes_valid():
    cfg = MR.load()
    for name, r in cfg["routes"].items():
        assert r["model"] in MODELS, name
        assert r["effort"] in MR.EFFORTS, name
        assert r["model"] in cfg["prices_per_mtok"], name
    assert MR.request_params("engine_build") == {"model": "claude-opus-5-5", "output_config": {"effort": "high"}}


def test_cost_batch_and_haiku_tier():
    # Opus batch: 1M in + 1M out at 2 + 10
    assert MR.cost("miss_audit", 1_000_000, 1_000_000) == 12.0
    # Haiku under 100K vs over 100K (5x)
    assert MR.cost("news_parse", 100_000, 0) == 0.01
    assert MR.cost("news_parse", 100_001, 0) == round(100_001 * 0.10 * 5 / 1e6, 6)
    # cache reads at 0.10 on Sonnet
    assert MR.cost("slip_assembly", 1_000_000, 0, cached_tokens=1_000_000) == 0.10


def test_claude_api_calls_go_through_router():
    """A Claude API call (SDK import or raw HTTP) anywhere else must be added here on purpose and read its model from
    config/model_routing.json. Labels such as "claude-opus-5-5 (Claude Code ...)" in provenance fields are fine."""
    out = subprocess.run(["git", "grep", "-lE", r"(^\s*import anthropic|^\s*from anthropic|api\.anthropic\.com)",
                          "--", "*.py"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    allowed = {"tools/model_routing.py", "tests/test_model_routing.py"}
    assert not [f for f in out if f not in allowed and not re.match(r"research/", f)], out

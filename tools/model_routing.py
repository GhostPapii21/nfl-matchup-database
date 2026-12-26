"""Model routing: which Claude model and effort runs each job (config/model_routing.json).

    python -m tools.model_routing                 # print the table
    python -m tools.model_routing route slip_assembly   # one route as JSON (for an API job to read)
    python -m tools.model_routing cost miss_audit --input 200000 --output 30000 --cached 150000

Nothing in this repo calls the Claude API today (checked 2026-12-21). The only model calls are film jobs:
engines/film_providers.py (Gemini video, GitHub Actions final-watch) and engines/film_watch.py (xAI frames, Render
learning cron). Any new Claude call must read its model and effort from here instead of hardcoding them.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / "config" / "model_routing.json"
EFFORTS = {"low", "medium", "high", "xhigh", "max"}


def load(path: Path = CONFIG) -> dict:
    return json.loads(Path(path).read_text())


def route(name: str, cfg: dict | None = None) -> dict:
    cfg = cfg or load()
    if name not in cfg["routes"]:
        raise KeyError(f"unknown route {name!r}; known: {sorted(cfg['routes'])}")
    return cfg["routes"][name]


def request_params(name: str, cfg: dict | None = None) -> dict:
    """Keyword arguments for client.messages.create / a batch request's params (model + effort)."""
    r = route(name, cfg)
    return {"model": r["model"], "output_config": {"effort": r["effort"]}}


def cost(name: str, input_tokens: int, output_tokens: int, cached_tokens: int = 0, cfg: dict | None = None) -> float:
    """USD for one request on a route. cached_tokens are cache reads (part of input_tokens)."""
    cfg = cfg or load()
    r = route(name, cfg)
    p = cfg["prices_per_mtok"][r["model"]]
    batch = r.get("batch", False)
    fresh = input_tokens - cached_tokens
    mult = 0.5 if batch else 1.0
    if r["model"] == "claude-haiku-5-5" and input_tokens > 100_000:
        mult *= 5.0
    usd = fresh * p["input"] + cached_tokens * p["cache_read"] + output_tokens * p["output"]
    return round(usd * mult / 1e6, 6)


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")
    r = sub.add_parser("route")
    r.add_argument("name")
    c = sub.add_parser("cost")
    c.add_argument("name")
    c.add_argument("--input", type=int, required=True)
    c.add_argument("--output", type=int, required=True)
    c.add_argument("--cached", type=int, default=0)
    a = ap.parse_args(argv)
    cfg = load()
    if a.cmd == "route":
        print(json.dumps(route(a.name, cfg), indent=1))
    elif a.cmd == "cost":
        print(f"${cost(a.name, a.input, a.output, a.cached, cfg):.4f}")
    else:
        for k, v in cfg["routes"].items():
            print(f"{k:16s} {v['model']:18s} effort={v['effort']:6s} {'batch ' if v.get('batch') else ''}| {v['what']}")


if __name__ == "__main__":
    main()

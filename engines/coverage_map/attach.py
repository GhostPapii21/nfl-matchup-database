"""Put the coverage map into every pregame packet, so a full breakdown always has it.

pregame.build_packets calls attach() after it writes its packets. To add it to packets that already exist:

    python -m engines.coverage_map.attach --games 2026_15_NE_KC 2026_16_BUF_DET

Each packet folder gets coverage_map.md (the map as text), a "Coverage map" section in brief.md, and packet.json["coverage_map"].
When the map cannot be built, the brief and packet say so in the same place, so a missing map is never silent.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from . import brief as B
from . import build as MAP
from . import plug as P

PACKETS = MAP.ROOT / "pregame/packets"
PLUG = MAP.ROOT / "runs/coverage_map/plug.json"
START, END = "<!-- coverage map -->", "<!-- /coverage map -->"


def section(brief: str, body: str) -> str:
    """The brief with its coverage-map section replaced, or added ahead of the phase ledger."""
    block = f"{START}\n## Coverage map\n\n{body.strip()}\n{END}\n\n"
    brief = re.sub(re.escape(START) + ".*?" + re.escape(END) + r"\n*", "", brief, flags=re.S)
    i = brief.find("## Phase ledger")
    return brief[:i] + block + brief[i:] if i >= 0 else brief.rstrip() + "\n\n" + block


def structured(data: dict, g: dict) -> dict:
    out = {"status": "OK", "through_week": data["through_week"], "pulled_utc": data["pulled"], "weight": 0, "carry_forward": data["tests"], "layers": data["layers"], "notes": g.get("qb_note", []), "defenses": {}}
    for d, o in ((g["home"], g["away"]), (g["away"], g["home"])):
        m, pl = data["picks"][d][o], data["off"][o]["players"]
        name = lambda k: pl[k]["name"] if k else None
        out["defenses"][d] = {"vs": o, "zones": {z: {"yards_pg": v[0], "catches_pg": v[1], "rank": v[2], "vs_league": v[4]} for z, v in data["def"][d]["zones"]["ALL"].items()},
                              "mismatches_estimated": [{"player": pl[k]["name"], "position": pl[k]["pos"], "defender": data["def"][d]["players"][v[1]]["name"], "likely_pct": v[2], "coverage_vs_average": v[0]}
                                                       for k in data["meet"].get(d, {}).get(o, {}).get("top", []) for v in [data["meet"][d][o]["all"][k]]],
                              "average_starter_allows": data["avg7"],
                              "coverage_last_seven": {"source": "Pro Football Reference charting", "groups": data["def"][d].get("cover7", {}), "players": {p["name"]: {"spot": k, "games": [dict(zip(("week", "opponent", "targets", "catches", "yards", "td", "opponent_top_producers_not_attributed"), x)) for x in p.get("log", [])]} | p["l7"] for k, p in data["def"][d]["players"].items() if p["pos"] in ("CB", "LB", "S") and p.get("l7")}},
                              "main_leaks": [p["name"] for p in data["def"][d]["players"].values() if p.get("star")],
                              "breakout": name(m["b"]), "edge": name(m["e"]), "recent": data["recent"].get(d), "quarterback": data["off"][o].get("qb"),
                              "role_changes": data["moves"].get(d, []) + data["moves"].get(o, []) + [f"{p['name']}: {p['note']}" for p in [*data["def"][d]["players"].values(), *pl.values()] if p.get("note")],
                              "receivers": {p["name"]: {"spot": k, "routes": p.get("routes"), "likely_defenders_estimated": {
                                  data["def"][d]["players"][s]["name"]: v for s, v in data["cov"].get(d, {}).get(o, {}).get(k, [])}}
                                  for k, p in pl.items() if p["pos"] in MAP.M.POS}}
    return out


def _put(folder: Path, body: str, js: dict) -> None:
    (folder / "coverage_map.md").write_text(f"# {folder.name}: coverage map\n\n{body}")
    b, p = folder / "brief.md", folder / "packet.json"
    if b.exists():
        b.write_text(section(b.read_text(), re.sub(r"^(#+ )", r"#\1", body, flags=re.M)))
    if p.exists():
        p.write_text(json.dumps(json.loads(p.read_text()) | {"coverage_map": js}, indent=1, allow_nan=False) + "\n")


def attach(games: list[str], out: Path = PACKETS, work: Path = Path("/tmp/coverage_map_work"), fetch: bool = True, plug: Path | None = None) -> bool:
    """True when every game got its map. Never raises: a packet without a map is still a packet, and it says what is missing."""
    try:
        season, week = int(games[0][:4]), int(games[0][5:7])
        if fetch:
            MAP.fetch(work, season)
        data = MAP.build(work, season, week, games, P.load(plug or (PLUG if PLUG.exists() else None)))
        by = {g["id"]: g for g in data["games"]}
        for gid in games:
            _put(out / gid, B.game(data, by[gid]), structured(data, by[gid]))
        print(f"coverage map: attached to {len(games)} packets, data through week {data['through_week']}")
        return True
    except Exception as e:                                        # noqa: BLE001  any feed can be down; say so in the packet
        why = f"{type(e).__name__}: {e}"[:300]
        for gid in games:
            if (out / gid).is_dir():
                _put(out / gid, f"NOT AVAILABLE in this packet ({why}). Build it with `python -m engines.coverage_map.attach --games {gid}` before "
                     "writing the breakdown, or say that it is missing.\n", {"status": "UNAVAILABLE", "reason": why})
        print(f"coverage map: WARNING not attached: {why}")
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", nargs="+", required=True)
    ap.add_argument("--packets", type=Path, default=PACKETS)
    ap.add_argument("--work", type=Path, default=Path("/tmp/coverage_map_work"))
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--plug", type=Path)
    a = ap.parse_args()
    for g in a.games:
        (a.packets / g).mkdir(parents=True, exist_ok=True)
    return 0 if attach(a.games, a.packets, a.work, not a.no_fetch, a.plug) else 1


if __name__ == "__main__":
    raise SystemExit(main())

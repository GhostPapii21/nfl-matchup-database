#!/usr/bin/env python3
"""Fetch archived film from the private GitHub repo GhostPapii21/nfl-film-archive.

Research-only, post-game, lagged, SHADOW-ONLY. Availability/indexing only: this loader
changes no model, formula or sim number. Needs the GitHub CLI logged in with access to the
private repo (gh auth status).

Examples:
  python research/film_archive/fetch_film.py --list --week 13
  python research/film_archive/fetch_film.py --game 2026_05_BUF_LA            # all assets for the game
  python research/film_archive/fetch_film.py --game 2026_05_BUF_LA --type "full game"
  python research/film_archive/fetch_film.py --week 9 --team DEN --type highlight
  python research/film_archive/fetch_film.py --asset BUF_wk1_HOU.mp4 --list   # substring match on asset name
Files go to $FILM_CACHE_DIR or ~/.cache/nfl-film-archive/<release_tag>/ and are sha256-verified.
"""
import argparse, csv, hashlib, os, subprocess, sys
REPO = "GhostPapii21/nfl-film-archive"
HERE = os.path.dirname(os.path.abspath(__file__))
def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(8 << 20), b""):
            h.update(b)
    return h.hexdigest()
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", default=os.path.join(HERE, "manifest.csv"))
    ap.add_argument("--game", help="game_id, e.g. 2026_05_BUF_LA")
    ap.add_argument("--week"); ap.add_argument("--team", help="team abbrev (nflverse style, Rams=LA)")
    ap.add_argument("--season"); ap.add_argument("--sport", default=None)
    ap.add_argument("--type", help="full game | condensed | highlight | segment | clip | player clip")
    ap.add_argument("--asset", help="substring of asset_name")
    ap.add_argument("--cache-dir", default=os.environ.get("FILM_CACHE_DIR", os.path.expanduser("~/.cache/nfl-film-archive")))
    ap.add_argument("--list", action="store_true", help="only list matches, do not download")
    a = ap.parse_args()
    rows = list(csv.DictReader(open(a.manifest)))
    def ok(r):
        if a.game and r["game_id"] != a.game: return False
        if a.week and str(r["week"]) != str(a.week): return False
        if a.season and r["season"] != a.season: return False
        if a.sport and r["sport"] != a.sport: return False
        if a.type and r["type"] != a.type: return False
        if a.asset and a.asset not in r["asset_name"]: return False
        if a.team and a.team.upper() not in r["teams"].upper().replace("@", "/").split("/"): return False
        return True
    sel = [r for r in rows if ok(r)]
    if not any([a.game, a.week, a.team, a.season, a.sport, a.type, a.asset]):
        sys.exit("give at least one filter (--game/--week/--team/--season/--sport/--type/--asset)")
    print(f"{len(sel)} matching assets, {sum(int(r['size_bytes']) for r in sel)/1e9:.2f} GB")
    bad = 0
    for r in sel:
        print(f"{r['release_tag']}/{r['asset_name']}  {int(r['size_bytes'])/1e6:.0f} MB  {r['game_id']} {r['teams']} {r['type']}")
        if a.list: continue
        d = os.path.join(a.cache_dir, r["release_tag"]); os.makedirs(d, exist_ok=True)
        p = os.path.join(d, r["asset_name"])
        if not (os.path.exists(p) and sha256(p) == r["sha256"]):
            subprocess.run(["gh", "release", "download", "-R", REPO, r["release_tag"], "-p", r["asset_name"], "-D", d, "--clobber"], check=True)
        if sha256(p) != r["sha256"]:
            print("  SHA256 MISMATCH", p, file=sys.stderr); bad += 1
        else:
            print("  ok ->", p)
    sys.exit(1 if bad else 0)
if __name__ == "__main__":
    main()

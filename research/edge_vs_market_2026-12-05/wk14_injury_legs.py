"""Week 14 (2026-12-13/14) legs for the two injury rules, from saved prop lines. Research list, not bets.

Rule 1 (under): player on this week's practice report with NO game status (cleared) -> receiving yards / receptions under.
Rule 2 (over): a WR/TE with >= 20% season target share (>= 3 games, weeks 1-13) is Out or Doubtful -> teammates' overs
(TE teammates were the strongest group in 2024-25).
Inputs: argv[1] = fresh nflverse injuries_2026.parquet; pbp_2026_w1_13 for target shares; latest weekly roster for teams;
pregame/direct_lines/2026_14_*.json (every book's main line saved there). Output: wk14_injury_legs.csv + printout.
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(HERE))
from pregame import direct_books as DB  # noqa: E402
from injury_build import itype          # noqa: E402
NV = ROOT / "data/historical/nflverse"
def norm(s): return " ".join(str(s).lower().replace(".", "").replace("'", "").replace(" jr", "").replace(" sr", "").replace(" iii", "").replace(" ii", "").split())
BOOKS = ["fanduel", "draftkings", "betmgm", "pinnacle"]
MARKETS = ("receiving_yards", "receptions")

inj = pd.read_parquet(sys.argv[1]); inj = inj[(inj.week == 14) & (inj.game_type == "REG")].copy()
inj["nm"] = inj.full_name.map(norm); inj["inj_type"] = inj.report_primary_injury.fillna(inj.practice_primary_injury).map(itype)

# season target shares, weeks 1-13
p = pd.read_parquet(NV / "pbp_2026_w1_13_pulled_20261208T1827ET.parquet",
                    columns=["game_id", "week", "season_type", "posteam", "receiver_player_id", "play_type", "two_point_attempt"])
p = p[(p.season_type == "REG") & (p.play_type == "pass") & (p.two_point_attempt == 0) & p.receiver_player_id.notna()]
pt = p.groupby(["game_id", "posteam", "receiver_player_id"]).size().rename("t").reset_index()
pt = pt.join(pt.groupby(["game_id", "posteam"]).t.sum().rename("team_t"), on=["game_id", "posteam"])
sh = pt.groupby(["receiver_player_id", "posteam"]).agg(g=("t", "size"), t=("t", "sum"), team_t=("team_t", "sum")).reset_index()
sh["share"] = sh.t / sh.team_t
ros = pd.read_parquet(NV / "roster_weekly_2026_pulled_20261211T2112Z.parquet")
ros = ros.sort_values("week").drop_duplicates("gsis_id", keep="last")
ros["nm"] = ros.full_name.map(norm)
sh = sh.merge(ros[["gsis_id", "full_name", "position", "team"]], left_on="receiver_player_id", right_on="gsis_id", how="left")
key_out = inj[inj.report_status.isin(["Out", "Doubtful"]) & inj.position.isin(["WR", "TE"])].merge(
    sh[(sh.g >= 3) & (sh.share >= 0.20)][["gsis_id", "share"]], on="gsis_id")
cleared = inj[inj.report_status.isna() & inj.practice_status.notna()]

# lines: every book's two-sided main line per player/market
rows = []
for f in sorted((ROOT / "pregame/direct_lines").glob("2026_14_*.json")):
    gid = f.stem
    if gid == "2026_14_MIN_NE": continue   # Thursday, already played
    for r in DB.load_rows(gid):
        if r.get("market") in MARKETS and r.get("player") and r.get("side") in ("Over", "Under"):
            rows.append(dict(game_id=gid, book=r["book"], market=r["market"], nm=norm(r["player"]), player=r["player"], side=r["side"],
                             line=float(r["line"]), american=float(r["american"]), retrieved_utc=r.get("retrieved_utc")))
L = pd.DataFrame(rows)
two = L.pivot_table(index=["game_id", "book", "market", "nm", "player", "line", "retrieved_utc"], columns="side", values="american", aggfunc="max").dropna().reset_index()
def imp(a): return 100 / (a + 100) if a > 0 else -a / (-a + 100)
two["d"] = (two.Over.map(imp) / (two.Over.map(imp) + two.Under.map(imp)) - .5).abs()
main = two.sort_values("d").drop_duplicates(["game_id", "book", "market", "nm"]).drop(columns="d")
teams = dict(zip(ros.nm, ros.team)); pos = dict(zip(ros.nm, ros.position))
main["team"] = main.nm.map(teams); main["pos"] = main.nm.map(pos)

def legs(sel, side):
    out = []
    for (gid, mk, nm), x in sel.groupby(["game_id", "market", "nm"]):
        # best across the four books Rico uses: most favourable line, then best price (other books listed separately)
        x4 = x[x.book.isin(BOOKS)]
        if x4.empty: continue
        dec = x4[side].map(lambda a: a if a > 0 else 10000 / -a)
        if mk == "receptions":   # a whole catch is too big a step: stay on the consensus line, take the best price there
            x4 = x4[x4.line == x4.line.mode().iloc[0]]; dec = dec[x4.index]
            b = x4.loc[dec.idxmax()]
        else:                    # yards: best line among prices no worse than -130, then best price
            ok = x4[x4[side] >= -130] if (x4[side] >= -130).any() else x4
            val = ok.line * (1 if side == "Under" else -1) * 1000 + dec[ok.index]
            b = ok.loc[val.idxmax()]
        d = dict(game_id=gid, player=x.player.iloc[0], team=x.team.iloc[0], pos=x.pos.iloc[0], market=mk, side=side,
                 best_book=b.book, best_line=b.line, best_price=int(b[side]))
        for bk in BOOKS:
            y = x[x.book == bk]
            d[bk] = f"{y.line.iloc[0]:g} {int(y[side].iloc[0]):+d}" if len(y) else "no line"
        d["other_books"] = ", ".join(sorted(f"{r.book} {r.line:g} {int(r[side]):+d}" for _, r in x[~x.book.isin(BOOKS)].iterrows()))
        out.append(d)
    return out

r1 = main[main.nm.isin(cleared.nm) & main.team.isin(cleared.team)]
r1 = r1.merge(cleared[["nm", "team", "practice_status", "inj_type"]], on=["nm", "team"])
o1 = pd.DataFrame(legs(r1, "Under"))
if len(o1):
    o1 = o1.merge(r1.drop_duplicates("nm")[["player", "practice_status", "inj_type"]], on="player", how="left")
    o1["rule"] = "1 cleared from practice report: under"
    o1["priority"] = np.where(o1.inj_type.isin(["hamstring", "ankle"]), "hamstring/ankle (strongest group in 2024-25)", "")
r2 = main[main.team.isin(key_out.team) & ~main.nm.isin(key_out.nm) & main.pos.isin(["WR", "TE", "RB"])]
o2 = pd.DataFrame(legs(r2, "Over"))
if len(o2):
    ko = key_out.groupby("team").apply(lambda x: "; ".join(f"{a} ({b}, {c:.0%} tgt share)" for a, b, c in zip(x.full_name, x.report_status, x.share)))
    o2["why"] = o2.team.map(ko); o2["rule"] = "2 teammate of key WR/TE out: over"
out = pd.concat([o1, o2], ignore_index=True)
out.to_csv(HERE / "wk14_injury_legs.csv", index=False)
print("lines saved at:", sorted(L.retrieved_utc.dropna().unique())[-3:])
print("books with any wk14 receiving lines:", main.groupby("book").size().to_dict())
print("key receivers out:", key_out[["full_name", "team", "report_status", "share"]].to_dict("records"))
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 20); pd.set_option("display.max_rows", 200)
print(out.drop(columns=["other_books"]).to_string())

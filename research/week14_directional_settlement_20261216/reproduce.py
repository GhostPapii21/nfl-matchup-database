"""Reproduce a non-mutating Week 14 directional settlement supplement."""
import argparse, collections, csv, hashlib, json, re
from decimal import Decimal
from pathlib import Path

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def canonical(name):
    n = re.sub(r"[^a-z0-9 ]", "", name.lower().strip())
    n = re.sub(r"\s+(jr|sr|ii|iii|iv)$", "", n)
    return {"chigoziem okonkwo":"chig okonkwo"}.get(n, n)

def settle(actual, line, side):
    if actual is None or side not in ("Over", "Under"):
        return None
    actual, line = Decimal(str(actual)), Decimal(str(line))
    if not actual.is_finite() or not line.is_finite():
        return None
    if actual == line:
        return "push"
    return "win" if (actual > line) == (side == "Over") else "loss"


def run(root, ledger, stats, inputs, output):
    rows = json.loads(ledger.read_text())["original_forecast_grades"]
    targets = [r for r in rows if r["kind"]=="flagged_prop" and r["result"]=="unknown" and r["side"] in ("Over","Under")]
    nfl = collections.defaultdict(list)
    for x in csv.DictReader(stats.open()):
        if x["season"]=="2026" and x["week"]=="14" and x["season_type"]=="REG":
            nfl[(x["game_id"],x["team"],canonical(x["player_display_name"]))].append(x)
    types = {"receiving_yards":("receiving","receivingYards"),"receptions":("receiving","receptions"),"rushing_yards":("rushing","rushingYards")}
    proof = {}
    gamebooks = json.loads(inputs.read_text())
    gamebook_ref = "f6885592290b5979e981104879f3b85c13618968"
    for item in gamebooks.values():
        body = item["content"].encode()
        assert hashlib.sha1(b"blob " + str(len(body)).encode() + b"\0" + body).hexdigest() == item["blob"]

    settled = {}
    unresolved = {}
    for r in targets:
        key = r["grade_id"];g=r["game_id"];p=r["player"];metric=r["market_type"]
        source, = (root/"grading/results/sources").glob(f"espn_summary_{g}_*.json")
        if g not in proof:
            d = json.loads(source.read_text())
            c = d["header"]["competitions"][0]
            assert c["status"]["type"]["name"]=="STATUS_FINAL" and c["status"]["type"]["completed"]
            finals = {t["team"]["abbreviation"]: int(t["score"]) for t in c["competitors"]}
            game_manifest = next(x for x in json.loads((root/"research/week14_p2_native_grading/supplement.json").read_text())["games"] if x["game_id"]==g)
            assert finals == {("WSH" if t=="WAS" else t): n for t,n in game_manifest["final"].items()}
            proof[g] = (d,sha(source),source.name)
        d, blob, name = proof[g]
        bucket,stat = types[metric]
        matches = []
        for t in d["boxscore"]["players"]:
            team = t["team"]["abbreviation"].replace("WSH","WAS")
            if r["team"] not in ("unknown",None,team):
                continue
            for b in t["statistics"]:
                if b["name"]!=bucket:
                    continue
                for athlete in b["athletes"]:
                    a=athlete["athlete"]
                    if canonical(a["displayName"])==canonical(p):
                        matches.append((team,a,athlete["stats"][b["keys"].index(stat)]))
        reason = None
        if len(matches)!=1:
            reason="no_unique_espn_final_box_stat_row"
        if reason is None:
            team,a,value=matches[0]
            nv = nfl[(g,team,canonical(a["displayName"]))]
            if len(nv)!=1 or not nv[0]["player_id"]:
                reason="no_unique_nflverse_same_game_team_player"
            elif not value.lstrip("-").isdigit() or not nv[0][metric].lstrip("-").isdigit():
                reason="missing_numeric_actual"
            elif int(value)!=int(nv[0][metric]):
                reason="final_sources_disagree"
        if reason is None:
            book = gamebooks[g+"|"+bucket]
            name_parts = canonical(p).split()
            name_key = name_parts[0][0] + name_parts[-1]
            team_alias = {"CLV":"CLE","BLT":"BAL","WSH":"WAS","HST":"HOU","LVR":"LV","LA":"LAR"}
            matches_book = [x for x in csv.DictReader(book["content"].splitlines())
                            if x["scope"]=="final" and x["is_total"]=="false"
                            and x["nflverse_game_id"]==g
                            and team_alias.get(x["team_abbr"],x["team_abbr"])==team
                            and canonical(x["player"])==name_key]
            field = "rec" if metric=="receptions" else "yds"
            if len(matches_book)!=1:
                reason="no_unique_official_gamebook_final_stat_row"
            elif not matches_book[0][field].lstrip("-").isdigit() or int(matches_book[0][field])!=int(value):
                reason="official_gamebook_disagrees"
        common = {"game_id":g,"original_player":p,"market":metric,"book":r["book"],"side":r["side"],"line":r["line"],"original_content_hash":r["content_hash"]}
        if reason is not None:
            unresolved[key] = dict(common,reason=reason)
            continue
        result = settle(int(value), r["line"], r["side"])
        assert result is not None
        settled[key] = dict(common,result=result,actual=int(value),team=team,nflverse_player_id=nv[0]["player_id"],
            nflverse_name=nv[0]["player_display_name"],espn_player_id=a["id"],espn_name=a["displayName"],
            espn_filename=name,espn_sha256=blob,original_espn_sha256_matches=(blob==r["evidence"]["espn_box_sha256"]),
            official_gamebook_player=matches_book[0]["player"],official_gamebook_commit=gamebook_ref,
            official_gamebook_path=book["path"],official_gamebook_blob=book["blob"])
    assert len(targets)==78 and len(settled)+len(unresolved)==len(targets)
    result = {"schema":"week14-directional-research-settlement-addendum/1","original_ledger_sha256":sha(ledger),
        "nflverse_source":"https://github.com/nflverse/nflverse-data/releases/download/stats_player/stats_player_week_2026.csv",
        "nflverse_sha256":sha(stats),"scope":"only known Over/Under with originally unknown settlement; no absent-row zeros; original forecast and grade records unchanged",
        "projection_ready":False,"production_weight":0.0,"settlement_totals":dict(collections.Counter(r["result"] for r in settled.values())),
        "settled":settled,"unresolved":unresolved}
    path = output
    path.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(len(settled),len(unresolved),result["settlement_totals"],sha(path))
    print(collections.Counter((r["original_player"],r.get("actual"),r.get("reason")) for r in {**unresolved,**settled}.values()))
    print("original ESPN evidence hash agrees",sum(r["original_espn_sha256_matches"] for r in settled.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--nflverse", type=Path, required=True)
    parser.add_argument("--gamebook-inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.checkout, args.ledger, args.nflverse, args.gamebook_inputs, args.output)

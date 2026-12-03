import concurrent.futures, json, re, subprocess, urllib.request
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import argparse
from snapshots.score import score

TEAM_NAMES={
 "ATL":"Atlanta Falcons","MIN":"Minnesota Vikings","BAL":"Baltimore Ravens","HOU":"Houston Texans",
 "CHI":"Chicago Bears","DET":"Detroit Lions","PHI":"Philadelphia Eagles","DAL":"Dallas Cowboys",
 "NO":"New Orleans Saints","CIN":"Cincinnati Bengals","NYG":"New York Giants","IND":"Indianapolis Colts",
 "NYJ":"New York Jets","MIA":"Miami Dolphins","SEA":"Seattle Seahawks","SF":"San Francisco 49ers",
 "TEN":"Tennessee Titans","JAX":"Jacksonville Jaguars","WAS":"Washington Commanders","ARI":"Arizona Cardinals",
}
COHORT_SHA="0779603f310da7fdb0ffda27f3ac4ed815980428"
PR_SERVER_TIME="2026-11-26T14:12:32Z"
def dt(x): return datetime.fromisoformat(x)
def h(path): return sha256(path.read_bytes()).hexdigest()
def final_from_book(row):
    gid, actual, n, checksum, url=row
    with urllib.request.urlopen(url, timeout=30) as f:
        assert f.status==200 and f.headers.get_content_type()=="application/pdf",gid
        b=f.read()
    assert b.startswith(b"%PDF-") and len(b)==int(n) and sha256(b).hexdigest()==checksum,gid
    first=subprocess.run(["pdftotext","-f","1","-l","1","-layout","-","-"],input=b,capture_output=True,check=True).stdout.decode()
    m=re.search(r"Date: [A-Za-z]+,\s*(\d\d/\d\d/\d{4}).*?Start Time: (\d{1,2}:\d\d [AP]M) ([ECMP]ST)",first)
    assert m,gid
    date,hour,tz=m.groups()
    offset={"EST":-5,"CST":-6,"MST":-7,"PST":-8}[tz]
    observed=datetime.strptime(f"{date} {hour}","%m/%d/%Y %I:%M %p").replace(tzinfo=timezone(timedelta(hours=offset)))
    assert observed==dt(actual), (gid,observed,actual)
    def line(which):
        game_line=next(x for x in first.splitlines() if x.startswith(which))
        team=re.split(r"\s{2,}",game_line.split(":",1)[1].strip(),maxsplit=1)[0]
        values=[int(x) for x in re.findall(r"\b\d+\b",game_line)]
        assert len(values) in (5,6) and sum(values[:-1])==values[-1],(gid,which,values)
        return team, values
    away,a=line("VISITOR:")
    home,g=line("HOME:")
    return {"status":"STATUS_FINAL","source":url,"source_kind":"official_nfl_gamebook",
            "source_sha256":checksum,"source_bytes":int(n),"kickoff_actual_utc":actual,
            "actual_kickoff_source":"NFL Game Summary, printed Start Time, with printed timezone",
            "home_team_gamebook":home,"away_team_gamebook":away,
            "home_score":g[-1],"away_score":a[-1],"quarters":{f"q{i+1}":[g[i],a[i]] for i in range(len(g)-1)},
            "retrieved_utc":datetime.now(timezone.utc).isoformat()}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("root",type=Path); a=ap.parse_args()
    r=a.root.resolve()
    rows=[line.split() for line in (r/"official_gamebooks.tsv").read_text().splitlines()[1:]]
    assert len(rows)==len({x[0] for x in rows})==10
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        finals=list(ex.map(final_from_book,rows))
    receipts=[]
    for row,final in zip(rows,finals):
        gid=row[0]
        lock,=sorted((r/"pr134-snapshots"/gid).glob("*/LOCK.json"))
        lk=json.loads(lock.read_bytes())
        assert lk["game_id"]==gid and lk["sim"]["n"]==100000 and not lk["code_dirty"] and lk["asof_checks"]=="PASS"
        assert dt(lk["locked_utc"])<=dt(PR_SERVER_TIME)<dt(final["kickoff_actual_utc"])
        assert not lk["projection_ready"] and lk["research_only"]
        stamp=h(lock); folder=lock.parent
        configs=[x for p in sorted((folder/"inputs").glob("*.json")) if (x:=json.loads(p.read_bytes())).get("config_id")==lk["config_id"]]
        assert len(configs)==1
        game=configs[0]["game"]
        assert game["away"]==gid.split("_")[2] and game["home"]==gid.split("_")[3],game
        assert TEAM_NAMES[game["away"]]==final["away_team_gamebook"] and TEAM_NAMES[game["home"]]==final["home_team_gamebook"],(game,final)
        allowed={final["away_team_gamebook"],final["home_team_gamebook"]}
        summary=json.loads((folder/"summary.json").read_bytes())
        assert all(x["side"] in allowed for x in summary.get("vs_market",[]) if x["market"] in {"spread","moneyline"}),gid
        # Grader compares book-side full names. The original configuration often contains codes only.
        result=score(folder,final,dict(game,home_name=final["home_team_gamebook"]))
        assert h(lock)==stamp and all(h(folder/path)==hh for path,hh in lk["files"].items())
        receipts.append({"game_id":gid,"lock_dir":folder.name,"lock_sha256":stamp,"source_code_commit":lk["code_commit"],
                         "frozen_arrays_sha256":lk["files"]["sim_arrays.npz"],"score_sha256":h(folder/"SCORE.json"),
                         "final":final,"metrics":result["metrics"]})
        print(gid,final["away_score"],final["home_score"],"verified original LOCK bytes + new research SCORE",flush=True)
    m={"status":"RESEARCH_SCORED_NOT_STRICT_GATE_VALIDATED","original_pr_head":COHORT_SHA,"pr134_latest_upstream_event_utc":PR_SERVER_TIME,
       "draft_off_main":True,"strict_qualifying":False,"strict_blocker":"PR #139: G0–G7 PASS absent; published Week 12 lock candidates do not qualify.","projection_ready":False,"receipts":receipts}
    (r/"RESEARCH_SCORING_MANIFEST.json").write_text(json.dumps(m,indent=2)+"\n")
if __name__=="__main__":main()

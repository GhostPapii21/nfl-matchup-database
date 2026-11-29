"""Public Sharp 2026 team-level offensive personnel and line tables.

This uses two publicly viewable HTML tables, not paid endpoints. Fail closed if
table shape, team identity or expected 32-team coverage changes. Writes to a
local, reproducible 2026 scouting snapshot, never the original 2025 data.
"""
from __future__ import annotations
import argparse
import json
import re
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

PAGES = {
    "line":"https://www.sharpfootballanalysis.com/stats-nfl/nfl-offensive-line-stats/",
    "personnel":"https://www.sharpfootballanalysis.com/stats-nfl/nfl-offensive-personnel/",
}
NAMES = {
"Arizona Cardinals":"ARI","Atlanta Falcons":"ATL","Baltimore Ravens":"BAL",
"Buffalo Bills":"BUF","Carolina Panthers":"CAR","Chicago Bears":"CHI",
"Cincinnati Bengals":"CIN","Cleveland Browns":"CLE","Dallas Cowboys":"DAL",
"Denver Broncos":"DEN","Detroit Lions":"DET","Green Bay Packers":"GB",
"Houston Texans":"HOU","Indianapolis Colts":"IND","Jacksonville Jaguars":"JAX",
"Kansas City Chiefs":"KC","Los Angeles Chargers":"LAC","Los Angeles Rams":"LA",
"Las Vegas Raiders":"LV","Miami Dolphins":"MIA","Minnesota Vikings":"MIN",
"New England Patriots":"NE","New Orleans Saints":"NO","New York Giants":"NYG",
"New York Jets":"NYJ","Philadelphia Eagles":"PHI","Pittsburgh Steelers":"PIT",
"San Francisco 49ers":"SF","Seattle Seahawks":"SEA","Tampa Bay Buccaneers":"TB",
"Tennessee Titans":"TEN","Washington Commanders":"WAS",
}


class _Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.depth=0
        self.tables=[]
        self.current=[]
        self.row=None
        self.cell=None

    def handle_starttag(self,tag,attrs):
        if tag=="table":
            if self.depth==0:self.current=[]
            self.depth+=1
        elif self.depth==1 and tag=="tr":
            self.row=[]
        elif self.depth==1 and self.row is not None and tag in ("td","th"):
            self.cell=[]

    def handle_data(self,data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self,tag):
        if tag in ("td","th") and self.cell is not None and self.row is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell=None
        elif tag=="tr" and self.row is not None:
            if self.row:self.current.append(self.row)
            self.row=None
        elif tag=="table" and self.depth:
            self.depth-=1
            if self.depth==0:
                self.tables.append(self.current)
                self.current=[]


def parse(page,kind):
    if kind not in PAGES:raise ValueError(kind)
    parser=_Tables()
    parser.feed(page.decode("utf8","ignore") if isinstance(page,bytes) else page)
    if not parser.tables:raise ValueError("no tables")
    table=parser.tables[0]
    hdr=table[0]
    expected=(["Team","Pressure Rate Allowed","No Blitz Pressure Rate Allowed",
               "Time to Throw","Yards Before Contact Per RB Rush","Rush Stuff Rate"]
              if kind=="line" else
              ["#","Offense","11","12","13","21","22","2+ TE","2+ RB","3+ WR","Plays"])
    if hdr!=expected:raise ValueError("unexpected "+kind+" columns "+repr(hdr))
    data={}
    for cells in table[1:]:
        if len(cells)!=len(expected):
            continue
        if kind=="line":
            name=cells[0]
            code=NAMES.get(name)
            if not code:raise ValueError("unrecognized line team "+name)
            vals=[float(x.rstrip("%")) for x in cells[1:]]
            if any(x<0 or x>100 for x in [vals[0],vals[1],vals[4]]):
                raise ValueError("line percent out of range")
            data[code]={"pressure_rate_allowed":round(vals[0]/100,4),
                        "pressure_rate_no_blitz_allowed":round(vals[1]/100,4),
                        "team_time_to_throw_sec":vals[2],
                        "yards_before_contact_per_rb_rush":vals[3],
                        "rush_stuff_rate":round(vals[4]/100,4)}
        else:
            match=re.match(r"^([A-Z]{2,3})\s",cells[1])
            if not match:raise ValueError("unknown personnel team "+cells[1])
            code=match.group(1)
            code={"LAR":"LA","WSH":"WAS","JAC":"JAX"}.get(code,code)
            if code not in NAMES.values():
                raise ValueError("unexpected personnel team "+code)
            vals=[float(x.rstrip("%"))/100 for x in cells[2:-1]]
            plays=int(cells[-1].replace(",",""))
            if plays<=0 or any(not 0<=v<=1 for v in vals):
                raise ValueError("invalid personnel percentages")
            data[code]={"packages":{key:round(value,3) for key,value in zip(expected[2:-1],vals)},
                        "plays":plays}
        if code in data and any(not isinstance(x,dict) for x in data[code].values()):
            pass
    if len(data)!=32:
        raise ValueError(f"expected 32 teams in {kind}, got {len(data)}")
    return data


def fetch(url):
    if url not in PAGES.values():
        raise ValueError("Sharp domain URL not allowlisted")
    req=urllib.request.Request(url,headers={"User-Agent":"NFL-matchup-research/0.1"})
    with urllib.request.urlopen(req,timeout=18) as response:
        if response.status!=200:raise OSError(f"HTTP {response.status}")
        return response.read()


def capture(out, getter=fetch, now=None):
    # Complete both captures before writing so a failure cannot leave half of
    # a new two-source snapshot masquerading as complete.
    values={kind:parse(getter(url),kind) for kind,url in PAGES.items()}
    if set(values["line"])!=set(values["personnel"]):
        raise ValueError("sources have different teams")
    doc={"schema":"sharp-public-team-scouting/1","season":2026,
         "retrieved_utc":(now or datetime.now(timezone.utc)).isoformat(),
         "sources":PAGES,"kind":"public_2026_team_aggregates",
         "games_through_week":"UNVERIFIED_ON_PAGE",
         "teams":{t:{"line":values["line"][t],"personnel":values["personnel"][t]}
                  for t in sorted(values["line"])}}
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(doc,indent=2)+"\n")
    return doc


def main(argv=None):
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args(argv)
    doc=capture(args.out)
    print(json.dumps({"status":"MEASURED_PUBLIC_2026","teams":len(doc["teams"]),
                      "captured_utc":doc["retrieved_utc"],"out":str(args.out)}))
    return 0

if __name__=="__main__":
    raise SystemExit(main())

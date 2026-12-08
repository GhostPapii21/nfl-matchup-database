import concurrent.futures, datetime, hashlib, re, subprocess, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parent
lines=[x.split() for x in (root/'official_gamebooks.tsv').read_text().splitlines()[1:] if x.strip()]
assert len(lines)==len({x[0] for x in lines})==19
zones={'NYJ':'America/New_York','NYG':'America/New_York','KC':'America/Chicago','CAR':'America/New_York','WAS':'America/New_York','DEN':'America/Denver','BUF':'America/New_York','SF':'America/Mexico_City','CHI':'America/Chicago','LAC':'America/Los_Angeles','PHI':'America/New_York','DET':'America/New_York','DAL':'America/Chicago','TB':'America/New_York','PIT':'America/New_York','CLE':'America/New_York'}
def verify(row):
    game,actual,n,sha,v,pdf=row
    url=f'https://static.www.nfl.com/image/upload/v{v}/gamecenter/{pdf}.pdf'
    with urllib.request.urlopen(url,timeout=15) as resp:
        assert resp.status==200 and resp.headers.get_content_type()=='application/pdf',(game,resp.status)
        b=resp.read()
    assert b.startswith(b'%PDF-') and len(b)==int(n) and hashlib.sha256(b).hexdigest()==sha,game
    p=subprocess.run(['pdftotext','-f','1','-l','1','-layout','-','-'],input=b,capture_output=True,check=True).stdout.decode()
    m=re.search(r'Start Time\s*:?\s*(\d{1,2}:\d{2})\s*(AM|PM)',p,re.I)
    assert m,(game,p[:550])
    local=datetime.datetime.fromisoformat(actual).astimezone(ZoneInfo(zones[game.split('_')[-1]]))
    assert local.strftime('%I:%M %p').lstrip('0')==' '.join(m.groups()).upper(),(game,local,m.groups())
    return game, actual, n, sha, url
print('game_id\tactual_kickoff_utc\tbytes\tsha256\tofficial_gamebook_url')
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
    for row in ex.map(verify,lines): print('\t'.join(row))

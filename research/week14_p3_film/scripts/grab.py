import sys, json, asyncio, subprocess, os, re
from playwright.async_api import async_playwright
async def find(url):
    seen=[]
    async with async_playwright() as p:
        b=await p.chromium.launch()
        pg=await b.new_page(viewport={'width':1280,'height':800})
        pg.on('request', lambda r: seen.append(r.url) if ('lura.live' in r.url and '.m3u8' in r.url) else None)
        await pg.goto(url, timeout=60000); await pg.wait_for_timeout(8000)
        try: await pg.click('[aria-label*="Play" i]', timeout=3000)
        except Exception: pass
        for _ in range(30):
            if any('master.m3u8' in s for s in seen): break
            await pg.wait_for_timeout(1000)
        await b.close()
    return seen
gid, url = sys.argv[1], sys.argv[2]
out='/tmp/w14p3/vid'
seen = asyncio.run(find(url))
master=[s for s in seen if 'master.m3u8' in s]
subs=[s for s in seen if 'subs.m3u8' in s]
res={'game_id':gid,'page':url,'master_found':bool(master),'subs_found':bool(subs)}
if master:
    # pick lowest bandwidth video variant via ffprobe-free parse
    import urllib.request
    m=urllib.request.urlopen(master[0], timeout=30).read().decode()
    res['master_head']=m[:300]
    from urllib.parse import urljoin
    lines=m.splitlines(); var=[]
    for i,l in enumerate(lines):
        if l.startswith('#EXT-X-STREAM-INF'):
            h=re.search(r'RESOLUTION=\d+x(\d+)',l); var.append((int(h.group(1)) if h else 0, urljoin(master[0],lines[i+1])))
    var.sort(); pick=[v for v in var if v[0]<=540] or var
    res['variant_height']=pick[-1][0]
    r=subprocess.run(['ffmpeg','-y','-loglevel','error','-i',pick[-1][1],'-c','copy','-t','900',f'{out}/{gid}.mp4'],capture_output=True,text=True,timeout=600)
    res['ffmpeg_rc']=r.returncode; res['ffmpeg_err']=r.stderr[-300:]
    if subs:
        r2=subprocess.run(['ffmpeg','-y','-loglevel','error','-i',subs[0],f'{out}/{gid}.vtt'],capture_output=True,text=True,timeout=120)
        res['subs_rc']=r2.returncode; res['subs_err']=r2.stderr[-200:]
print(json.dumps(res))

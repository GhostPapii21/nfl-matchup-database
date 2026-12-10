#!/usr/bin/env python3
"""chart_full_game.py - snap-by-snap charting of one full-game film asset (research only, shadow mode).
Pipeline: download asset -> auto-locate scorebug -> sample every 2 s (scorebug crop + tiny frame)
-> OCR scorebug (rapidocr) -> align every nflverse pbp play by quarter / game clock / down&distance
-> join FTN charting -> extract pre/post-snap stills (box only, never committed) -> write CSV + summary -> delete video.
Fields from data are labelled source=pbp/ftn; fields from video are labelled source=video. Nothing is invented:
a field with no source is 'unknown'. Run with /workspace/rcv-layer/ocr_venv/bin/python."""
import os
os.environ.setdefault('OMP_NUM_THREADS', '1')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import sys, re, json, subprocess, shutil, glob, time, datetime, hashlib
import numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor

FM = '/workspace/rcv-layer/closed_loop/film_mechanisms'
NV = '/workspace/wt-film-wf-20261210/data/historical/nflverse'
PBP = NV + '/pbp_2026_w1_13_pulled_20261208T1827ET.parquet'
FTN = NV + '/ftn_charting_2026_pulled_20261210T0428Z.parquet'
WORK = '/workspace/tmp/film_work/chart'
REPO = 'GhostPapii21/nfl-film-archive'
MIN_FREE_GB = 8.0

def now_et():
    return subprocess.run(['date', '+%Y-%m-%dT%H:%M:%S%z'], capture_output=True, text=True).stdout.strip()

def free_gb(p='/workspace'):
    s = shutil.disk_usage(p); return s.free / 1e9

def sh(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if r.returncode != 0: raise RuntimeError(cmd + '\n' + r.stderr[-2000:])
    return r.stdout

ORD = {'1ST': 1, '2ND': 2, '3RD': 3, '4TH': 4}
DD_RE = re.compile(r'(1ST|2ND|3RD|4TH|1S|2N|3R|4T)\s*&\s*(GOAL|G0AL|GOAI|G0AI|GL|INCHES|INCH|\d{1,2})')
CLK_RE = re.compile(r'(?<![:\d])(\d{1,2}):(\d{2})(?!\d)')
Q_RE = re.compile(r'^(1ST|2ND|3RD|4TH|OT)\b')

def parse(tokens):
    out = {'qtr': None, 'clock': None, 'down': None, 'dist': None}
    for tok in tokens:
        t = tok.upper().replace(' ', ' ').strip()
        m = DD_RE.search(t.replace(' ', ''))
        if m and out['down'] is None:
            d = m.group(1)[:2]
            out['down'] = {'1S': 1, '2N': 2, '3R': 3, '4T': 4}.get(d)
            g = m.group(2)
            out['dist'] = 'G' if g.startswith('G') else ('I' if g.startswith('INCH') else int(g))
            continue
        if '&' in t: continue
        mq = Q_RE.match(t)
        if mq and out['qtr'] is None:
            out['qtr'] = 5 if mq.group(1) == 'OT' else ORD[mq.group(1)]
        mc = CLK_RE.search(t)
        if mc and out['clock'] is None:
            mm, ss = int(mc.group(1)), int(mc.group(2))
            if mm <= 15 and ss < 60: out['clock'] = mm * 60 + ss
    return out

_ENG = None
def ocr_one(path):
    global _ENG
    if _ENG is None:
        from rapidocr_onnxruntime import RapidOCR
        try:
            _ENG = RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1)
        except TypeError:
            _ENG = RapidOCR()
    r, _ = _ENG(path)
    return [x[1] for x in (r or [])]

def ocr_boxes(path):
    from rapidocr_onnxruntime import RapidOCR
    r, _ = RapidOCR()(path)
    return r or []

def calibrate(video, dur, w, h):
    """Find the scorebug: OCR whole frames at 2x and take the union box of the clock and down&distance tokens."""
    boxes = []
    for frac in [0.12, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.88]:
        p = f'{WORK}/cal.png'
        sh(f'ffmpeg -loglevel error -y -ss {dur*frac:.1f} -i "{video}" -frames:v 1 -vf scale={w*2}:{h*2} {p}')
        r = ocr_boxes(p)
        clk = [b for b in r if CLK_RE.search(b[1]) and not b[1].strip().startswith(':')]
        dd = [b for b in r if DD_RE.search(b[1].upper().replace(' ', ''))]
        if clk and dd:
            pts = np.array([pt for b in (clk[:1] + dd[:1]) for pt in b[0]]) / 2.0
            boxes.append([pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max()])
    if not boxes: return None, 0
    b = np.median(np.array(boxes), axis=0)
    x0 = max(0, int(b[0] - 0.35 * w * 0.2)); x1 = min(w, int(b[2] + 0.35 * w * 0.2))
    y0 = max(0, int(b[1] - 0.04 * h)); y1 = min(h, int(b[3] + 0.06 * h))
    return (x0, y0, x1 - x0, y1 - y0), len(boxes)

def main(game_id, asset, tag):
    t_start = now_et()
    os.makedirs(WORK, exist_ok=True)
    outdir = f'{FM}/charting'; os.makedirs(outdir, exist_ok=True)
    stills = f'{FM}/frames_local/charting/{game_id}'; os.makedirs(stills, exist_ok=True)
    log = {'game_id': game_id, 'asset': asset, 'release_tag': tag, 'started_et': t_start}
    if free_gb() < MIN_FREE_GB + 2: raise SystemExit(f'LOW_DISK {free_gb():.1f}GB')
    video = f'{WORK}/{asset}'
    if not os.path.exists(video):
        sh(f'gh release download -R {REPO} {tag} -p "{asset}" -D {WORK} --clobber')
    log['downloaded_et'] = now_et()
    sha = sh(f'sha256sum "{video}"').split()[0]
    probe = json.loads(sh(f'ffprobe -v error -show_entries stream=width,height:format=duration -of json "{video}"'))
    w = [s for s in probe['streams'] if 'width' in s][0]['width']; h = [s for s in probe['streams'] if 'width' in s][0]['height']
    dur = float(probe['format']['duration'])
    log.update(sha256=sha, width=w, height=h, duration_s=dur)
    print('calibrating', now_et(), flush=True)
    crop, ncal = calibrate(video, dur, w, h)
    print('crop', crop, ncal, now_et(), flush=True)
    log['scorebug_crop'] = crop; log['calibration_frames'] = ncal
    if crop is None: raise SystemExit('NO_SCOREBUG_FOUND')
    cx, cy, cw, ch = crop
    ocrp = f'{outdir}/{game_id}_scorebug_ocr.jsonl'
    if os.path.exists(ocrp) and os.environ.get('RESUME_OCR') == '1':
        frames = [json.loads(l) for l in open(ocrp)]; n = len(frames); green = np.array([fr['green'] for fr in frames]); bugdir = f'{WORK}/bug_{game_id}'
        print('resumed OCR from', ocrp, n, now_et(), flush=True)
    else:
        bugdir = f'{WORK}/bug_{game_id}'; shutil.rmtree(bugdir, ignore_errors=True); os.makedirs(bugdir)
        sc = max(2.0, 150.0 / ch)
        sh(f'ffmpeg -loglevel error -y -i "{video}" -filter_complex "[0:v]fps=0.5,split=2[a][b];[a]crop={cw}:{ch}:{cx}:{cy},scale={int(cw*sc)//2*2}:{int(ch*sc)//2*2}[c];[b]scale=64:36[d]" '
           f'-map "[c]" {bugdir}/b_%05d.png -map "[d]" -f rawvideo -pix_fmt rgb24 {bugdir}/tiny.raw')
        files = sorted(glob.glob(f'{bugdir}/b_*.png'))
        raw = np.fromfile(f'{bugdir}/tiny.raw', dtype=np.uint8)
        n = min(len(files), raw.size // (64 * 36 * 3))
        tiny = raw[: n * 64 * 36 * 3].reshape(n, 36, 64, 3).astype(int)
        r_, g_, b_ = tiny[..., 0], tiny[..., 1], tiny[..., 2]
        green = ((g_ > r_ + 12) & (g_ > b_ + 12) & (g_ > 60)).mean(axis=(1, 2))
        texts = []
        with ProcessPoolExecutor(6) as ex:
            for k, tx in enumerate(ex.map(ocr_one, files[:n], chunksize=16)):
                texts.append(tx)
                if k % 250 == 0: print('ocr', k, n, now_et(), flush=True)
        frames = []
        for i in range(n):
            p = parse(texts[i]); p.update(t=i * 2.0, green=round(float(green[i]), 3), raw=texts[i]); frames.append(p)
        with open(f'{outdir}/{game_id}_scorebug_ocr.jsonl', 'w') as f:
            for fr in frames: f.write(json.dumps(fr) + '\n')
    log['ocr_frames'] = n; log['ocr_frames_with_clock'] = sum(1 for x in frames if x['clock'] is not None and x['qtr'])
    log['ocr_done_et'] = now_et()

    pbp = pd.read_parquet(PBP)
    g = pbp[pbp.game_id == game_id].sort_values(['qtr', 'game_seconds_remaining', 'play_id'], ascending=[True, False, True]) if False else pbp[pbp.game_id == game_id].sort_values('play_id')
    if g.empty: raise SystemExit('GAME_NOT_IN_PBP ' + game_id)
    ftn = pd.read_parquet(FTN)
    ftn = ftn[ftn.nflverse_game_id == game_id].rename(columns={'nflverse_play_id': 'play_id'})
    keep_ftn = [c for c in ['qb_location', 'n_offense_backfield', 'n_defense_box', 'is_no_huddle', 'is_motion', 'is_play_action', 'is_screen_pass', 'is_rpo', 'is_trick_play', 'is_qb_out_of_pocket', 'is_interception_worthy', 'is_throw_away', 'read_thrown', 'is_catchable_ball', 'is_contested_ball', 'is_drop', 'n_blitzers', 'n_pass_rushers', 'starting_hash'] if c in ftn.columns]
    g = g.merge(ftn[['play_id'] + keep_ftn], on='play_id', how='left')
    F = pd.DataFrame(frames)
    rows = []; prev_t = -1.0
    for _, p in g.iterrows():
        if pd.isna(p.get('time')) or p.get('play_type') is None or (isinstance(p.get('play_type'), float)):
            continue
        mm, ss = str(p['time']).split(':'); psec = int(mm) * 60 + int(ss); q = int(p['qtr'])
        cand = F[(F.t > prev_t) & (F.t < prev_t + 900 if prev_t >= 0 else F.t >= 0) & (F.qtr == q) & F.clock.notna() & (F.clock >= psec) & (F.clock <= psec + 45)]
        method = None; snap_t = None
        if pd.notna(p.get('down')):
            dn = int(p['down']); gtg = int(p.get('goal_to_go') or 0) == 1
            want = 'G' if gtg else int(p['ydstogo'])
            m = cand[(cand.down == dn) & ((cand.dist == want) | ((cand.dist == 'I') & (want == 1)))]
            if len(m):
                # last pre-snap frame of the matching run (contiguous within 60 s of the first match)
                m = m[m.t <= m.t.iloc[0] + 120]
                last = m.iloc[-1]; snap_t = float(last.t) + float(last.clock - psec); method = 'qtr+clock+down&dist'
            else:
                m = cand[cand.down == dn]
                if len(m):
                    m = m[m.t <= m.t.iloc[0] + 120]; last = m.iloc[-1]
                    snap_t = float(last.t) + float(last.clock - psec); method = 'qtr+clock+down'
        else:
            m = cand[cand.clock == psec]
            if len(m):
                m = m[m.t <= m.t.iloc[0] + 120]; snap_t = float(m.iloc[-1].t); method = 'qtr+clock (no down)'
        if snap_t is not None: prev_t = snap_t - 1
        vis = 'not_aligned'; gr = None
        if snap_t is not None:
            i = int(max(0, min(n - 1, round((snap_t - 1) / 2.0)))); gr = float(green[i])
            vis = 'snap_wide_view' if 0.30 <= gr <= 0.92 else 'aligned_not_wide (replay/closeup/graphic at sampled snap)'
        def gv(c):
            v = p.get(c); return None if v is None or (isinstance(v, float) and np.isnan(v)) else v
        pressure = []
        for c in ['sack', 'qb_hit', 'qb_scramble']:
            if gv(c) == 1: pressure.append(c)
        if gv('is_qb_out_of_pocket') is True or gv('is_qb_out_of_pocket') == 1: pressure.append('ftn_out_of_pocket')
        rows.append({
            'game_id': game_id, 'play_id': int(p['play_id']), 'qtr': q, 'time': p['time'], 'down': gv('down'), 'ydstogo': gv('ydstogo'),
            'yardline_100': gv('yardline_100'), 'posteam': gv('posteam'), 'defteam': gv('defteam'), 'play_type': gv('play_type'),
            'video_snap_t_s': None if snap_t is None else round(snap_t, 1), 'align_method': method, 'visibility': vis, 'green_frac_at_snap': gr,
            'shotgun_pbp': gv('shotgun'), 'no_huddle_pbp': gv('no_huddle'), 'qb_location_ftn': gv('qb_location'),
            'n_offense_backfield_ftn': gv('n_offense_backfield'), 'box_count_ftn': gv('n_defense_box'), 'n_blitzers_ftn': gv('n_blitzers'),
            'n_pass_rushers_ftn': gv('n_pass_rushers'), 'motion_ftn': gv('is_motion'), 'play_action_ftn': gv('is_play_action'),
            'screen_ftn': gv('is_screen_pass'), 'rpo_ftn': gv('is_rpo'), 'pressure_pbp_ftn': '|'.join(pressure) if pressure else ('none_recorded' if gv('pass') == 1 else None),
            'run_location_pbp': gv('run_location'), 'run_gap_pbp': gv('run_gap'), 'rusher_pbp': gv('rusher_player_name'),
            'pass_location_pbp': gv('pass_location'), 'pass_length_pbp': gv('pass_length'), 'air_yards_pbp': gv('air_yards'),
            'target_pbp': gv('receiver_player_name'), 'passer_pbp': gv('passer_player_name'), 'yards_gained_pbp': gv('yards_gained'),
            'epa_pbp': None if gv('epa') is None else round(float(gv('epa')), 3), 'success_pbp': gv('success'), 'touchdown_pbp': gv('touchdown'),
            'interception_pbp': gv('interception'), 'penalty_pbp': gv('penalty'),
            'formation_video': 'not_charted', 'personnel_video': 'unknown', 'shell_video': 'not_charted',
            'desc': (gv('desc') or '')[:180],
        })
    df = pd.DataFrame(rows)
    # stills for aligned scrimmage plays (box only; copyrighted, never committed)
    nst = 0
    for _, r in df[df.video_snap_t_s.notna() & df.play_type.isin(['run', 'pass', 'qb_kneel', 'qb_spike', 'no_play', 'punt', 'field_goal'])].iterrows():
        for lab, dt in [('pre', -1.0), ('post', 2.5)]:
            tt = max(0.0, float(r.video_snap_t_s) + dt)
            if tt > dur - 1.0: continue  # beyond end of video: no still (guard added Dec 10 after NE_BUF crash)
            try:
                sh(f'ffmpeg -loglevel error -y -ss {tt:.1f} -i "{video}" -frames:v 1 -q:v 4 {stills}/{int(r.play_id)}_{lab}.jpg'); nst += 1
            except RuntimeError:
                pass  # still not extractable; chart_post marks the play not visible
    df.to_csv(f'{outdir}/{game_id}_plays.csv', index=False)
    scrim = df[df.play_type.isin(['run', 'pass'])]
    summ = {
        **log, 'pbp_source': os.path.basename(PBP), 'pbp_pulled': '2026-12-08 18:27 ET', 'ftn_source': os.path.basename(FTN), 'ftn_pulled': '2026-12-09 23:28 ET',
        'plays_total_pbp_rows_charted': int(len(df)), 'scrimmage_run_pass': int(len(scrim)),
        'aligned_all': int(df.video_snap_t_s.notna().sum()), 'aligned_scrimmage': int(scrim.video_snap_t_s.notna().sum()),
        'snap_wide_view_scrimmage': int((scrim.visibility == 'snap_wide_view').sum()),
        'not_aligned_scrimmage': int((scrim.visibility == 'not_aligned').sum()),
        'ftn_joined_scrimmage': int(scrim.box_count_ftn.notna().sum()), 'stills_extracted_box_only': nst,
        'finished_et': now_et(),
    }
    os.remove(video); shutil.rmtree(bugdir, ignore_errors=True)
    summ['video_deleted'] = not os.path.exists(video); summ['free_gb_after'] = round(free_gb(), 1)
    json.dump(summ, open(f'{outdir}/{game_id}_summary.json', 'w'), indent=1, default=str)
    with open(f'{FM}/film_processing_log.jsonl', 'a') as f: f.write(json.dumps({'event': 'snap_chart', **summ}, default=str) + '\n')
    print(json.dumps(summ, default=str))

if __name__ == '__main__':
    main(*sys.argv[1:4])

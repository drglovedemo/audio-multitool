"""Open five songs as separate copies of the app (like Explorer), 0-300 ms apart, app closed and open. Each line: which
songs started playing (more than one = an interruption) and the final queue order. Usage: verify.py 500"""
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from drive import env, wait, events, PY, RUN, ROOT, MUSIC, NO_WINDOW  # noqa
import drive
drive.BATCH = sys.argv[1]
names = ['3 song.mp3', '12 song.mp3', '1 song.mp3', '5 song.mp3', '2 song.mp3']   # deliberately shuffled

def scenario(mode, gap_ms):
    log = drive.S / f'log-verify-{drive.BATCH}-{mode}-{gap_ms}.jsonl'; log.unlink(missing_ok=True)
    name = f'probe-{uuid.uuid4().hex[:8]}'; e = env(log, name)
    procs = []
    server = None
    if mode == 'warm':
        server = subprocess.Popen([PY, RUN], env=e, cwd=ROOT, creationflags=NO_WINDOW)
        wait(log, lambda ev: any(x['ev'] == 'window_shown' for x in ev)); time.sleep(3)
    t0 = time.time()
    for n in names:
        procs.append(subprocess.Popen([PY, RUN, str(MUSIC / n)], env=e, cwd=ROOT, creationflags=NO_WINDOW))
        time.sleep(gap_ms / 1000)
    try:
        wait(log, lambda ev: [x for x in ev if x['ev'] == 'queue'] and len([x for x in ev if x['ev'] == 'queue'][-1]['order']) == 5, 40)
        time.sleep(1.5)
        ev = events(log)
        plays = [x['song'] for x in ev if x['ev'] == 'play_called' and x['t'] >= t0]
        last = [x for x in ev if x['ev'] == 'queue'][-1]
        batches = [(x['fresh'], x['late']) for x in ev if x['ev'] == 'handed' and (x['fresh'] or x['late'])]
        return {'mode': mode, 'gap_ms': gap_ms, 'plays': plays, 'order': last['order'], 'current': last['current'], 'batches': batches}
    finally:
        for p in procs + ([server] if server else []):
            if p.poll() is None: p.terminate()
            p.wait()

for mode in ('cold', 'warm'):
    for gap in (0, 30, 80, 150, 300):
        r = scenario(mode, gap)
        ok = r['plays'] == ['1 song.mp3'] or (len(r['plays']) == 1)
        print(json.dumps(r))

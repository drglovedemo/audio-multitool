"""Open-to-first-sound timing. Starts the real app with a timing probe (probe/sitecustomize.py) that
logs each step; the sound goes nowhere (``no_sound``) and settings are temporary. Usage, from the project folder:
    .venv/bin/python perf/open_timing/drive.py 500 out.json      (500 = BATCH_MS for the probe; pass the app's value)
Prints, for app closed (cold) and app open (warm), milliseconds from the open to each step; first_write = first sound
handed to the output (a real one needs some 40 ms more until it is heard). Windows: the same with .venv\\Scripts\\python.exe."""
import shutil
import tempfile
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)          # no console window on the screen

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get('PERF_ROOT') or HERE.parents[1])      # PERF_ROOT: another copy of the code, to compare
if os.name == 'nt':             # on an invisible desktop, one timing at a time (perf/hidden_desktop.py)
    sys.path.insert(0, str(HERE.parent))
    import hidden_desktop
    hidden_desktop.take_turn()

    def start(args, env, cwd):
        return hidden_desktop.run(args, env, cwd)
else:
    def start(args, env, cwd):
        return subprocess.Popen([str(a) for a in args], env=env, cwd=cwd, creationflags=NO_WINDOW)
S = Path(tempfile.gettempdir()) / 'multitool-open-timing'
S.mkdir(exist_ok=True)
PY = sys.executable; RUN = str(ROOT / 'run.pyw')
MUSIC = S / 'music'
MUSIC.mkdir(exist_ok=True)
for i in (1, 2, 3, 5, 12):
    if not (MUSIC / f'{i} song.mp3').exists():      # (Windows' clean-up may have taken the files and left the folder)
        subprocess.run([shutil.which('ffmpeg') or 'ffmpeg', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i',
                        f'sine=frequency={200 + i * 20}:duration=200', '-b:a', '192k', '-metadata', f'title=Song {i}',
                        str(MUSIC / f'{i} song.mp3')], check=True, creationflags=0x08000000 if os.name == 'nt' else 0)
BATCH = sys.argv[1] if __name__ == '__main__' else None

def env(log, name):
    cfg = S / f'cfg-{name}.json'
    cfg.write_text(json.dumps({'language': 'en', 'player': {'volume': 0, 'eq_on': False}}))
    e = dict(os.environ, PYTHONPATH=os.pathsep.join([str(HERE / 'probe'), str(ROOT), str(HERE.parent)]), PROBE_LOG=str(log), PROBE_BATCH_MS=BATCH,
             AUDIO_MULTITOOL_INSTANCE=name, AUDIO_MULTITOOL_CONFIG=str(cfg), AUDIO_MULTITOOL_MOTION='off',
             AUDIO_MULTITOOL_TRIAL=str(S / f'trial-{name}'))
    return e

def events(log):
    return [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []

def wait(log, pred, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        evs = events(log)
        if pred(evs): return evs
        time.sleep(0.01)
    raise TimeoutError(log)

def first(evs, name, after=0):
    return next(e['t'] for e in evs if e['ev'] == name and e['t'] >= after)

def breakdown(evs, t0):
    names = ['python_up', 'window_shown', 'arrived', 'handed', 'read_start', 'read_end', 'play_called',
             'sound_thread_play', 'sink_ready', 'decoder_started', 'first_decoded', 'first_write']
    out = {}
    for n in names:
        try: out[n] = round((first(evs, n, t0) - t0) * 1000)
        except StopIteration: pass
    sink = [e['ms'] for e in evs if e['ev'] == 'sink_ready' and e['t'] >= t0]
    if sink: out['sink_open_ms'] = sink[0]
    return out

def cold(song, i):
    log = S / f'log-cold-{BATCH}-{i}.jsonl'; log.unlink(missing_ok=True)
    name = f'probe-{uuid.uuid4().hex[:8]}'
    t0 = time.time()
    p = start([PY, RUN, str(song)], env(log, name), ROOT)
    try:
        evs = wait(log, lambda e: any(x['ev'] == 'first_write' for x in e))
        return breakdown(evs, t0)
    finally:
        p.terminate(); p.wait()

def warm(songs):
    log = S / f'log-warm-{BATCH}.jsonl'; log.unlink(missing_ok=True)
    name = f'probe-{uuid.uuid4().hex[:8]}'; e = env(log, name)
    p = start([PY, RUN], e, ROOT)
    results = []
    try:
        wait(log, lambda ev: any(x['ev'] == 'window_shown' for x in ev)); time.sleep(3)
        # (a virtual environment's python.exe starts a second process: ask the log who the running copy is)
        running = next(x['pid'] for x in events(log) if x['ev'] == 'window_shown')
        for song in songs:
            t0 = time.time()
            start([PY, RUN, str(song)], e, ROOT).wait()
            t_exit = time.time()
            evs = wait(log, lambda ev: any(x['ev'] == 'first_write' and x['t'] >= t0 for x in ev))
            b = breakdown([x for x in evs if x['pid'] == running or x['ev'] == 'python_up'], t0)
            b['second_copy_exit'] = round((t_exit - t0) * 1000)
            results.append(b); time.sleep(1.5)
    finally:
        p.terminate(); p.wait()
    return results

if __name__ != '__main__':
    BATCH = os.environ.get('PROBE_BATCH_MS', '500')
songs = sorted(MUSIC.glob('*.mp3'))
if __name__ == '__main__':
  res = {'batch_ms': int(BATCH), 'cold': [cold(songs[i % len(songs)], i) for i in range(int(os.environ.get('PERF_COLD', '4')))], 'warm': warm(songs)}
  Path(sys.argv[2]).write_text(json.dumps(res, indent=1))
  for k in ('cold', 'warm'):
    print(k)
    for r in res[k]: print('  ', r)

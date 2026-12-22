"""Diagnosis only: child processes that start damaged .exe files from 4 threads at once. raw = Windows directly, app = core.proc."""
import collections, subprocess, sys, tempfile, os
CHILD = r'''
import subprocess, sys, threading
sys.path.insert(0, '.')
mode, path = sys.argv[1:]
from core import proc
gate = threading.Barrier(4)
def work():
    for _ in range(25):
        gate.wait()
        try:
            subprocess.Popen([path], creationflags=0x08000000) if mode == 'raw' else proc.run([path])
        except Exception: pass
ts = [threading.Thread(target=work) for _ in range(4)]
[t.start() for t in ts]; [t.join() for t in ts]
'''
path = os.path.join(tempfile.mkdtemp(), 'ffprobe.exe'); open(path, 'wb').write(b'program')
for mode in ('raw', 'app'):
    codes = collections.Counter()
    for _ in range(100):
        try: codes[hex(subprocess.run([sys.executable, '-c', CHILD, mode, path], timeout=60).returncode & 0xFFFFFFFF)] += 1
        except subprocess.TimeoutExpired: codes['timeout'] += 1
    print('HAMMER', mode, dict(codes), flush=True)

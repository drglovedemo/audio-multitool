"""Diagnosis only: repeat test files in parallel, print real exit codes, collect output of the runs that died."""
import os, subprocess, sys, time, threading, collections
seconds, workers, args = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3:]
end, lock, codes = time.time() + seconds, threading.Lock(), collections.Counter()
FLAGS = 0x04000000 if os.name == 'nt' else 0        # CREATE_DEFAULT_ERROR_MODE: Windows writes a crash dump
os.makedirs('crash-out', exist_ok=True)
def work(w):
    n = 0
    while time.time() < end:
        n += 1
        out = f'crash-out/{w}-{n}.txt'
        with open(out, 'wb') as f:
            try:
                p = subprocess.Popen([sys.executable, '-X', 'faulthandler', '-m', 'pytest', '-v', '-s', *args],
                                     stdout=f, stderr=subprocess.STDOUT, creationflags=FLAGS)
                code = p.wait(400) & 0xFFFFFFFF
            except subprocess.TimeoutExpired:
                p.kill(); code = 'timeout'
        name = hex(code) if isinstance(code, int) else code
        with lock:
            codes[name] += 1
            if code != 0:
                text = open(out, encoding='utf-8', errors='replace').read().splitlines()
                print(f'##### worker {w} round {n} pid {p.pid} exit {name}', flush=True)
                print('\n'.join(line[:300] for line in text[-40:]), flush=True)
        if code == 0:
            os.remove(out)
ts = [threading.Thread(target=work, args=(i,)) for i in range(workers)]
[t.start() for t in ts]; [t.join() for t in ts]
print('COUNTS', dict(codes), flush=True)
sys.exit(0 if set(codes) == {'0x0'} else 1)

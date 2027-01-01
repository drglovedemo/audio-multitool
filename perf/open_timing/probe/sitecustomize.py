"""Timing probe for Audio Multitool: logs JSON lines (wall-clock times) to $PROBE_LOG. Not part of the app."""
import importlib.abc
import importlib.machinery
import json
import os
import sys
import threading
import time

LOG = os.environ.get('PROBE_LOG')
_lock = threading.Lock()

def ev(name, **kw):
    if not LOG:
        return
    with _lock, open(LOG, 'a') as f:
        f.write(json.dumps({'t': time.time(), 'ev': name, 'pid': os.getpid(), **kw}) + '\n')

ev('python_up')

def patch_single(m):
    if os.environ.get('PROBE_BATCH_MS'):
        m.BATCH_MS = int(os.environ['PROBE_BATCH_MS'])
    add = m.Incoming.add
    def a(self, paths, *rest, **more):
        if paths: ev('arrived', n=len(list(paths)))
        return add(self, paths, *rest, **more)
    m.Incoming.add = a
    emit_orig = m.Incoming.__init__
    def init(self, *x, **k):
        emit_orig(self, *x, **k)
        self.ready.connect(lambda paths, more: ev('handed', fresh=[] if more else paths, late=paths if more else []))
    m.Incoming.__init__ = init
    claim = m.claim
    def c(*x, **k):
        r = claim(*x, **k); ev('claimed', handed_over=r[0]); return r
    m.claim = c

def patch_logic(m):
    lm = m.load_many
    def w(*x, **k):
        ev('read_start'); r = lm(*x, **k); ev('read_end', n=len(r[0])); return r
    m.load_many = w

def patch_ui(m):
    P = m.PlayerTab
    st, ld = P._start, P._loaded
    def s(self, *x, **k):
        t = self.queue.current
        ev('play_called', song=t.path.name if t else None); return st(self, *x, **k)
    def l(self, *x, **k):
        r = ld(self, *x, **k)
        ev('queue', order=[t.path.name for t in self.queue.tracks],
           current=self.queue.current.path.name if self.queue.current else None)
        return r
    P._start, P._loaded = s, l

def patch_output(m):
    import no_sound                 # (perf/: nobody hears it)
    no_sound.use()
    F, S = m.Feeder, no_sound.Sink
    dp, es, bg = F._do_play, F._ensure_sink, F._begin
    state = {'armed': False}
    def p(self, *x, **k):
        ev('sound_thread_play'); state['armed'] = True; return dp(self, *x, **k)
    def e(self):
        t = time.time(); r = es(self); ev('sink_ready', ms=round((time.time() - t) * 1000, 1)); return r
    def b(self, *x, **k):
        r = bg(self, *x, **k); ev('decoder_started'); return r
    wr = S.write
    def w(self, data):
        n = wr(self, data)
        if n > 0 and state['armed']:
            state['armed'] = False; ev('first_write')
        return n
    F._do_play, F._ensure_sink, F._begin, S.write = p, e, b, w

def patch_stream(m):
    add = m.Decoder._add
    def a(self, chunk, *rest):
        if not getattr(self, '_probe_seen', False):
            self._probe_seen = True; ev('first_decoded')
        return add(self, chunk, *rest)
    m.Decoder._add = a

def patch_window(m):
    sh = m.MainWindow.show
    def s(self):
        r = sh(self); ev('window_shown'); return r
    m.MainWindow.show = s

PATCHES = {'app.single': patch_single, 'tools.player.logic': patch_logic, 'tools.player.ui': patch_ui,
           'core.sound.output': patch_output, 'core.sound.stream': patch_stream, 'app.window': patch_window}

class Finder(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path, target=None):
        if name not in PATCHES:
            return None
        spec = importlib.machinery.PathFinder.find_spec(name, path)
        if spec is None:
            return None
        loader, fix = spec.loader, PATCHES[name]
        orig = loader.exec_module
        def exec_module(module):
            orig(module); fix(module)
        loader.exec_module = exec_module
        return spec

if LOG:
    sys.meta_path.insert(0, Finder())

def patch_output_detail(m):
    F = m.Feeder
    for name in ('_make_eq', '_set_position', '_set_state', '_stop_decoder'):
        orig = getattr(F, name)
        def w(self, *a, _o=orig, _n=name, **k):
            t = time.time(); r = _o(self, *a, **k); d = (time.time() - t) * 1000
            if d > 5: ev('slow', what=_n, ms=round(d, 1))
            return r
        setattr(F, name, w)
    D = m.stream.Decoder if hasattr(m, 'stream') else None
    if D:
        st, ini = D.start, D.__init__
        def s(self):
            t = time.time(); r = st(self); ev('slow', what='Decoder.start', ms=round((time.time() - t) * 1000, 1)); return r
        def i(self, *a, **k):
            t = time.time(); r = ini(self, *a, **k); ev('slow', what='Decoder.__init__', ms=round((time.time() - t) * 1000, 1)); return r
        D.start, D.__init__ = s, i
    ao = m.AudioOutput.__init__
    def a(self, *x, **k):
        t = time.time(); r = ao(self, *x, **k); ev('slow', what='AudioOutput.__init__', ms=round((time.time() - t) * 1000, 1)); return r
    m.AudioOutput.__init__ = a

_po = PATCHES['core.sound.output']
PATCHES['core.sound.output'] = lambda m: (_po(m), patch_output_detail(m))

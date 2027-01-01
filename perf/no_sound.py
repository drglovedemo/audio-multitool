"""A sound output that makes no sound and takes as long as a real one, for the measuring tools: nobody hears them, and the computer's own outputs are never
opened (volume 0 would still open them).

    import no_sound; no_sound.use()         before the app plays anything: the Player, the DJ sets' player and "Listen" all go here
    python perf/no_sound.py run.pyw [song]  the whole app with it (``cold_start.py``, ``warm_open.py``)
"""
from __future__ import annotations

import runpy
import sys
import time
from pathlib import Path

RATE = 48000
heard: list = []            # functions called with the number of bytes each time sound is handed over (on the sound thread)


class Sink:
    def __init__(self, fmt, size: int):
        self.fmt, self.size, self.queued, self.held, self.last = fmt, size, 0, False, time.monotonic()

    def _play(self):
        now = time.monotonic()
        if not self.held:
            self.queued = max(0, self.queued - int((now - self.last) * self.fmt.rate) * self.fmt.frame_bytes)
        self.last = now

    def free(self):
        return self.size - self.buffered()

    def buffered(self):
        self._play()
        return self.queued

    def write(self, data):
        taken = min(len(data), self.free())
        self.queued += taken
        for listener in heard:
            listener(taken)
        return taken

    def state(self):
        return 'suspended' if self.held else 'active' if self.buffered() else 'idle'

    def error(self):
        return ''

    def suspend(self):
        self._play()
        self.held = True

    def resume(self):
        self._play()
        self.held = False

    def restart(self):
        self._play()
        self.queued, self.held = 0, False

    def set_volume(self, _value):
        pass

    def close(self):
        pass


class Card:
    """What ``core.sound.output.QtBackend`` is, without Qt Multimedia."""

    def __init__(self, _on_change=None):
        from core.sound.output import Device
        self.device = Device(b'no-sound', 'No sound', RATE)

    def default_output(self):
        return self.device

    def has_output(self, _device):
        return True

    def outputs(self):
        return [self.device]

    def open(self, _device, fmt, buffer_bytes):
        return Sink(fmt, buffer_bytes)


def use():
    """From now on everything in this process plays here."""
    from core import clip
    from core.sound import output
    real = output.AudioOutput

    class Silent(real):
        def __init__(self, parent=None, **options):
            super().__init__(parent, **{**options, 'backend_factory': Card})
    output.AudioOutput = Silent
    clip.ClipPlayer.play = lambda self, samples, rate, seconds: None


if __name__ == '__main__':
    program = Path(sys.argv[1]).resolve()
    sys.argv = [str(program), *sys.argv[2:]]
    sys.path[0] = str(program.parent)
    import importlib.abc
    import importlib.util

    class WhenLoaded(importlib.abc.MetaPathFinder):
        """Changes the sound engine as soon as the app loads it, not earlier: the start is timed."""
        def find_spec(self, name, path, target=None):
            if name != 'core.sound.output':
                return None
            sys.meta_path.remove(self)
            spec = importlib.util.find_spec(name)
            assert spec is not None and spec.loader is not None
            load = spec.loader.exec_module

            def then(module):
                load(module)
                use()
            spec.loader.exec_module = then
            return spec
    sys.meta_path.insert(0, WhenLoaded())
    runpy.run_path(str(program), run_name='__main__')

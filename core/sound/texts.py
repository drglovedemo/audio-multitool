"""What the sound engine says when a song or the sound output fails (the song's own errors start with “name”). English;
Spanish: ``texts_es_mx.py`` (``core/language.py``)."""
from __future__ import annotations

from core import language

STREAM_PROBLEMS = {
    'missing': 'could not be found (moved or deleted).',
    'permission': 'could not be opened: the app is not allowed to read it.',
    'invalid': 'could not be played: it is damaged or is not a sound file.',
    'silent': 'could not be played: it has no sound in it.',
    'io': 'stopped: the file could not be read any more (was its drive disconnected?).',
}
STREAM_NAMED = '“{name}” {words}'
STREAM_UNPLAYABLE = '“{name}” could not be played.'
STREAM_SAID = ' ffmpeg said: {detail}'
STREAM_FAILED = '“{name}” could not be played: {error}'
NO_SCIPY = ('The equalizer could not start because the “scipy” package is not installed. Install the app\'s '
            'requirements again (see the README), or switch the equalizer off.')
NO_OUTPUT = ('No sound output found. Connect speakers or headphones, or choose a sound output in your computer\'s '
             'sound settings, then press Play again.')
DISCONNECTED = ('The sound output “{name}” was disconnected and no other one was found. Playback is paused: connect '
                'speakers or headphones, then press Play.')
NOT_RESPONDING = ('The sound output “{name}” stopped working. Playback is paused: press Play to try again, or choose '
                  'another output in your computer\'s sound settings.')
EMPTY = '“{name}” could not be played: it has no sound in it.'
CHOSEN_MISSING = ('The sound output “{name}” is not connected, so the Player uses “{using}” for now. It goes back to '
                  '“{name}” when it is connected again.')
CHOSEN_BUSY = ('The sound output “{name}” could not be opened (another app may be using it on its own), so the Player '
               'uses “{using}” for now and tries “{name}” again later.')
CHOSEN_BACK = 'The Player plays on “{name}” again.'
OUTPUT_COULD_NOT_OPEN = ('The sound output “{name}” could not be opened. Choose another output in your computer\'s '
                         'sound settings, then press Play again.')

language.register(__name__)

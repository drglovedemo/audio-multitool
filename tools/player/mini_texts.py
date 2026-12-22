"""Every text of the mini player (V7.55), and the few words the Player's page shares with it (Play, Pause, Previous
song…). English; the Spanish (Mexico) texts are in ``mini_texts_es_mx.py`` (``core.language``, v.8.4.0). No Qt."""
from core import language

WINDOW_TITLE = 'Mini player'             # not shown (no title bar, V7.65): screen readers and the system
OPEN = 'Mini player'                     # the button next to Big view in the Player
OPEN_TIP = 'A small window with the song and its controls that stays on top of other windows, also while this window ' \
           'is minimized or in the tray.'
NOTHING = 'Nothing playing'
COVER = 'Cover of the song playing'
SONG = 'Song playing'
ARTIST = 'Artist'
PLAY = 'Play'
PAUSE = 'Pause'
PREVIOUS = 'Previous song'
NEXT = 'Next song'
VOLUME = 'Volume'
POSITION = 'Position in the song'
TIME_PLAYED = 'Time played'
LENGTH = 'Length of the song'
FULL_WINDOW = 'Show the full window'
CLOSE = 'Close the mini player'
SHORTCUT = 'Shortcut: {keys}'            # second line of a tooltip
KEY_PLAY = 'Play or pause'               # in the list of shortcuts (F1, v.8.10.0), here and on the Player's page
KEY_BACK = 'Back {seconds} seconds'
KEY_FORWARD = 'Forward {seconds} seconds'
KEY_LOUDER = 'Volume up'
KEY_QUIETER = 'Volume down'
TRAY = 'Mini player'                     # the tray icon's menu

language.register(__name__)

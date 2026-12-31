"""The words of the guided tours: the card, and the steps about the window itself (each tool has its own in its ``texts.py``).
English; the Spanish (Mexico) texts are in ``texts_es_mx.py`` (``core.language``)."""
from core import language

APP_NAME = 'Show me around'

# ----- the card -----
BACK = 'Back'
NEXT = 'Next'
DONE = 'Done'
CLOSE = 'Close the tour'
CLOSE_TIP = 'Close (Esc)'
COUNT = '{number} of {total}'
IN_MENU = '“{names}” is in the “…” menu.'
IN_MENU_MORE = '“{names}” are in the “…” menu.'

# ----- the steps about the window -----
TOOLS_TITLE = 'Five tools, one window'
TOOLS_TEXT = ('Each tool does one job, and songs can go from one to the next. Your original files stay as they are unless you '
              'choose otherwise.')
ACTIVITY_TITLE = 'Activity'
ACTIVITY_TEXT = 'Shows what the app is doing and what went wrong. {keys} opens and closes it.'
SETTINGS_TITLE = 'Settings'
SETTINGS_TEXT = 'Look, button layout, language and output folder are here. Both tours are under General, to see again.'

language.register(__name__)

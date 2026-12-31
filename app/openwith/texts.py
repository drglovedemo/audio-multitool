"""Texts about which types of audio open with the app: Settings, setup and the small window beside Windows' own page."""
from core import language
from core.language import Plural

# ----- how things are -----
NONE = 'No audio type opens with Audio Multitool yet.'
ONE = '{name} opens with Audio Multitool.'
TWO = '{first} and {second} open with Audio Multitool.'
SOME_AND_MORE = Plural('{names} and {count} more type open with Audio Multitool.', '{names} and {count} more types open with Audio Multitool.')
ALL = 'All audio types open with Audio Multitool.'

# ----- the window beside Windows' page -----
TITLE = 'Open audio files'
COUNT = '{done} of {all}'
HOW = 'Is there a “Set default” button at the top of Windows’ page? Press it: one press does them all. Otherwise click a type and choose Audio Multitool.'
DONE = 'Done. All types open with Audio Multitool.'
TYPE_DONE = '{name}: done'
TYPE_OPEN = '{name}: not yet'
BUTTON_AGAIN = 'Open Windows’ page'
BUTTON_CLOSE = 'Close'

language.register(__name__)

"""Hi-fi silver: the app's own look and the default (v.8.5.0; dark "Hi-fi graphite" v.8.6.0). Colours: core/theme.py."""
from ..theme import DARK, LIGHT
from .base import Skin

SKIN = Skin(key='silver', light=LIGHT, dark=DARK, ui='Schibsted Grotesk', display='Doto', mono='Red Hat Mono',
            finish=False,
            logo=('#0e1714', '#78f0cc', '#dcdeda'))

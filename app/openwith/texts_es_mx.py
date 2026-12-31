"""Spanish (Mexico) for ``texts.py``."""
from core.language import Plural

NONE = 'Todavía ningún tipo de audio se abre con Audio Multitool.'
ONE = '{name} se abre con Audio Multitool.'
TWO = '{first} y {second} se abren con Audio Multitool.'
SOME_AND_MORE = Plural('{names} y {count} tipo más se abren con Audio Multitool.', '{names} y {count} tipos más se abren con Audio Multitool.')
ALL = 'Todos los tipos de audio se abren con Audio Multitool.'

TITLE = 'Abrir archivos de audio'
COUNT = '{done} de {all}'
HOW = ('¿Hay arriba en la página de Windows un botón para dejar la app como predeterminada? Presiónalo: con eso quedan todos. Si no, haz clic en un '
       'tipo y elige Audio Multitool.')
DONE = 'Listo. Todos los tipos se abren con Audio Multitool.'
TYPE_DONE = '{name}: listo'
TYPE_OPEN = '{name}: todavía no'
BUTTON_AGAIN = 'Abrir la página de Windows'
BUTTON_CLOSE = 'Cerrar'

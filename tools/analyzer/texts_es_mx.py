"""Spanish (Mexico) texts of the BPM & Key tool: the same names and {fields} as ``texts.py`` (glossary and style:
docs/translation.md section 5)."""
from core.language import Plural

TOOL_NAME = 'BPM y tono'

# ----- the sidebar tooltip -----
DESCRIPTION = ('Encuentra el tempo (BPM) y la tonalidad de las canciones, con códigos Camelot para mezclar como DJ. '
               'Funciona sin internet.')

# ----- the top row -----
ADD_FILES = 'Agregar archivos…'
ADD_FOLDER = 'Agregar carpeta…'
REMOVE = 'Quitar'
REMOVE_TIP = 'Quita de la lista las canciones seleccionadas (tecla Supr). No se borra nada.'
CLEAR = 'Vaciar'
CLEAR_TIP = 'Vacía la lista. No se borra nada.'
RANGE_LABEL = 'Rango de BPM'
RANGE_NAMES = {'Automatic': 'Automático'}
RANGE_TIP = 'Un rango divide o duplica cada BPM para que quepa, como en los programas para DJ.'

# ----- the list -----
COLUMNS = ('Archivo', 'BPM', 'Tonalidad', 'Camelot', 'Notas')
LIST_NAME = 'Resultados de BPM y tono'
CAMELOT_TIP = 'Mismo código, a un paso (8A–9A) o mismo número (8A–8B): se mezclan bien.'
EMPTY_HINT = 'Agrega canciones, o suéltalas aquí.'
STATUS_WAITING = 'En espera'
STATUS_NOT_DONE = 'Sin analizar'
FROM_TAGS = 'datos de sus etiquetas'
FROM_TAGS_TIP = 'Viene de las etiquetas de la canción; la app no la ha analizado.'
KEY_MODES = {'major': 'mayor', 'minor': 'menor'}
NOTE_NAMES = {'C': 'Do', 'C#': 'Do#', 'Db': 'Reb', 'D': 'Re', 'Eb': 'Mib', 'E': 'Mi', 'F': 'Fa', 'F#': 'Fa#', 'G': 'Sol',
              'G#': 'Sol#', 'Ab': 'Lab', 'A': 'La', 'Bb': 'Sib', 'B': 'Si'}     # (as chord sheets write them)

# ----- a DJ set: how one song goes into the next -----
CHANGE_KEYS = {'same': 'misma tonalidad', 'up': 'sube un paso de tonalidad', 'down': 'baja un paso de tonalidad',
               'twin': 'mayor y menor del mismo número', 'lift': 'sube dos pasos de tonalidad', 'far': 'las tonalidades chocan'}
CHANGE_SAME_BPM = 'mismo BPM'
CHANGE_DOUBLE = 'al doble de velocidad'
CHANGE_HALF = 'a la mitad de velocidad'
CHANGE_UNKNOWN = 'falta el BPM o la tonalidad'
CHANGE_KEYS_SHORT = {'same': 'misma tonalidad', 'up': 'tonalidad +1', 'down': 'tonalidad −1', 'twin': 'mayor/menor',
                     'lift': 'tonalidad +2', 'far': 'chocan'}
CHANGE_WORDS = {'good': 'Bien', 'possible': 'Posible', 'hard': 'Difícil', 'unknown': 'No se sabe'}

# ----- the DJ set -----
MAKE_SET = 'Hacer un set de DJ…'
MAKE_SET_COUNT = 'Hacer un set de DJ ({count})…'
MAKE_SET_TIP = 'Pone las canciones seleccionadas, o todas, en un buen orden para mezclar.'
SET_NEEDS = 'Primero agrega canciones.'
SET_INVITE = ' Sigue: “Hacer un set de DJ…” las pone en un buen orden para mezclar.'
SET_PICK = 'Selecciona canciones para el set nuevo (o ninguna, para todas) y presiona “Hacer un set de DJ…”.'
SET_MENU_NEW = 'Hacer un set de DJ nuevo con estas'
SET_MENU_ADD = 'Agregar al set de DJ'
SET_ADDED = Plural('Se agregó {count} canción al set de DJ, donde mejor queda.', 'Se agregaron {count} canciones al set de DJ, cada una donde mejor queda.')
SET_HAS_THEM = 'Estas canciones ya están en el set de DJ.'

SETS_TITLE = 'Sets de DJ'
SETS_TIP = 'Canciones en un buen orden para mezclar.'
SET_NEW = 'Set nuevo'
SET_NEW_TIP = 'Empieza uno vacío. Deshacer recupera este.'
SET_PLAYING = 'Se está reproduciendo'
SET_CLEAR, SET_CLEAR_TIP = 'Vaciar lista', 'Quita todas las canciones. Deshacer las recupera; no se borra ningún archivo.'
SET_RENAME, SET_RENAME_TITLE, SET_RENAME_LABEL, SET_RENAME_DO = 'Cambiar nombre…', 'Nombre del set', 'Nombre:', 'Aceptar'
JOB_AGAIN = Plural('Volver a escuchar {count} canción del set de DJ', 'Volver a escuchar {count} canciones del set de DJ')
SET_UNDO = 'Deshacer'
SET_UNDO_TIP = 'Deshacer: {what}'
SET_UNDO_NONE = 'Todavía no hay nada que deshacer.'
SET_UNDO_WHAT = {'new': 'el set nuevo', 'order': 'el orden nuevo', 'move': 'mover canciones', 'pin': 'fijar canciones', 'out': 'quitar canciones',
                 'swap': 'el cambio de canción', 'speed': 'la otra velocidad', 'add': 'agregar canciones', 'clear': 'vaciar la lista',
                 'name': 'el nombre nuevo', 'mix': 'el tipo de mezcla', 'whole': 'cuánto de cada canción'}
SET_SETTLED = 'Escuché todas las canciones. Están donde mejor se mezclan.'
SET_PARTS = {'dj': 'Corte de DJ', 'whole': 'Canciones completas'}
SET_PARTS_NAME = 'Cuánto de cada canción'
SET_PARTS_TIP = 'Corte de DJ: cada canción termina donde la siguiente entra mejor.'
JOB_HEAR = Plural('Escuchar {count} canción para sus transiciones', 'Escuchar {count} canciones para sus transiciones')
SET_ORDER = 'Ordenar otra vez'
SET_ORDER_TIP = 'Busca otra vez el mejor orden. Las canciones fijadas se quedan.'
SET_PIN = 'Fijar'
SET_UNPIN = 'Soltar'
SET_PIN_TIP = '“Ordenar otra vez” deja las canciones fijadas en su lugar.'
SET_SWAP = 'Buscar una mejor…'
SET_SWAP_TIP = 'Muestra canciones que quedan mejor aquí.'
SET_OUT = 'Quitar del set'
SET_OUT_TIP = 'Quita del set las canciones seleccionadas. No se borra ningún archivo.'
SET_PLAY = 'Reproducir el set'
SET_PLAY_TIP = 'Haz doble clic en una canción para empezar ahí.'
SET_PLAY_HERE = 'Reproducir el set desde aquí'
SET_TO_PLAYER = 'Reproducir en el Reproductor'
DECK_NAME = 'Reproductor del set'
DECK_PLAY, DECK_PAUSE, DECK_BACK, DECK_NEXT = 'Reproducir', 'Pausar', 'Canción anterior', 'Canción siguiente'
DECK_CLOSE = 'Detener'
DECK_MIX, DECK_MIX_TIP = 'Mezclar ya', 'Pasa a la siguiente canción en el próximo compás.'
DECK_LOW, DECK_MID, DECK_HIGH, DECK_FILTER = 'Graves', 'Medios', 'Agudos', 'Filtro'
DECK_KNOB_TIP = 'Arrastra hacia arriba o abajo. Doble clic: vuelve al centro.'
DECK_FILTER_TIP = 'Abajo: solo quedan los graves. Arriba: solo los agudos.'
DECK_OFF = 'no'
DECK_VOLUME = 'Volumen'
DECK_PLACE = 'Lugar en la canción'
DECK_IN, DECK_MIXING, DECK_LAST, DECK_WAIT = 'Mezcla en {time}', 'Mezclando…', 'Última canción', 'Preparando…'
DECK_COMES = 'Sigue'
MIX_NAME = 'Hacia la siguiente canción'
MIX_KINDS = {'': 'Auto', 'blend': 'Cambio de bajo', 'filter': 'Filtrar', 'open': 'Abrir', 'layers': 'Por capas', 'drop': 'Drop', 'echo': 'Con eco', 'fade': 'Fundido', 'cut': 'Corte'}
MIX_TIPS = {'': 'La app elige.', 'blend': 'La siguiente canción entra sin su bajo. A la mitad se cambian los bajos.',
            'filter': 'La canción se adelgaza desde el bajo hasta desaparecer.', 'open': 'La siguiente canción empieza apagada y se abre.',
            'layers': 'Pasan una por una: agudos, medios y bajo.', 'drop': 'Se va el bajo, un golpe de silencio y entra la siguiente con todo.',
            'echo': 'El último golpe se va en eco bajo la siguiente canción.', 'fade': 'Una baja mientras la otra sube.', 'cut': 'Pasa directo, al ritmo.'}
MIX_AUTO = 'La app elige: {kind}. {why}'
MIX_NOT = {'beat': 'Necesita un ritmo claro en las dos canciones.', 'speed': 'Las velocidades son demasiado distintas.', 'bass': 'La siguiente canción no tiene un bajo donde caer.'}
MIX_SUGGESTED = 'Sugerencia: {kind}. {why}'
MIX_WHY = {'beat': 'No hay un ritmo claro que seguir.', 'speed': 'Las velocidades son muy distintas para mezclar al ritmo.', 'keys': 'Las tonalidades chocan.',
           'thin_start': 'La siguiente canción empieza suave.', 'energy': 'La siguiente canción tiene más energía.', 'quiet_end': 'Esta canción termina suave.',
           'lands': 'Cae donde la siguiente canción arranca.', 'voices': 'Las voces no se enciman.', 'part': 'Ahí termina una parte de esta canción.',
           'phrase': 'Ahí empieza una frase en las dos canciones.',
           'bass': 'Las dos canciones tienen mucho bajo.', 'steady': 'Las dos canciones siguen parejas.'}
MIX_INTO = 'Hacia la {number}'
MIX_LENGTH = 'Duración'
MIX_BEATS, MIX_BEATS_AUTO = '{beats} tiempos · {time}', 'Auto: {beats} tiempos · {time}'
MIX_LENGTH_TIP = 'Doble clic: la app elige.'
MIX_ROOM = 'No hay espacio para más.'
MIX_LISTEN, MIX_BACK = 'Escuchar', 'Volver a Auto'
MIX_GROW, MIX_SHRINK, MIX_CLOSE = 'Mostrar más grande, en la lista', 'Mostrar más pequeño', 'Cerrar'
MIX_READING, MIX_UNREAD = 'Escuchando las dos canciones…', 'No se pudo leer una de las canciones.'
SET_UP = 'Subir'
SET_DOWN = 'Bajar'
SET_COUNT_AS = 'Contar como {bpm} BPM'

SET_LIST_NAME = 'Set de DJ, canciones en el orden en que suenan'
SET_ONE = 'Un set necesita al menos dos canciones. Agrega más.'
SET_SONGS = Plural('{count} canción', '{count} canciones')
SET_LENGTH_HOURS = '{hours} h {minutes} min'
SET_LENGTH = '{minutes} min'
SET_GOOD, SET_POSSIBLE = Plural('{count} bien', '{count} bien'), Plural('{count} posible', '{count} posibles')
SET_HARD, SET_UNKNOWN = Plural('{count} difícil', '{count} difíciles'), Plural('{count} sin saber', '{count} sin saber')
SET_CHANGES = 'Cambios: {counts}'
RIGHT_BPM, RIGHT_KEY = 'BPM correcto', 'Tonalidad correcta'
LET_APP_DECIDE = 'Que decida la app'
NOTE_CHOSEN = 'Elegido por ti'
SET_BPM_TIP = 'BPM dudoso. Haz clic en la velocidad correcta.'
SET_KEY_TIP = 'Tonalidad dudosa; también podría ser {key}.'
SET_KEY_TIP_PLAIN = 'Tonalidad dudosa.'
SET_PINNED_TIP = 'Fijada: “Ordenar otra vez” la deja aquí.'
SET_GONE = 'no se encuentra el archivo'
SET_GONE_TIP = 'El archivo se movió, cambió de nombre o se borró: {path}'

HINT_BPM = Plural('{count} canción tiene un BPM dudoso. Haz clic en la velocidad correcta y luego en Ordenar otra vez.',
                  '{count} canciones tienen un BPM dudoso. Haz clic en las velocidades correctas y luego en Ordenar otra vez.')
HINT_SHOW = 'Mostrar'
HINT_ORDER = 'Cambió una velocidad. Presiona Ordenar otra vez.'
HINT_CLASH = '{hard} de {all} cambios son difíciles. Agrega canciones con tonalidades y velocidades más cercanas.'
HINT_HARD = Plural('{count} cambio es difícil. Busca una canción mejor, o escúchalo primero.',
                   '{count} cambios son difíciles. Busca canciones mejores, o escúchalos primero.')
HINT_KEY = Plural('{count} canción tiene una tonalidad dudosa (“?”). Escucha sus cambios.',
                  '{count} canciones tienen una tonalidad dudosa (“?”). Escucha sus cambios.')
HINT_READY = 'Todos los cambios quedan bien.'

ASIDE_TITLE = 'Sin colocar ({count})'
ASIDE_ROW = 'Sin colocar: arrastra una canción al set para usarla'
ASIDE_SHOW_TIP = 'Verlas al final de la lista'
ASIDE_WHY = {'both': 'sin BPM ni tonalidad', 'bpm': 'sin BPM', 'key': 'sin tonalidad', 'not_done': 'sin analizar todavía',
             'failed': 'no se pudo leer'}

SET_ORDERING = Plural('Ordenando {count} canción…', 'Ordenando {count} canciones…')
JOB_SET = Plural('Ordenar {count} canción', 'Ordenar {count} canciones')
SET_MADE = Plural('Hay {count} canción en el set.',
                  '{count} canciones en orden. Arrástralas para moverlas.')
SET_MADE_ASIDE = Plural(' {count} no se pudo colocar: está al final de la lista.', ' {count} no se pudieron colocar: están al final de la lista.')
SET_ORDERED = 'Ordenado otra vez.'
SET_ORDERED_SAME = 'Este ya es el mejor orden que encuentra la app.'
SET_UNDONE = 'Se deshizo: {what}.'
SET_SWAPPED = '“{name}” ahora es la número {number}.'
SET_LEFT_OUT = Plural(' Queda fuera {count} canción sin colocar.', ' Quedan fuera {count} canciones sin colocar.')
SET_CHOOSE_FIRST = 'Primero haz clic en una canción del set.'

# ----- saving the set as a folder -----
SETSAVE_NAME = 'Set de DJ {date}'
SETSAVE_TRACK_LIST = 'Lista de canciones'
SETSAVE_LANG = 'es'
SETSAVE_COLUMNS = ('#', 'Canción', 'Artista', 'BPM', 'Tonalidad', 'Duración', 'Hacia la siguiente')
SETSAVE_NOTHING = 'No se pudo guardar ninguna canción. {reason}'
SETSAVE_AS_MP3 = 'guardada como MP3'
SETSAVE_NO_TAGS = 'este tipo de archivo no tiene lugar para el BPM y la tonalidad; se copió como está'
SETSAVE_TAGS_FAILED = 'copiada sin las etiquetas nuevas ({reason})'
SETSAVE_LOST = '(un MP3 no puede guardar: {names})'
SETSAVE_SHORT = 'El MP3 no quedó tan largo como la canción.'

SAVE_SET = 'Guardar set…'
SAVE_SET_SHORT = 'Guardar…'
SAVE_SET_TIP = 'Las canciones en una carpeta, para una USB o cualquier programa de DJ, o todo el set en un solo archivo.'
SAVESET_TITLE = 'Guardar set de DJ'
SAVESET_SUMMARY = Plural('{count} canción, {size}, en una carpeta nueva', '{count} canciones, {size}, en una carpeta nueva')
SAVESET_WHAT = 'Copias numeradas con BPM y tonalidad en sus etiquetas, una lista de reproducción y una lista para imprimir.'
SAVESET_NAME = 'Nombre'
SAVESET_AS = {'folder': 'Canciones en una carpeta', 'mix': 'Una sola mezcla'}
MIXFILE_WHAT = 'Todo el set en un archivo, con sus transiciones, y una lista de las canciones con sus tiempos.'
MIXFILE_KIND = 'Formato'
MIXFILE_SIZES = {'best': 'Mejor', 'small': 'Más ligero'}
MIXFILE_SUMMARY = Plural('{count} canción, unos {time}, unos {size}', '{count} canciones, unos {time}, unos {size}')
MIXFILE_DO = 'Crear mezcla'
MIXFILE_JOB = Plural('Crear una mezcla de {count} canción', 'Crear una mezcla de {count} canciones')
MIXFILE_MAKING = 'Creando la mezcla…'
MIXFILE_DONE = 'La mezcla está en “{folder}”.'
MIXFILE_UNREADABLE = 'No se puede leer “{name}”. {reason}'
MIXFILE_FAILED = 'No se pudo crear la mezcla. {reason}'
MIXFILE_CHECK = 'La mezcla se creó, pero algo está mal en el archivo terminado, así que no se guardó nada. {reason} Inténtalo de nuevo o elige otro formato.'
MIXFILE_WRONG = {'unreadable': 'No se puede leer.', 'sound': 'No tiene sonido, o tiene más de una pista.', 'short': 'Dura {found} en lugar de {wanted}.',
                 'chapters': 'Faltan en él los tiempos de las canciones, o están mal.', 'songs': 'Solo tiene {found} de {wanted} canciones.'}
SAVESET_KEYS = 'Tonalidad en las etiquetas'
SAVESET_KEYS_TIP = 'La mayoría de los programas de DJ leen Am.'
SAVESET_MP3 = Plural('Hacer un MP3 de {count} canción que los reproductores de DJ quizá no abran', 'Hacer MP3 de {count} canciones que los reproductores de DJ quizá no abran')
SAVESET_MP3_TIP = 'Los reproductores de DJ abren MP3, AAC, WAV, AIFF, FLAC y ALAC.'
SAVESET_WHERE = 'Se guarda en “{folder}”'
SAVESET_MISSING = Plural('Queda fuera {count} canción porque ya no está su archivo: {name}.', 'Quedan fuera {count} canciones porque ya no están sus archivos: {name}…')
SAVESET_ASIDE = Plural('Queda fuera {count} canción sin colocar.', 'Quedan fuera {count} canciones sin colocar.')
SAVESET_FULL = 'No hay suficiente espacio en el disco: se necesitan {size} y hay {free} libres.'
SAVESET_DO = 'Guardar set'
SAVESET_JOB = Plural('Guardar un set de DJ de {count} canción', 'Guardar un set de DJ de {count} canciones')
SAVESET_PROGRESS = '{done} de {total}: {name}'
SAVESET_SAVING = Plural('Guardando {count} canción…', 'Guardando {count} canciones…')
SAVESET_DONE = Plural('Se guardó {count} canción en “{folder}”.', 'Se guardaron {count} canciones en “{folder}”.')
SAVESET_FAILED = Plural(' No se pudo guardar {count}: {first}', ' No se pudieron guardar {count}: {first} …')
SAVESET_NOTES = Plural(' {count} quedó un poco distinta; mira Actividad.', ' {count} quedaron un poco distintas; mira Actividad.')
SAVESET_STOPPED = 'Se detuvo. No se guardó nada.'
SAVESET_OPEN = 'Abrir carpeta'
SAVESET_OPEN_TIP = 'Abre la carpeta del último set que guardaste.'
SAVED_SETS, SAVED_SHORT = 'Sets guardados', 'Guardados'
SAVED_SETS_TIP = 'Abre un set que guardaste antes. Deshacer recupera este.'
SAVED_NONE = 'Todavía no hay sets guardados'
SAVED_LINE = Plural('{name}  ({count} canción)', '{name}  ({count} canciones)')
SAVED_OPENED = 'Se abrió “{name}”.'
SAVED_GONE = 'Ya no se encuentran las canciones de “{name}”.'
SET_NOT_KEPT = 'No se pudo recordar el set para el próximo inicio: {reason}'

SET_ADD, SET_ADD_TIP = 'Agregar canciones', 'Cada una va a donde mejor queda.'
SET_ADD_LIST, SET_ADD_FILES, SET_ADD_FOLDER = 'De BPM y tono…', 'Archivos…', 'Carpeta…'
SET_PICK_MORE = 'Selecciona canciones, presiona “Hacer un set de DJ…” y elige “Agregar al set de DJ”.'
SET_LISTENING = 'Escuchando las canciones: {done} de {total}'
SET_FROM_FILES = 'Leyendo y analizando las canciones…'
SET_NOTHING_NEW = 'No hay canciones nuevas que agregar.'
ROW_INTO = 'Hacia la siguiente: {change}'
PANEL_NUMBER = 'Canción {number}'
PANEL_ASIDE = 'Sin colocar'
PANEL_NONE = 'Haz clic en una canción para trabajar en ella. Arrastra las canciones para moverlas.'
PANEL_SEVERAL = Plural('{count} canción seleccionada', '{count} canciones seleccionadas')
PANEL_SPEED = '¿Velocidad correcta?'
PANEL_LISTEN = 'Escuchar el cambio'
ENERGY_WORD = 'Energía'
ENERGY_LINE = 'Energía desde la primera canción hasta la última'
EMPTY_TITLE = 'Haz tu primer set de DJ'
EMPTY_TITLE_AGAIN = 'Set de DJ nuevo'
EMPTY_CHOOSE = 'Elegir canciones'
EMPTY_STEPS = ('1. Elige canciones', '2. Revisa el orden', '3. Guárdalo')
EMPTY_STEPS_MORE = ('De BPM y tono, o directo de tus carpetas.', 'La app las ordena. Ves qué cambios quedan bien.',
                    'Una carpeta con canciones numeradas para tu USB o programa de DJ.')

SHAPE_NAME = 'Orden'
SHAPES = {'tempo': 'De lento a rápido', 'falling_tempo': 'De rápido a lento', 'smooth': 'Las mezclas más suaves', 'keys': 'Por las tonalidades', 'artists': 'Alternar artistas',
          'rising': 'La energía sube', 'peak': 'Clímax casi al final', 'waves': 'En olas', 'ends': 'Inicio y final fuertes'}
SHAPE_TIPS = {'tempo': 'Por BPM.', 'falling_tempo': 'Por BPM.', 'smooth': 'Solo cuenta qué tan bien pasa una canción a la siguiente.', 'keys': 'Paso a paso por las tonalidades.',
              'artists': 'Nunca el mismo artista dos veces seguidas, si se puede.', 'rising': 'Por energía.', 'peak': 'Por energía.',
              'waves': 'La energía sube y baja, cada seis canciones más o menos.', 'ends': 'Más tranquilo a la mitad.'}
SHAPE_TIP = 'Cómo acomoda las canciones “Ordenar otra vez”.'
ENERGY_TIP = 'Energía {energy} de 10, estimación de la app'
ENERGY_NONE = 'Todavía no se conoce la energía'
ENERGY_FINDING = Plural('Escuchando la energía de {count} canción…', 'Escuchando la energía de {count} canciones…')
ENERGY_FOUND = 'Ya está la energía de las canciones.'

LISTEN = 'Escuchar'
LISTEN_MENU = 'Escuchar el cambio después de esta canción'
LISTEN_STOP = 'Detener'
LISTEN_TIP = 'Escucha cómo pasa esta canción a la siguiente.'
LISTEN_NEEDS = 'Haz clic en una canción que tenga otra después.'
LISTEN_JOB = 'Preparar un cambio para escucharlo'
LISTEN_PREPARING = 'Preparando el cambio…'
LISTEN_PLAYING = '“{one}” hacia “{other}”.'
LISTEN_LOOSE = ' Sus velocidades son demasiado distintas para igualar el ritmo.'
CLIP_UNREADABLE = 'No se pudo leer “{name}”.'
CLIP_TOO_SHORT = 'Estas canciones son muy cortas para escuchar el cambio.'

SWAP_TITLE = 'Mejor como número {number}'
SWAP_NOW = 'Ahora: {name}'
SWAP_FROM = 'Desde la {number}'
SWAP_INTO = 'Hacia la {number}'
SWAP_IN_SET = 'ahora es la número {number}; las dos cambian de lugar'
SWAP_OUTSIDE = 'todavía no está en el set'
SWAP_DO = 'Cambiar'
SWAP_DO_NAME = 'Cambiar por {name}'
SWAP_NONE = 'Ninguna otra canción queda mejor aquí. Puedes arrastrar esta a otro lugar o quitarla.'
SWAP_CLOSE = 'Cerrar'
SWAP_CLOSE_WHAT = 'Cerrar las canciones que ofrece Cambiar'

# ----- the buttons under the list -----
PLAY = 'Reproducir'
PLAY_TIP = 'Reproduce las canciones seleccionadas (clic derecho para Agregar a la cola).'
OPEN_FOLDER = 'Abrir carpeta'
OPEN_FOLDER_TIP = 'Abre la carpeta de lo último que se guardó.'
COPY = 'Copiar resultados'
COPY_COUNT = 'Copiar resultados ({count})'
COPY_TIP = 'Copia la lista, para pegarla en una hoja de cálculo.'
SAVE = 'Guardar como CSV'
SAVE_COUNT = 'Guardar como CSV ({count})'
SAVE_TIP = 'Guarda la lista para una hoja de cálculo, en “Reports”.'
SAVE_PLAYLIST = 'Guardar lista…'
SAVE_PLAYLIST_TIP = 'Guarda las canciones que se muestran como archivo de lista, en “Playlists”.'
PLAYLIST_TITLE = 'Guardar como lista de reproducción'
PLAYLIST_LABEL = 'Nombre del archivo de la lista:'
PLAYLIST_SAVE = 'Guardar'
SAVE_TAGS = 'Guardar en etiquetas'
SAVE_TAGS_COUNT = 'Guardar en etiquetas ({count})'
SAVE_TAGS_TIP = 'Escribe el BPM y la tonalidad en las etiquetas. Antes muestra lo que se va a escribir.'
COPY_SHORT, SAVE_SHORT, SAVE_PLAYLIST_SHORT, SAVE_TAGS_SHORT = 'Copiar', 'CSV', 'Lista…', 'Etiquetas'
COUNT_SUFFIX = ' ({count})'
CANCEL = 'Cancelar'
ANALYZE = 'Analizar'
ANALYZE_SELECTED = Plural('Analizar {count} canción seleccionada', 'Analizar {count} canciones seleccionadas')
ANALYZE_COUNT = Plural('Analizar {count} canción', 'Analizar {count} canciones')
ANALYZE_TIP = 'Analiza las canciones seleccionadas, o todas las que no tienen resultado.'
PLAY_MENU = 'Reproducir'
ADD_TO_QUEUE = 'Agregar a la cola'

# ----- only the songs that mix with one song (the bar above the list) -----
MIX_MENU = 'Mostrar canciones que se mezclan con esta'
MIX_BAR = Plural('{count} canción se mezcla con “{name}” ({code}, {bpm} BPM)',
                 '{count} canciones se mezclan con “{name}” ({code}, {bpm} BPM)')
MIX_NONE = 'Ninguna otra canción de la lista se mezcla con “{name}” ({code}, {bpm} BPM).'
MIX_TIP = 'Con tonalidad cercana y velocidad a menos de 6% (también a la mitad o al doble).'
MIX_ALL = 'Mostrar todas'
MIX_ALL_TIP = 'Vuelve a mostrar todas las canciones de la lista.'
MIX_NEEDS = 'Primero haz clic en una canción con BPM y tonalidad.'

# ----- the note above the buttons (what Copy and CSV leave out) -----
SONGS = Plural('{count} canción', '{count} canciones')
SCOPE_FAILED = Plural('{count} que no se pudo analizar', '{count} que no se pudieron analizar')
SCOPE_UNFINISHED = '{count} sin analizar'
SCOPE_AND = ' y '
SCOPE_NOTE = 'Copiar y CSV incluyen {songs} con resultado; {left} {verb} fuera.'
SCOPE_SHOWN = Plural('Copiar y CSV incluyen solo {count} canción, la que se muestra.',
                     'Copiar y CSV incluyen solo las {count} canciones que se muestran.')
SCOPE_IS = 'queda'
SCOPE_ARE = 'quedan'

# ----- adding files -----
ADD_FILES_TITLE = 'Agregar canciones'
AUDIO_FILTER = 'Archivos de audio y video ({extensions});;Todos los archivos (*.*)'
ADD_FOLDER_TITLE = 'Agregar las canciones de esta carpeta (y sus subcarpetas)'
JOB_FIND = Plural('Buscar canciones en {count} elemento', 'Buscar canciones en {count} elementos')
READING_OF = 'Leyendo {number} de {total}'

# ----- analyzing -----
ALL_HAVE_RESULT = 'Todo está analizado. Selecciona canciones para analizarlas otra vez.'
JOB_PROGRESS = '{done} de {total}: {name}'
JOB_ANALYZE = Plural('Buscar el BPM y la tonalidad de {count} canción', 'Buscar el BPM y la tonalidad de {count} canciones')
ANALYZING = Plural('Analizando {count} canción…', 'Analizando {count} canciones…')
STOPPED = 'El análisis se detuvo. Presiona Analizar para terminar las canciones que faltan.'
ANALYZED = Plural('Se analizó {count} canción.', 'Se analizaron {count} canciones.')
ANALYZED_KNOWN = Plural(' {count} ya se conocía de antes.', ' {count} ya se conocían de antes.')
ALL_KNOWN = Plural('Esta canción ya se había analizado. Selecciónala para analizarla otra vez.',
                   'Estas {count} canciones ya se habían analizado. Selecciona canciones para analizarlas otra vez.')
NOT_REMEMBERED = 'Los resultados se muestran, pero no se pudieron recordar para la próxima vez: {reason}'
ANALYZED_FAILED = ' No se pudieron leer: {count}; mira Notas.'

# ----- the Details window and the results -----
DETAILS_TITLE = 'Detalles de BPM y tono'
DETAILS_SUMMARY = '{name}: {state}'
DETAILS_FAILED = 'no se pudo analizar'
DETAILS_DONE = 'analizada'
DETAILS_IN_TAGS = 'En sus etiquetas: {values}'
SELECT_FIRST = 'Primero selecciona las canciones que quieres reproducir.'
COPIED = Plural('Se copió {count} resultado', 'Se copiaron {count} resultados')
COPIED_LEFT = ' (quedaron fuera {left} sin resultado)'
COPIED_SHOWN = ' (solo las canciones que se muestran)'
COPIED_END = '. Pégalos en una hoja de cálculo o un documento.'
JOB_SAVE = 'Guardar la lista de BPM y tono'
SAVED = Plural('Se guardó {count} resultado en “{name}” dentro de {folder}.',
               'Se guardaron {count} resultados en “{name}” dentro de {folder}.')
JOB_PLAYLIST = 'Guardar las canciones como lista'
PLAYLIST_SAVING = 'Guardando la lista…'
PLAYLIST_SAVED = Plural('Se guardó {count} canción como “{name}” en {folder}, en el orden que se muestra.',
                        'Se guardaron {count} canciones como “{name}” en {folder}, en el orden que se muestra.')
PLAYLIST_NOT_SAVED = 'La lista no se guardó.'
TRY_LATER = ' Se está trabajando con otras canciones; inténtalo cuando termine.'
SAVED_LEFT = ' Quedaron fuera {left} sin resultado.'
SAVED_SHOWN = ' Contiene solo las canciones que se muestran.'
CSV_HEADER = ('Archivo', 'BPM', 'Tonalidad', 'Camelot', 'Notas', 'Carpeta')

# ----- Save to tags: the window that shows what will be written -----
TAGS_TITLE = 'Guardar BPM y tonalidad en las etiquetas'
TAGS_WRITES = Plural('El BPM y la tonalidad se escriben en las etiquetas de {count} canción.',
                     'El BPM y la tonalidad se escriben en las etiquetas de {count} canciones.')
TAGS_NOTHING = 'Con estas opciones no hay nada que escribir.'
TAGS_KEY_STYLE = 'Escribir la tonalidad como'
TAGS_UNSURE = Plural('Incluir resultados dudosos ({count} canción)', 'Incluir resultados dudosos ({count} canciones)')
TAGS_UNSURE_TIP = 'Desactivado: no se escriben los valores marcados como dudosos.'
TAGS_REPLACE = Plural('Reemplazar el BPM o la tonalidad que ya hay, si es distinto ({count} canción)',
                      'Reemplazar el BPM o la tonalidad que ya hay, si es distinto ({count} canciones)')
TAGS_REPLACE_TIP = 'Desactivado: solo se agrega lo que falta.'
TAGS_DIFFER_NAME = 'Lo que ahora es distinto en las etiquetas'
TAGS_DIFFER = {'bpm': 'BPM {old} → {new}', 'key': 'tonalidad {old} → {new}'}
TAGS_SAME = Plural('{count} canción ya tiene exactamente esto en sus etiquetas.',
                   '{count} canciones ya tienen exactamente esto en sus etiquetas.')
TAGS_ROUNDED = 'Los archivos M4A solo guardan BPM enteros: 127.5 se vuelve 128.'
TAGS_PROBLEMS = Plural('{count} canción no se puede guardar: {first}',
                       '{count} canciones no se pueden guardar. La primera: {first}')
TAGS_WHERE = 'Las copias van a “{folder}”. Los originales solo cambian con “Guardar en el original”.'
TAGS_SAVE = Plural('Guardar {count} canción', 'Guardar {count} canciones')
TAGS_ORIGINAL = 'Guardar en el original'
TAGS_ORIGINAL_TIP = ('Escribe en los archivos mismos. Pregunta antes; las versiones anteriores van a la Papelera de reciclaje (Papelera '
                     'en Mac).')
TAGS_ORIGINAL_TITLE = '¿Cambiar tus archivos originales?'
TAGS_ORIGINAL_CONFIRM = Plural(('El BPM y la tonalidad se escriben en {count} archivo tuyo. La versión anterior va a la Papelera de '
                                'reciclaje (Papelera en Mac).\n\n¿Cambiar este archivo?'),
                               ('El BPM y la tonalidad se escriben en {count} archivos tuyos. Las versiones anteriores van a la '
                                'Papelera de reciclaje (Papelera en Mac).\n\n¿Cambiar estos {count} archivos?'))
TAGS_OWN_TITLE = '¿Actualizar archivos que hizo la app?'
TAGS_OWN = Plural(
    '{count} de estas canciones es un archivo que hizo la app, como una copia en “{folder}”. El BPM y la tonalidad se '
    'escriben en ese archivo; si salió de un original tuyo, el original se queda como está.',
    '{count} de estas canciones son archivos que hizo la app, como las copias en “{folder}”. El BPM y la tonalidad '
    'se escriben en esos archivos; si salieron de originales tuyos, los originales se quedan como están.')
TAGS_OWN_CONFIRM = Plural(
    ' La versión anterior va a la Papelera de reciclaje (Papelera en Mac).\n\n¿Actualizar este archivo?',
    ' Las versiones anteriores van a la Papelera de reciclaje (Papelera en Mac).\n\n¿Actualizar estos {count} archivos?')
TAGS_NO_PLACE = 'la app no puede escribir etiquetas en archivos {kind}'
TAGS_CHANGED = 'el archivo o sus etiquetas cambiaron después del análisis. Analízala otra vez y luego guarda'

# ----- Save to tags: while saving and after -----
TAGS_JOB_LOOK = 'Leer las etiquetas de las canciones por guardar'
TAGS_LOOKING = 'Leyendo las etiquetas…'
TAGS_NOT_SAVED = 'No se guardó nada.'
TAGS_JOB_SAVE = Plural('Guardar el BPM y la tonalidad de {count} canción',
                       'Guardar el BPM y la tonalidad de {count} canciones')
TAGS_PROGRESS = 'Guardadas {done} de {total}: {name}'
TAGS_SAVING = Plural('Guardando el BPM y la tonalidad de {count} canción…',
                     'Guardando el BPM y la tonalidad de {count} canciones…')
TAGS_SAVED = Plural('Guardadas en “{folder}”: {done} de {count} (o se actualizó el archivo de la app).',
                    'Guardadas en “{folder}”: {done} de {count} (o se actualizaron los archivos de la app).')
TAGS_SAVED_ORIGINAL = Plural('Originales guardados: {done} de {count}.', 'Originales guardados: {done} de {count}.')
TAGS_SAVED_SONGS = Plural('Canciones guardadas: {done} de {count}.', 'Canciones guardadas: {done} de {count}.')
TAGS_OWN_SAVED = Plural(
    ' {count} se guardó en el archivo que hizo la app (como una copia en “{folder}”), no en un original.',
    ' {count} se guardaron en los archivos que hizo la app (como las copias en “{folder}”), no en originales.')
TAGS_IN_BIN = Plural(' {count} versión anterior está en la Papelera de reciclaje (Papelera en Mac).',
                     ' {count} versiones anteriores están en la Papelera de reciclaje (Papelera en Mac).')
TAGS_KEPT = Plural(' {count} versión anterior no pudo ir a la Papelera de reciclaje y se conserva en “{folder}”, en la '
                   'carpeta de salida.',
                   ' {count} versiones anteriores no pudieron ir a la Papelera de reciclaje y se conservan en “{folder}”, '
                   'en la carpeta de salida.')
TAGS_FAILED = Plural(' {count} falló (clic derecho en su fila → Detalles…).',
                     ' {count} fallaron (clic derecho en una fila → Detalles…).')
TAGS_STOPPED = 'Se detuvo el guardado. '
NOTE_SAVED = 'Guardada en “{folder}”'
NOTE_UPDATED = 'Guardada en sus etiquetas'
NOTE_SAVED_ORIGINAL = 'Guardada en el original'
NOTE_SAVED_OWN = 'Guardada en el archivo de la app'
NOTE_NOT_SAVED = 'No se guardó: {reason}'

# ----- notes about how sure a result is (``logic.Result.notes``) -----
NOTE_NO_BEAT = 'No se encontró un ritmo constante'
NOTE_ALSO_BPM = 'También podría ser {bpm} BPM'
NOTE_WEAK_BEAT = 'Ritmo débil: el BPM puede estar mal'
NOTE_BPM_CHANGES = 'El tempo cambia ({low}–{high} BPM)'
NOTE_NO_KEY = 'Sin tonalidad clara'
NOTE_KEY_UNSURE_ALSO = 'Tonalidad dudosa, también podría ser {key}'
NOTE_KEY_UNSURE = 'Tonalidad dudosa'
NOTE_PLACES = 'Archivo largo: se analizó un minuto en cada uno de {places} puntos'
NOTE_PARTIAL = 'Solo se analizaron los primeros {minutes} minutos'
RESULT_DONE = 'Listo'

# ----- problems with a file -----
NUMPY_MISSING = ('BPM y tono necesita el paquete numpy, que no está instalado. Abre una terminal en la carpeta '
                 'de la app y ejecuta:  python -m pip install -r requirements-lock.txt')
NOT_FOUND = 'No encontrado: {path}'
NO_AUDIO = 'Este archivo no tiene audio.'
FFMPEG_CANT_READ = 'FFmpeg no pudo leer este archivo. {detail}'
TOO_SHORT = 'Muy corto: BPM y tono necesita al menos {seconds:.0f} segundos de audio.'
SILENT = 'Este archivo está en silencio.'

# ----- the guided tour (tour.py); names in braces are the buttons' own words -----
TOUR_NAME = 'Cómo funcionan los sets'
TOUR_TIP = 'Un recorrido corto con canciones de ejemplo.'
TOUR_EXAMPLE = 'Canciones de ejemplo'
TOUR_TITLE = 'BPM y tono'
TOUR_TEXT = ('Encuentra la velocidad y la tonalidad de cada canción, y las pone en un buen orden para un set de DJ. Empieza con '
             '“{add}”.')

TOUR_ADD_TITLE = 'Agrega tus canciones'
TOUR_ADD_TEXT = ('La app encuentra sola la velocidad y la tonalidad en cuanto agregas canciones. Estas son solo un ejemplo; las '
                 'tuyas vuelven después del recorrido.')
TOUR_KEY_TITLE = 'Velocidad y tonalidad'
TOUR_KEY_TEXT = ('El BPM es la velocidad, y el código (como 8A) es la tonalidad. Suenan bien juntas las canciones con el mismo '
                 'código, el número siguiente (8A, 9A) o la otra letra (8A, 8B).')
TOUR_UNSURE_TITLE = 'Cuando la app no está segura'
TOUR_UNSURE_TEXT = ('Notas dice qué otro BPM podría ser. Si muchas canciones salen a la mitad o al doble de velocidad, elige un '
                    '“{range}”.')
TOUR_MIX_TITLE = 'Canciones que se mezclan con esta'
TOUR_MIX_TEXT = 'Haz clic derecho en una canción y elige “{mix}”. Solo esas se quedan en la lista.'
TOUR_MAKE_TITLE = 'Haz un set de DJ'
TOUR_MAKE_TEXT = ('Selecciona canciones, o ninguna para usar todas, y presiona este botón. La app las pone en un buen orden, en '
                  '“{sets}”.')
TOUR_ORDER_TITLE = 'Nueve formas de ordenar'
TOUR_ORDER_TEXT = ('Por velocidad, por lo bien que se mezclan las canciones o por energía, como “{peak}”. La energía, de 1 a 10, dice qué tan '
                   'fuerte, movida y brillante es una canción.')
TOUR_CHANGES_TITLE = 'Cómo se llevan las canciones'
TOUR_CHANGES_TEXT = ('{good}: velocidad y tonalidad quedan bien; {possible}: un paso más grande; {hard}: chocan. Es solo una guía: '
                     'confía en tus oídos.')
TOUR_HINT_TITLE = 'Sigue esta línea'
TOUR_HINT_TEXT = ('Siempre dice qué hacer después. Aquí, haz clic en la velocidad correcta y presiona “{order}”; solo cuenta en '
                  'este set.')
TOUR_SWAP_TITLE = 'Arregla un cambio difícil'
TOUR_SWAP_TEXT = 'Haz clic en una canción de al lado y presiona “{swap}”. La app ofrece otras que quedan mejor ahí.'
TOUR_MOVE_TITLE = 'Mover, fijar, deshacer'
TOUR_MOVE_TEXT = ('Arrastra una canción para moverla, y usa “{pin}” para que “{order}” la deje ahí. “{undo}” quita cada paso.')
TOUR_ASIDE_TITLE = 'Canciones sin lugar'
TOUR_ASIDE_TEXT = 'No se encontró el BPM de esta, así que espera al final. Arrástrala al set para usarla de todos modos.'
TOUR_LATER_TITLE = 'Agrega canciones después'
TOUR_LATER_TEXT = 'Presiona esto y elige dónde están las canciones. Cada una va a donde queda mejor.'
TOUR_HEAR_TITLE = 'Escúchalo'
TOUR_HEAR_TEXT = ('“{listen}” reproduce solo el cambio después de la canción en la que hiciste clic. “{play}” lo reproduce todo '
                  'como una sola mezcla, con un ecualizador a la mano.')
TOUR_WAY_TITLE = 'Elige una transición'
TOUR_WAY_TEXT = ('Haz clic en “{auto}” entre dos canciones para elegir cómo pasa una a la otra, por ejemplo “{filter}” o “{echo}”, y cuánto dura. '
                 'Si no, la app elige.')
TOUR_SAVE_TITLE = 'Guarda el set'
TOUR_SAVE_TEXT = ('“{save}” hace una carpeta en “{folder}” con copias numeradas, una lista de reproducción y otra para '
                  'imprimir, para llevarla en una memoria USB. “{saved}” lo abre otra vez.')
TOUR_TAGS_TITLE = 'Solo el BPM y la tonalidad'
TOUR_TAGS_TEXT = ('En la lista de canciones, esto escribe el BPM y la tonalidad en las etiquetas. Hace copias, a menos que elijas '
                  'los originales.')

# ----- Explorer's right-click menu: in the app's own submenu, and on its own -----
EXPLORER, EXPLORER_ALONE = 'BPM y tono', 'BPM y tono con Audio Multitool'

# ----- only for a screen reader -----
MIXFILE_SIZE_NAME = 'Calidad del archivo'

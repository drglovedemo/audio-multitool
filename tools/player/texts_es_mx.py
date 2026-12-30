"""Spanish (Mexico) texts of the Player: the same names and {fields} as ``texts.py`` (glossary and style:
docs/translation.md section 5)."""
from core.language import Plural

# ----- the sidebar tooltip and the ▾ menu -----
DESCRIPTION = 'Reproduce canciones y videos (solo el sonido) desde una lista. Nunca cambia tus archivos.'
SIDEBAR_RECENT = 'Carpetas abiertas recientemente'
SIDEBAR_NONE = 'Aún no hay carpetas agregadas'
SIDEBAR_NONE_TIP = 'Las carpetas que agregues en el Reproductor aparecen aquí.'
DOCK_OPEN_TIP = 'Ir al Reproductor.'
DOCK_OPEN_NAME = 'Abrir el Reproductor'

# ----- the top row and the list -----
ADD_FILES = 'Agregar archivos…'
ADD_FOLDER = 'Agregar carpeta…'
REMOVE = 'Quitar'
PLAY_SELECTED = 'Reproducir la canción seleccionada'
REMOVE_TIP = 'Quita de la lista las canciones seleccionadas.'
CLEAR = 'Vaciar'
CLEAR_TIP = 'Vacía la lista y detiene la reproducción. No se borra nada.'
FIND = 'Buscar en la lista'
FIND_PLACEHOLDER = 'Buscar título, artista, álbum'
FIND_TIP = 'Busca en la lista por título, artista, álbum o nombre de archivo ({keys})'
FIND_CLEAR = 'Borrar la búsqueda y mostrar todas las canciones'
FIND_TO_LIST = 'Buscar: ir a las canciones encontradas'
FOUND = '{count} de {total} canciones'
FOUND_NONE = 'Ninguna canción de la lista coincide con “{text}”.'
SAVE_LIST = 'Guardar la lista como archivo…'
SAVE_LIST_LABEL = 'Nombre del archivo de la lista:'
JOB_SAVE_LIST = 'Guardar la lista del Reproductor como archivo'
LIST_SAVED = Plural('Se guardó {count} canción como “{name}”.', 'Se guardaron {count} canciones como “{name}”.')
SLEEP = 'Temporizador para dormir'
SLEEP_OFF = 'Apagado'
SLEEP_MINUTES = '{count} minutos'
SLEEP_AFTER_SONG = 'Después de esta canción'
SLEEP_SHOWN = 'Se detiene en {count} min'
SLEEP_SHOWN_SONG = 'Se detiene después de esta canción'
SLEEP_CANCEL_TIP = 'Haz clic para apagar el temporizador'
SLEEP_IS_OFF = 'El temporizador está apagado.'
SLEEP_PAUSED = 'El temporizador puso la música en pausa.'
MORE = 'Más'
MORE_TIP = 'Más opciones de la lista'
MENU_PLAY = 'Reproducir'
MENU_PLAY_NEXT = 'Reproducir después'
MENU_TOP = 'Mover hasta arriba'
MENU_UP = 'Subir'
MENU_DOWN = 'Bajar'
MENU_SHOW = 'Mostrar en {manager}'
INFO_ACTION = 'Información del archivo…'
INFO_TITLE = 'Información del archivo'
INFO_READING = 'Leyendo el archivo…'
INFO_FAILED = 'No se pudo leer “{name}”. {reason}'
INFO_FILE = 'Archivo'
INFO_NAME = 'Nombre'
INFO_FOLDER = 'Carpeta'
INFO_TYPE = 'Tipo de archivo'
INFO_SIZE = 'Tamaño'
INFO_SIZE_VALUE = '{size} ({count} bytes)'
INFO_CHANGED = 'Último cambio'
INFO_SOUND = 'Sonido'
INFO_CODEC = 'Códec'
INFO_QUALITY = 'Compresión'
INFO_LOSSLESS = 'Sin pérdida'
INFO_LOSSY = 'Con pérdida'
INFO_BITRATE = 'Tasa de bits'
INFO_KBPS = '{count} kbps'
INFO_KBPS_ABOUT = 'unos {count} kbps'
INFO_SAMPLE_RATE = 'Frecuencia de muestreo'
INFO_BIT_DEPTH = 'Profundidad de bits'
INFO_BITS = '{count} bits'
INFO_CHANNELS = 'Canales'
INFO_MONO = 'Mono'
INFO_STEREO = 'Estéreo'
INFO_LENGTH = 'Duración'
INFO_ENCODER = 'Hecho con'
INFO_PICTURE = 'Imagen'
INFO_COVER = 'Portada'
INFO_NO_COVER = 'El archivo no tiene'
UNDO = 'Deshacer'
UNDO_WHAT = 'Deshacer Quitar, Vaciar o arrastrar'
UNDO_MOVE = 'Deshacer el movimiento'
UNDO_REMOVE = Plural('Regresar {count} canción', 'Regresar {count} canciones')
BRING_BACK = 'Recuperar la última lista'
REMOVED = Plural('Se quitó {count} canción de la lista.', 'Se quitaron {count} canciones de la lista.')
PUT_BACK = Plural('{count} canción regresó a la lista.', '{count} canciones regresaron a la lista.')
WILL_PLAY_NEXT = Plural('“{title}” sigue después.', 'Siguen {count} canciones, empezando con “{title}”.')
MOVED = Plural('Se movió “{title}”.', 'Se movieron {count} canciones.')
MOVED_SHUFFLE = 'Aleatorio está activado, así que lo que sigue no cambia.'
MOVED_BACK = 'Todo está de nuevo donde estaba.'
DRAG_FINDING = 'Primero borra la búsqueda y luego arrastra las canciones para moverlas.'
NEXT = 'Sigue: {title}'
NEXT_AGAIN = 'Sigue: esta canción otra vez'
NEXT_NONE = 'Esta es la última canción'
GO_TO_PLAYING = 'Ir a la canción que suena'
TALL_LIST = 'Lista más alta'
TALL_LIST_TIP = 'Oculta la portada y el nombre de la canción para que quepan más canciones.'
SHOW_COVER = 'Mostrar la portada'
SHOW_COVER_TIP = 'Vuelve a mostrar la portada y el nombre de la canción.'
ROW_REMOVE = 'Quitar de la lista'
MINUTES = '{minutes} min'
HOURS = '{hours} h {minutes} min'
TIME_LEFT = 'faltan {time}'
COLUMNS = ('Título', 'Artista', 'Álbum', 'Duración')
LIST_NAME = 'Canciones por reproducir'
EMPTY_HINT = 'Agrega canciones para reproducirlas, o suéltalas en esta ventana.'
NO_SONGS = 'Primero agrega canciones a la lista.'
ADD_SONGS_TITLE = 'Agregar canciones'
MEDIA_FILTER = 'Canciones, videos y listas ({extensions});;Todos los archivos (*.*)'
ADD_FOLDER_TITLE = 'Agregar las canciones de esta carpeta (y sus subcarpetas)'

# ----- what is playing -----
ARTIST_AND_ALBUM = 'Artista y álbum'
ALBUM = 'Álbum'
EDIT_TAGS = 'Editar etiquetas'
EDIT_TAGS_TIP = 'Abre esta canción en Biblioteca y etiquetas para cambiar sus etiquetas o su portada.'
BIG_VIEW = 'Vista grande'
LIST_VIEW = 'Vista de lista'
BIG_VIEW_TIP = 'Muestra la portada en grande y oculta la lista de canciones y el ecualizador.'
COVER_MOVE_TIP = 'Arrastra hacia los lados para poner la portada a la izquierda, al centro o a la derecha.'
COVER_GRIP_TIP = 'Arrastra para cambiar el tamaño de la portada. Haz doble clic para el tamaño normal.'
ROW_GRIP = 'Tamaño de las filas y portadas'
ROW_GRIP_TIP = 'Arrastra para agrandar o achicar las filas y portadas. Haz doble clic para el tamaño normal.'
ROW_GRIP_SIZE = '{size} píxeles'
LIST_VIEW_TIP = 'Vuelve a mostrar la lista de canciones y el ecualizador.'
MUTE = 'Silenciar'
UNMUTE = 'Activar el sonido'
VOLUME_TIP = 'Volumen del Reproductor. El volumen de tu computadora sigue aplicando.'
POSITION_OF = '{played} de {length}'
SHUFFLE = 'Aleatorio'
REPEAT = 'Repetir'
SHUFFLE_TIPS = {True: 'Aleatorio: activado', False: 'Aleatorio: desactivado'}
SHUFFLE_NAMES = {True: 'Aleatorio, activado', False: 'Aleatorio, desactivado'}
REPEAT_TIPS = {'off': 'Repetir: desactivado', 'all': 'Repetir: toda la lista', 'one': 'Repetir: esta canción'}
REPEAT_NAMES = {'off': 'Repetir, desactivado', 'all': 'Repetir, toda la lista', 'one': 'Repetir, esta canción'}

# ----- the status line -----
READING = 'Leyendo canciones…'
JOB_ADD = Plural('Agregar {count} elemento al Reproductor', 'Agregar {count} elementos al Reproductor')
ADDED = Plural('Se agregó {count} canción.', 'Se agregaron {count} canciones.')
PLAYED_LISTED = 'Se reproduce “{title}”, que ya estaba en la lista.'
ADDED_MORE = Plural('Se agregó {count} canción más.', 'Se agregaron {count} canciones más.')
NOT_ADDED = ' No se agregó: {notes}'
NOTHING_FOUND = 'No se encontró nada para reproducir. {notes}'
LAST_SONG = 'Esa era la última canción.'
REOPENED = Plural('Regresó tu última lista: {count} canción.', 'Regresó tu última lista: {count} canciones.')
BROUGHT_BACK = Plural('Se agregó la {count} canción de tu última lista.',
                      'Se agregaron las {count} canciones de tu última lista.')
LIST_KEPT = Plural('Tu última lista ({count} canción) sigue guardada.', 'Tu última lista ({count} canciones) sigue guardada.')
LIST_ADD = 'Agregarla aquí'
LIST_DAMAGED = 'No se pudo volver a abrir tu última lista: su archivo está dañado. Tus canciones están intactas: agrégalas otra vez.'
CONNECTING = 'Conectando'
CONNECTING_OUTPUT = 'Conectando con la salida de sonido…'
CONNECTING_TO = 'Conectando con “{name}”…'
FILE_GONE = '“{name}” ya no está ahí.'
FOLDER_GONE = 'La carpeta “{name}” ya no está ahí, así que se quitó de la lista.'
NOTE_CANNOT_PLAY = '{name} (no se puede reproducir: {reason})'

# ----- why a song or the sound output failed (the song's own errors start with “name”) -----
STREAM_PROBLEMS = {
    'missing': 'no se encontró (se movió o se borró).',
    'permission': 'no se pudo abrir: la app no tiene permiso para leerlo.',
    'invalid': 'no se pudo reproducir: está dañado o no es un archivo de sonido.',
    'silent': 'no se pudo reproducir: no tiene sonido.',
    'io': 'se detuvo: ya no se pudo leer el archivo (¿se desconectó su unidad?).',
}
STREAM_NAMED = '“{name}” {words}'
STREAM_UNPLAYABLE = '“{name}” no se pudo reproducir.'
STREAM_SAID = ' ffmpeg dijo: {detail}'
STREAM_FAILED = '“{name}” no se pudo reproducir: {error}'
NO_SCIPY = ('El ecualizador no pudo iniciar porque el paquete “scipy” no está instalado. Vuelve a instalar los '
            'requisitos de la app (mira el README), o apaga el ecualizador.')
NO_OUTPUT = ('No se encontró ninguna salida de sonido. Conecta bocinas o audífonos, o elige una salida de sonido en '
             'la configuración de sonido de tu computadora, y vuelve a presionar Reproducir.')
DISCONNECTED = ('La salida de sonido “{name}” se desconectó y no se encontró otra. La reproducción está en pausa: '
                'conecta bocinas o audífonos y presiona Reproducir.')
NOT_RESPONDING = ('La salida de sonido “{name}” dejó de funcionar. La reproducción está en pausa: presiona '
                  'Reproducir para intentarlo otra vez, o elige otra salida en la configuración de sonido de tu '
                  'computadora.')
EMPTY = '“{name}” no se pudo reproducir: no tiene sonido.'
CHOSEN_MISSING = ('La salida de sonido “{name}” no está conectada, así que el Reproductor usa “{using}” por ahora. '
                  'Vuelve a “{name}” cuando se conecte de nuevo.')
CHOSEN_BUSY = ('No se pudo abrir la salida de sonido “{name}” (puede que otra app la use sola), así que el Reproductor '
               'usa “{using}” por ahora y vuelve a intentar con “{name}” más tarde.')
CHOSEN_BACK = 'El Reproductor vuelve a sonar en “{name}”.'
OUTPUT_NAME = 'Salida de sonido'
OUTPUT_LINE = 'Salida de sonido: {name}'
OUTPUT_TIP = ('Salida de sonido: {name}. Haz clic para elegir dónde suena el Reproductor (el sonido de la computadora '
              'se queda donde está).')
OUTPUT_DEFAULT = 'Seguir la predeterminada de {system}'
OUTPUT_DEFAULT_SHORT = 'la predeterminada de {system}'
OUTPUT_DEFAULT_LABEL = 'Predeterminada de {system}'
OUTPUT_MISSING = '{name} (no conectada)'
OUTPUT_LOOKING = 'Buscando salidas de sonido…'
OUTPUT_CHOSEN = 'El Reproductor ahora suena en “{name}”.'
OUTPUT_CHOSEN_DEFAULT = 'El Reproductor ahora sigue la salida predeterminada de {system}.'
OUTPUT_COULD_NOT_OPEN = ('No se pudo abrir la salida de sonido “{name}”. Elige otra salida en la configuración de '
                         'sonido de tu computadora y vuelve a presionar Reproducir.')

# ----- the equalizer -----
EQ_NAME = 'Ecualizador'
EQ_TIP = 'Enciende o apaga el ecualizador. Los controles deslizantes conservan su lugar. Mover uno lo enciende.'
PRESET_NAME = 'Preajuste del ecualizador'
PRESET_TIP = ('Ajustes listos de los controles deslizantes, y los tuyos. Si mueves uno a mano, esto cambia a '
              'Personalizado.')
PRESET_NAMES = {'Flat': 'Plano', 'Bass boost': 'Más graves', 'Bass cut': 'Menos graves', 'Vocal': 'Voz',
                'Treble boost': 'Más agudos', 'Loudness': 'Sonoridad', 'Custom': 'Personalizado'}
OWN_PRESETS = 'Tus preajustes'
SAVE_PRESET = 'Guardar como preajuste…'
RENAME_PRESET = 'Cambiar el nombre de “{name}”…'
DELETE_PRESET = 'Eliminar “{name}”'
PRESET_MORE = 'Tus preajustes: guardar, cambiar nombre, eliminar'
PRESET_MORE_TIP = 'Guarda los controles como uno de tus preajustes, o cambia el nombre de uno tuyo o elimínalo.'
RENAME_PRESET_NONE = 'Cambiar el nombre del preajuste…'
DELETE_PRESET_NONE = 'Eliminar preajuste'
OWN_PRESET_TIP = 'Tu propio preajuste: recupera sus bandas y sus niveles.'
SAVE_PRESET_TITLE = 'Guardar preajuste del ecualizador'
SAVE_PRESET_LABEL = ('Nombre para los controles tal como están ahora (también sus bandas). Si usas el nombre de uno de '
                     'tus preajustes, lo reemplaza.')
RENAME_PRESET_TITLE = 'Cambiar el nombre del preajuste'
RENAME_PRESET_LABEL = 'Nuevo nombre para “{name}”:'
SAVE_BUTTON = 'Guardar'
RENAME_BUTTON = 'Cambiar nombre'
CANCEL = 'Cancelar'
DELETE_PRESET_QUESTION = '¿Eliminar tu preajuste “{name}”?'
DELETE_PRESET_INFO = 'Los controles se quedan como están. Los preajustes incluidos también se quedan.'
DELETE_BUTTON = 'Eliminar'
KEEP_BUTTON = 'Conservarlo'
NAME_EMPTY = 'Escribe un nombre.'
NAME_TOO_LONG = 'Usa como máximo {count} caracteres.'
NAME_BUILT_IN = '“{name}” es un preajuste incluido. Elige otro nombre.'
NAME_TAKEN = 'Ya tienes un preajuste llamado “{name}”. Elige otro nombre.'
PRESETS_FULL = ('Tienes {count} preajustes, el máximo posible. Elimina uno primero, o usa el nombre de uno para '
                'reemplazarlo.')
ADJUST = 'Ajustar bandas'
ADJUST_TIP = 'Muestra u oculta los controles deslizantes. El ecualizador funciona de las dos formas.'
ROOM_NOTE = 'El realce baja el volumen {db} dB'
ROOM_TIP = ('A este volumen no queda espacio para el realce, así que toda la canción baja un poco en lugar de '
            'distorsionarse. Baja el volumen aquí y súbelo en tu computadora, bocinas o audífonos, y el realce se oirá '
            'completo.')
LIMITER = 'Limitador'
LIMITER_TIP = ('Baja con suavidad los momentos fuertes antes de que se distorsionen, para que un realce pueda oírse '
               'más. Solo funciona mientras el ecualizador sube el volumen de algo.')
LIMITER_NOTE = 'Limitador apagado: las partes fuertes pueden distorsionarse'
LIMITER_QUESTION = '¿Apagar el limitador?'
LIMITER_WARNING = ('Sin el limitador, las partes fuertes pueden pasar del máximo y sonar muy distorsionadas. Hazlo '
                   'solo si tu música tiene margen de sobra.')
LIMITER_TURN_OFF = 'Apagar el limitador'
LIMITER_KEEP = 'Dejarlo encendido'
RESET = 'Restablecer'
RESET_TIP = 'Regresa todos los controles deslizantes a 0 dB.'
ADD_BAND = 'Agregar banda'
ADD_TIP = 'Agrega una banda a 0 dB, en una frecuencia libre. Escribe otra frecuencia en su casilla si quieres.'
ADD_FULL = '{count} bandas es lo máximo que puede tener el ecualizador.'
REMOVE_BAND = 'Quitar banda'
REMOVE_BAND_NAMED = 'Quitar {name}'
REMOVE_BAND_NAME = 'Quitar la banda de {name}'
REMOVE_BAND_TIP = 'Quita la banda en la que hiciste clic o escribiste por última vez.'
REMOVE_PICK = ('Primero haz clic en el control deslizante o en la casilla de frecuencia de una banda, y luego '
               'presiona esto para quitarla.')
REMOVE_FEW = 'El ecualizador necesita al menos {count} bandas.'
STANDARD_BANDS = 'Bandas estándar'
STANDARD_TIP = ('Regresa a las diez bandas estándar (de 31 Hz a 16 kHz). Los controles deslizantes conservan más o '
                'menos la misma forma.')
STANDARD_ALREADY = 'Las bandas ya son las diez estándar.'
FREQUENCY_HELP = 'Escribe una frecuencia de 20 Hz a 20 kHz, como 62, 1.5k o 1500.'
FREQUENCY_BOX_TIP = '{help} Presiona Enter para usarla.'
FREQUENCY_NAME = 'Frecuencia de la banda de {name}'
NOT_A_FREQUENCY = '“{shown}” no es una frecuencia. {help}'
OUTSIDE_RANGE = '{name} está fuera de lo que puede usar el ecualizador. {help}'
BAND_TAKEN = 'Otra banda ya usa {name}. Elige una frecuencia distinta.'
GAIN_ZERO = '0 dB'
GAIN_PLUS = 'más {db} dB'
GAIN_MINUS = 'menos {db} dB'
RATE_NOTE = Plural('La banda de {listed} es demasiado alta para esta salida de sonido ({rate}) y está apagada.',
                   'Las bandas de {listed} son demasiado altas para esta salida de sonido ({rate}) y están '
                   'apagadas.')
AND = ' y '

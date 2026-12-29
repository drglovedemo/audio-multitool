"""Spanish (Mexico) texts of the Convert tool: the same names and {fields} as ``texts.py`` (glossary and style:
docs/translation.md section 5)."""
from core.language import Plural

TOOL_NAME = 'Convertir'

# ----- the sidebar tooltip -----
DESCRIPTION = ('Convierte audio (o el audio de un video) a MP3, AAC, FLAC, WAV, ALAC, Ogg, Opus, AIFF, WavPack o '
               'cualquier formato que ofrezca FFmpeg.')

# ----- the top row -----
ADD_FILES = 'Agregar archivos…'
ADD_FOLDER = 'Agregar carpeta…'
REMOVE = 'Quitar'
REMOVE_TIP = 'Quita de la lista los archivos seleccionados (tecla Supr). No se borra nada.'
CLEAR = 'Vaciar'
CLEAR_TIP = 'Vacía la lista. No se borra nada.'
CAPABILITIES = 'Capacidades'
CAPABILITIES_TIP = 'Todos los formatos de audio que tu FFmpeg puede escribir y leer.'

# ----- the list -----
COLUMNS = ('Archivo de origen', 'Sonido', 'Estado / salida')
LIST_NAME = 'Archivos por convertir'
EMPTY_HINT = 'Agrega archivos de audio o video para convertir, o suéltalos en esta ventana.'
ADD_FILES_TITLE = 'Agregar archivos de audio o video'
MEDIA_FILTER = 'Archivos multimedia ({extensions});;Todos los archivos (*.*)'
ADD_FOLDER_TITLE = 'Agregar los archivos de audio de esta carpeta (y sus subcarpetas)'
STREAM_PROMPT = 'Este archivo tiene varios flujos de audio. Convertir:'
STREAM_NAME = 'Flujo de audio por convertir'
STREAM_MORE = '  (+{count} más)'
STREAM_NUMBER = 'Flujo {number}'
STREAM_UNKNOWN = 'formato desconocido'
STREAM_CHANNELS = {1: 'mono', 2: 'estéreo'}
STREAM_CHANNELS_MORE = '{count} canales'
STREAM_BITS = '{bits} bits'
STREAM_FLOAT = '{bits} bits flotante'

# ----- the format strip -----
FORMAT_NAME = 'Formato de salida'
FIELD_PRESET = 'Convertir a'
FIELD_MODE = 'Control de tasa'
FIELD_BITRATE = 'Tasa de bits (kbps)'
FIELD_BITS = 'Profundidad de bits PCM'
FIELD_RATE = 'Muestreo (Hz)'
FIELD_CHANNELS = 'Canales'
KEEP_FOLDERS = 'Conservar carpetas de álbum'
KEEP_FOLDERS_TIP = ('Las canciones agregadas con una carpeta van a una carpeta con el mismo nombre dentro de “Converted”, '
                    'con sus subcarpetas (CD1, CD2). Las que agregas una por una van directo a “Converted”. No cambia '
                    '“Convertir junto a los originales”.')
ADVANCED_HEADING = 'Opciones avanzadas'
FIELD_ENCODER = 'Codificador de audio'
FIELD_CONTAINER = 'Contenedor'
FIELD_EXTENSION = 'Extensión'
PRESET_TIP = ('Elige un formato común, o Avanzado para usar cualquier codificador y contenedor que ofrezca FFmpeg.\n'
              'Cada archivo convertido se revisa antes de guardarse.\n'
              'La frecuencia de muestreo y los canales se conservan cuando el formato lo permite; los cambios se '
              'avisan.')
PRESERVE = 'Conservar'
PRESET_NAMES = {'Car or phone': 'Auto o celular (MP3 320)', 'Advanced': 'Avanzado'}
MODE_NAMES = {'Encoder default': 'Predeterminado del codificador', 'Bitrate (kbps)': 'Tasa de bits (kbps)',
              'Quality': 'Calidad'}
AMOUNT_QUALITY = 'Calidad'
AMOUNT_QUALITY_RANGE = 'Calidad ({low} a {high}, {better} es mejor)'
BETTER_LOWER = 'menor'
BETTER_HIGHER = 'mayor'
NOTE_CAR = ('MP3 a {kbps} kbps, que leen los estéreos de auto, los celulares y los reproductores USB. Unos {size} MB por '
            'minuto.')
NOTE_QUALITY_RANGE = 'Rango de calidad de {encoder}: de {low} a {high} ({better}).'
NOTE_LOWER_BETTER = 'menor es mejor'
NOTE_HIGHER_BETTER = 'mayor es mejor'
NOTE_SIZE = 'Unos {size} MB por minuto. Una canción ya comprimida no mejora con una tasa de bits más alta.'
NOTE_ENCODER_DEFAULT = ('El valor propio del codificador, unos {kbps} kbps en estéreo. Elige una tasa de bits para mejor '
                        'calidad.')
NOTE_KEEP_DEPTH = ('Conservar mantiene la profundidad de bits de cada canción. Las canciones comprimidas (MP3, AAC…) quedan en '
                   '16 bits.')
NOTE_16_BIT = 'Las canciones de 24 o 32 bits se reducen a 16 bits, el estándar del CD.'
NOTE_BITRATE = 'Tasa de bits en kbps, por ejemplo 128, 192, 256 o 320.'

# ----- problems with a setting (``logic.build_settings``) -----
UNKNOWN_PRESET = 'Preajuste desconocido: “{name}”.'
UNKNOWN_MODE = 'Control de tasa desconocido: “{name}”.'
CHOOSE_ENCODER = 'Elige un codificador y un contenedor.'
TYPE_EXTENSION = 'Escribe la extensión del archivo, por ejemplo mp3.'
LABEL_RATE = 'La frecuencia de muestreo'
LABEL_CHANNELS = 'Los canales'
LABEL_BITRATE = 'La tasa de bits'
LABEL_QUALITY = 'La calidad'
MUST_BE_NUMBER = '{label} debe ser un número (o Conservar), no “{text}”.'
TYPE_BITRATE = 'Escribe una tasa de bits en kbps, por ejemplo 192.'
TYPE_QUALITY = 'Escribe un valor de calidad.'
RATE_ABOVE_ZERO = 'La frecuencia de muestreo debe ser mayor que 0.'
CHANNELS_RANGE = 'Los canales deben estar entre 1 y 64.'
BITRATE_RANGE = 'La tasa de bits para {format} debe estar entre {low} y {high} kbps.'
CHECK_SETTING = 'Revisa el ajuste marcado debajo de “Convertir a”.'
CHECK_SETTINGS_TITLE = 'Revisa la configuración'

# ----- the buttons under the list -----
STATUS_CHECKING = 'Revisando FFmpeg…'
RECHECK = 'Revisar FFmpeg otra vez'
RECHECK_TIP = 'Busca FFmpeg otra vez, por ejemplo después de poner su ruta en Configuración.'
OPEN_FOLDER = 'Abrir carpeta'
OPEN_FOLDER_TIP = 'Abre la carpeta de los archivos convertidos de esta lista, o la carpeta “Converted”.'
PLAY = 'Reproducir'
PLAY_TIP = ('Reproduce los archivos convertidos en el Reproductor: los seleccionados, o todos (clic derecho para '
            'Agregar a la cola).')
SEND_TIP = ('Abre los archivos convertidos en Biblioteca y etiquetas: los de las filas seleccionadas, o todos. Solo '
            'se envían los archivos que se ven en la lista.')
SEND_SELECTED = 'Enviar selección a Biblioteca'
SEND_ALL = 'Enviar todo a Biblioteca'
COUNT_SUFFIX = ' ({count})'
CANCEL = 'Cancelar'
CONVERT = 'Convertir'
CONVERT_COUNT = Plural('Convertir {count} archivo', 'Convertir {count} archivos')
CONVERT_SELECTED = Plural('Convertir {count} archivo seleccionado', 'Convertir {count} archivos seleccionados')
CONVERT_TIP = ('Convierte los archivos seleccionados en la carpeta “Converted”. Sin selección, todos los archivos '
               'que aún no se han convertido con esta configuración.')
PLAY_MENU = 'Reproducir'
ADD_TO_QUEUE = 'Agregar a la cola'

# ----- FFmpeg -----
JOB_CHECK = 'Revisar los codificadores de FFmpeg'
FFMPEG_NOT_CHECKED = ('No se pudo revisar FFmpeg. Pon su ruta en Configuración y presiona Revisar FFmpeg otra vez.')
CAPABILITIES_TITLE = 'Lo que puede hacer tu FFmpeg'
CAPABILITIES_NOTE = 'Todos los formatos que el FFmpeg de esta computadora puede escribir y leer. Solo hace falta para la opción Avanzado.'
CAPABILITIES_AGAIN_TIP = 'Úsalo después de cambiar las rutas de los programas en Configuración.'
CAPS_ENCODERS = 'Codificadores de audio (lo que puede escribir)'
CAPS_CONTAINERS = 'Contenedores de archivo (no todos aceptan todos los códecs)'
CAPS_DECODERS = 'Decodificadores de audio (lo que puede leer)'

# ----- adding files -----
JOB_INSPECT = Plural('Revisar {count} elemento', 'Revisar {count} elementos')
INSPECTED = 'Revisados {done} de {total}'
ADDED_FILES = Plural('Se agregó {count} archivo', 'Se agregaron {count} archivos')
IN_LIST = ' {count} en la lista.'
NO_AUDIO = '{name} no tiene flujo de audio.'
SKIP_NOT_FOUND = '{name} (no encontrado)'

# ----- the row statuses (every variant of one status starts with the same word) -----
STATUS_READY = 'Preparado'
STATUS_WAITING = 'En espera'
STATUS_CONVERTING = 'Convirtiendo'
STATUS_CONVERTING_PERCENT = 'Convirtiendo {percent}%'
STATUS_CONVERTING_UNKNOWN = 'Convirtiendo…'
STATUS_DONE = 'Listo'
STATUS_DONE_AS = 'Listo → {name}'
STATUS_DONE_NOTES = 'Listo → {name}  ({notes})'
STATUS_WARNING = 'Listo, con una advertencia'
STATUS_WARNING_AS = 'Listo, con una advertencia → {name}: {warnings}'
STATUS_WARNING_NOTES = 'Listo, con una advertencia → {name}: {warnings}  ({notes})'
STATUS_FAILED = 'Falló'
STATUS_FAILED_WITH = 'Falló: {error}'
STATUS_CANCELLED = 'Cancelado'
STATUS_NOT_CONVERTED = 'No se convirtió (cancelado)'

# ----- the Details window -----
DETAILS_TITLE = 'Detalles de la conversión'
DETAILS_SAVED_AS = 'Guardado como: {path}'
DETAILS_NOTES = 'Notas:'

# ----- converting -----
NOTHING_TO_PLAY = 'Aún no hay nada convertido para reproducir. Primero convierte los archivos.'
CONVERT_BESIDE = 'Convertir junto a los originales'
CONVERT_BESIDE_SHORT = 'Junto a los originales'
CONVERT_BESIDE_TIP = ('Pone cada archivo convertido en la misma carpeta que su original, en lugar de “Converted”. Un '
                      'archivo del mismo formato reemplaza a su original (la versión anterior va a la Papelera de '
                      'reciclaje). Pregunta antes.')
CONVERT_BESIDE_TITLE = '¿Convertir junto a tus originales?'
CONVERT_BESIDE_CONFIRM = Plural('{count} archivo se convertirá en su propia carpeta (un nombre ya usado ahí recibe '
                                '“ (1)”).',
                                '{count} archivos se convertirán en sus propias carpetas (un nombre ya usado ahí '
                                'recibe “ (1)”).')
CONVERT_BESIDE_REPLACES = Plural(
    '\n\n{count} de ellos ya tiene este tipo de archivo, así que se reemplaza por la versión recodificada (recodificar '
    'puede perder calidad). Su versión anterior va a la Papelera de reciclaje, así que puedes recuperarla desde ahí. Si el '
    'archivo nuevo tuviera menos que el original (solo el sonido de un video, por ejemplo), el original se queda y el nuevo '
    'va junto a él.',
    '\n\n{count} de ellos ya tienen este tipo de archivo, así que cada uno se reemplaza por su versión recodificada '
    '(recodificar puede perder calidad). Las versiones anteriores van a la Papelera de reciclaje, así que puedes '
    'recuperarlas desde ahí. Si un archivo nuevo tuviera menos que su original (solo el sonido de un video, por ejemplo), '
    'ese original se queda y el nuevo va junto a él.')
CONVERT_BESIDE_ASK = '\n\n¿Convertir ahora?'
CONVERTED_BESIDE = Plural('Se convirtió {count} archivo junto a su original.',
                          'Se convirtieron {count} archivos junto a sus originales.')
CONVERTED_REPLACED = Plural(' {count} reemplazó a su original (versión anterior en la Papelera de reciclaje, o en '
                            '“{folder}” de la carpeta de salida si no se pudo usar la Papelera).',
                            ' {count} reemplazaron a sus originales (versiones anteriores en la Papelera de reciclaje, o '
                            'en “{folder}” de la carpeta de salida si no se pudo usar la Papelera).')
ALL_CONVERTED = ('Todos los archivos de la lista ya están convertidos con esta configuración. Selecciona archivos '
                 'para convertirlos otra vez.')
JOB_PROGRESS = '{number} de {total}: {name}'
JOB_DONE = 'Convertidos {done} de {total}'
JOB_CONVERT = Plural('Convertir {count} archivo a {extension}', 'Convertir {count} archivos a {extension}')
CONVERTING_FILES = Plural('Convirtiendo {count} archivo…', 'Convirtiendo {count} archivos…')
CONVERTED_INTO = Plural('Se convirtió {count} archivo en “{folder}”.', 'Se convirtieron {count} archivos en “{folder}”.')
CONVERTED_FAILED = ' Con error: {count} (clic derecho en una fila → Detalles…).'
STOPPED_CANCELLED = 'Cancelado'
STOPPED_WITH = 'Detenido: {reason}'
STOPPED_FAILED = 'el trabajo falló'
STOPPED_SUMMARY = '{reason}: {saved} guardados, {failed} fallaron, {not_done} sin convertir.'

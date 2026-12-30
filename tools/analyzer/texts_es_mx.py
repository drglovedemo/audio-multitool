"""Spanish (Mexico) texts of the BPM & Key tool: the same names and {fields} as ``texts.py`` (glossary and style:
docs/translation.md section 5)."""
from core.language import Plural

TOOL_NAME = 'BPM y tonalidad'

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
RANGE_TIP = ('Automático muestra cada canción a la velocidad con la que más probablemente se siente.\n'
             'Un rango divide a la mitad o duplica cada BPM para que quepa (85 o 170 se vuelve 85 en 70–140),\n'
             'como el ajuste de rango de BPM de los programas para DJ.')

# ----- the list -----
COLUMNS = ('Archivo', 'BPM', 'Tonalidad', 'Camelot', 'Notas')
LIST_NAME = 'Resultados de BPM y tonalidad'
CAMELOT_TIP = ('Código de tonalidad para DJ. Las canciones con el mismo código, a un paso (8A–9A) o con el mismo '
               'número (8A–8B) se mezclan bien. Haz clic derecho en una canción para ver solo las que se mezclan con ella.')
EMPTY_HINT = 'Agrega canciones para analizarlas automáticamente, o suéltalas en esta ventana.'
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
CHANGE_UNKNOWN = 'no se puede saber: falta el BPM o la tonalidad'

# ----- the buttons under the list -----
PLAY = 'Reproducir'
PLAY_TIP = 'Reproduce las canciones seleccionadas en el Reproductor (clic derecho para Agregar a la cola).'
OPEN_FOLDER = 'Abrir carpeta'
OPEN_FOLDER_TIP = 'Abre la carpeta de lo último que guardaste aquí (canciones o una lista), o la carpeta “Reports”.'
COPY = 'Copiar resultados'
COPY_COUNT = 'Copiar resultados ({count})'
COPY_TIP = 'Copia la lista (en su orden actual) para pegarla en Excel, Numbers o un documento.'
SAVE = 'Guardar como CSV'
SAVE_COUNT = 'Guardar como CSV ({count})'
SAVE_TIP = 'Guarda la lista como un archivo de hoja de cálculo en la carpeta “Reports”.'
SAVE_PLAYLIST = 'Guardar lista…'
SAVE_PLAYLIST_TIP = ('Guarda las canciones que se muestran, en este orden, como archivo de lista (.m3u8) en la carpeta '
                     '“Playlists”, para el Reproductor de aquí y para otros programas.')
PLAYLIST_TITLE = 'Guardar como lista de reproducción'
PLAYLIST_LABEL = 'Nombre del archivo de la lista:'
PLAYLIST_SAVE = 'Guardar'
SAVE_TAGS = 'Guardar en etiquetas'
SAVE_TAGS_COUNT = 'Guardar en etiquetas ({count})'
SAVE_TAGS_TIP = ('Escribe el BPM y la tonalidad en las etiquetas de las canciones, donde los leen los programas para DJ y '
                 'Biblioteca y etiquetas: las canciones seleccionadas, o todas las que tienen resultado. Antes muestra lo '
                 'que se va a escribir.')
COPY_SHORT, SAVE_SHORT, SAVE_PLAYLIST_SHORT, SAVE_TAGS_SHORT = 'Copiar', 'CSV', 'Lista…', 'Etiquetas'
COUNT_SUFFIX = ' ({count})'
CANCEL = 'Cancelar'
ANALYZE = 'Analizar'
ANALYZE_SELECTED = Plural('Analizar {count} canción seleccionada', 'Analizar {count} canciones seleccionadas')
ANALYZE_COUNT = Plural('Analizar {count} canción', 'Analizar {count} canciones')
ANALYZE_TIP = ('Analiza las canciones seleccionadas, o todas las que aún no tienen resultado.\n'
               'Las canciones que agregas se analizan automáticamente. Los resultados se recuerdan: selecciona '
               'canciones para analizarlas otra vez.')
PLAY_MENU = 'Reproducir'
ADD_TO_QUEUE = 'Agregar a la cola'

# ----- only the songs that mix with one song (the bar above the list) -----
MIX_MENU = 'Mostrar canciones que se mezclan con esta'
MIX_BAR = Plural('{count} canción se mezcla con “{name}” ({code}, {bpm} BPM)',
                 '{count} canciones se mezclan con “{name}” ({code}, {bpm} BPM)')
MIX_NONE = 'Ninguna otra canción de la lista se mezcla con “{name}” ({code}, {bpm} BPM).'
MIX_TIP = ('Se muestran las canciones con el mismo código Camelot, a un paso o con el mismo número, y con una velocidad\n'
           'a menos de 6% de diferencia (también a la mitad o al doble). Se incluyen los resultados dudosos.')
MIX_ALL = 'Mostrar todas'
MIX_ALL_TIP = 'Vuelve a mostrar todas las canciones de la lista.'
MIX_NEEDS = 'Primero haz clic en una canción que tenga BPM y tonalidad para ver las que se mezclan con ella.'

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
ALL_HAVE_RESULT = 'Todas las canciones ya tienen resultado. Selecciona canciones para analizarlas otra vez.'
JOB_PROGRESS = '{done} de {total}: {name}'
JOB_ANALYZE = Plural('Buscar el BPM y la tonalidad de {count} canción', 'Buscar el BPM y la tonalidad de {count} canciones')
ANALYZING = Plural('Analizando {count} canción…', 'Analizando {count} canciones…')
STOPPED = 'El análisis se detuvo. Presiona Analizar para terminar las canciones que faltan.'
ANALYZED = Plural('Se analizó {count} canción.', 'Se analizaron {count} canciones.')
ANALYZED_KNOWN = Plural(' {count} ya se conocía de antes.', ' {count} ya se conocían de antes.')
ALL_KNOWN = Plural('Esta canción ya se había analizado; se muestra su resultado. Selecciónala y presiona Analizar para '
                   'repetirla.',
                   'Estas {count} canciones ya se habían analizado; se muestran sus resultados. Selecciona canciones y '
                   'presiona Analizar para repetirlas.')
NOT_REMEMBERED = 'Los resultados se muestran, pero no se pudieron recordar para la próxima vez: {reason}'
ANALYZED_FAILED = ' No se pudieron leer: {count}; mira Notas.'

# ----- the Details window and the results -----
DETAILS_TITLE = 'Detalles de BPM y tonalidad'
DETAILS_SUMMARY = '{name}: {state}'
DETAILS_FAILED = 'no se pudo analizar'
DETAILS_DONE = 'analizada'
DETAILS_IN_TAGS = 'En sus etiquetas: {values}'
SELECT_FIRST = 'Primero selecciona las canciones que quieres reproducir.'
COPIED = Plural('Se copió {count} resultado', 'Se copiaron {count} resultados')
COPIED_LEFT = ' (quedaron fuera {left} sin resultado)'
COPIED_SHOWN = ' (solo las canciones que se muestran)'
COPIED_END = '. Pégalos en una hoja de cálculo o un documento.'
JOB_SAVE = 'Guardar la lista de BPM y tonalidad'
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
TAGS_UNSURE_TIP = ('Desactivado: no se escribe el BPM o la tonalidad que la lista marca como dudosos. El dato seguro de los '
                   'dos sí se escribe.')
TAGS_REPLACE = Plural('Reemplazar el BPM o la tonalidad que ya hay, si es distinto ({count} canción)',
                      'Reemplazar el BPM o la tonalidad que ya hay, si es distinto ({count} canciones)')
TAGS_REPLACE_TIP = 'Desactivado: se queda el BPM o la tonalidad que la canción ya tiene; solo se agrega lo que falta.'
TAGS_DIFFER_NAME = 'Lo que ahora es distinto en las etiquetas'
TAGS_DIFFER = {'bpm': 'BPM {old} → {new}', 'key': 'tonalidad {old} → {new}'}
TAGS_SAME = Plural('{count} canción ya tiene exactamente esto en sus etiquetas.',
                   '{count} canciones ya tienen exactamente esto en sus etiquetas.')
TAGS_ROUNDED = 'Los archivos M4A solo guardan BPM enteros: ahí 127.5 se vuelve 128.'
TAGS_PROBLEMS = Plural('{count} canción no se puede guardar: {first}',
                       '{count} canciones no se pueden guardar. La primera: {first}')
TAGS_WHERE = ('Las copias etiquetadas van a “{folder}” y los archivos que hizo la app se actualizan en su lugar. Tus '
              'originales no cambian, a menos que elijas “Guardar en el original”.')
TAGS_SAVE = Plural('Guardar {count} canción', 'Guardar {count} canciones')
TAGS_ORIGINAL = 'Guardar en el original'
TAGS_ORIGINAL_TIP = ('Escribe en los archivos mismos, en lugar de en una copia en “Tagged”. Pregunta antes; las versiones '
                     'anteriores van a la Papelera de reciclaje (Papelera en Mac). Si una canción ya se guardó como copia, se '
                     'actualiza esa copia y su original se queda como está.')
TAGS_ORIGINAL_TITLE = '¿Cambiar tus archivos originales?'
TAGS_ORIGINAL_CONFIRM = Plural(
    'El BPM y la tonalidad se van a escribir en {count} archivo tuyo, no en una copia. La versión anterior va a la Papelera '
    'de reciclaje (Papelera en Mac), de donde la puedes recuperar.\n\n¿Cambiar este archivo?',
    'El BPM y la tonalidad se van a escribir en {count} archivos tuyos, no en copias. Las versiones anteriores van a la '
    'Papelera de reciclaje (Papelera en Mac), de donde las puedes recuperar.\n\n¿Cambiar estos {count} archivos?')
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
NUMPY_MISSING = ('BPM y tonalidad necesita el paquete numpy, que no está instalado. Abre una terminal en la carpeta '
                 'de la app y ejecuta:  python -m pip install -r requirements-lock.txt')
NOT_FOUND = 'No encontrado: {path}'
NO_AUDIO = 'Este archivo no tiene audio.'
FFMPEG_CANT_READ = 'FFmpeg no pudo leer este archivo. {detail}'
TOO_SHORT = 'Muy corto: BPM y tonalidad necesita al menos {seconds:.0f} segundos de audio.'
SILENT = 'Este archivo está en silencio.'

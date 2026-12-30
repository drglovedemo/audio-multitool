"""Spanish (Mexico) texts of the Library & Tags tool: the same names and {fields} as ``texts.py`` (glossary and style:
docs/translation.md section 5)."""
from core.language import Plural

TOOL_NAME = 'Biblioteca y etiquetas'

# ----- the sidebar tooltip -----
DESCRIPTION = ('Edita etiquetas y portadas (se guardan como copias), numera y reordena canciones, '
               'y exporta para Apple Music o Spotify.')

# ----- table: column headers and the editor's field names (by key) -----
FIELD_LABELS = {'title': 'Título', 'artist': 'Artista', 'album': 'Álbum', 'album_artist': 'Artista álbum',
                'track': 'Pista', 'disc': 'Disco', 'date': 'Año', 'genre': 'Género', 'comment': 'Comentario',
                'bpm': 'BPM', 'key': 'Tonalidad', 'explicit': 'Explícito'}
COLUMN_EXTRA = {'file': 'Archivo', 'cover': 'Portada', 'format': 'Formato', 'status': 'Estado'}
EXPLICIT_NAMES = {'Explicit': 'Explícito', 'Clean': 'Limpio'}
NONE_TEXT = '(ninguno)'
MIXED_TEXT = 'Varios valores — sin cambios'
MIXED_SHORT = 'Varios valores'
MIXED_SHORTEST = 'Varios'
NOT_APPLICABLE = 'n/d'
NOT_APPLICABLE_WMA = 'n/d (WMA)'
TRACKS_NAME = 'Canciones'

# ----- track statuses and cover labels -----
STATUS_SAVED = 'Guardado'
STATUS_SAVED_TAGGED = 'Guardado en Tagged'
STATUS_SAVED_ORIGINAL = 'Guardado en el original'
STATUS_FAILED = 'Falló'
STATUS_UNSAVED = 'Sin guardar'
COVER_REMOVED = 'Quitada'
COVER_NEW = 'Nueva'
COVER_YES = 'Sí'
COVER_YES_COUNT = 'Sí ({count})'

# ----- counts -----
TRACKS_COUNT = Plural('{count} canción', '{count} canciones')
SHOWN_COUNT = Plural('{count} de {total} canciones', '{count} de {total} canciones')
SELECTED_COUNT = Plural('{count} elegida', '{count} elegidas')       # ("seleccionadas" does not fit in a small window)
UNSAVED_COUNT = Plural('{count} sin guardar', '{count} sin guardar')
FAILED_COUNT = Plural('{count} fallida', '{count} fallidas')

# ----- toolbar -----
ADD_FILES = 'Agregar archivos…'
ADD_FOLDER = 'Agregar carpeta…'
ADD_FOLDER_TIP = 'Agrega todos los archivos de audio de la carpeta y de sus subcarpetas.'
REMOVE = 'Quitar'
REMOVE_TIP = 'Quita de la lista las canciones seleccionadas (tecla Supr). No se borra nada.'
CLEAR = 'Vaciar'
CLEAR_TIP = 'Vacía la lista. No se borra nada.'
SORT_BY_ALBUM = 'Ordenar por álbum'
SORT_BY_ALBUM_TIP = ('Artista del álbum, álbum, disco y luego número de pista (o el número al inicio del nombre '
                     'del archivo).')
REORDER = 'Reordenar'
REORDER_TIP = ('Arrastra las filas (o presiona {key}+Arriba/Abajo) para cambiar el orden. Los números de pista lo '
               'siguen: el álbum de las canciones que mueves se numera 1, 2, 3… en el orden mostrado. Los demás '
               'álbumes y carpetas no cambian.')
COLUMNS_BUTTON = 'Columnas…'
COLUMNS_TIP = ('Muestra u oculta columnas (también: clic derecho en los títulos de las columnas). Todos los '
               'campos siguen en el editor de abajo.')
EMPTY_HINT = 'Agrega archivos o una carpeta — o suéltalos en cualquier parte de esta ventana.'

# ----- finding (find.py) -----
FIND = 'Buscar en la lista'
FIND_PLACEHOLDER = 'Buscar'
FIND_TIP = ('Título, artista, álbum o nombre del archivo. Deben estar todas las palabras; no importan los acentos ni las '
            'mayúsculas.')
FIND_CLOSE = 'Cerrar la búsqueda y mostrar todas las canciones'
FIND_TO_LIST = 'Buscar: ir a las canciones encontradas'
FIND_KIND = 'Qué canciones mostrar'
FIND_KINDS = {'all': 'Todas', 'unsaved': 'Sin guardar', 'failed': 'Fallaron', 'no_cover': 'Sin portada',
              'no_artist': 'Sin artista', 'no_album': 'Sin álbum', 'same_title': 'Mismo título'}
FIND_KIND_TIPS = {'failed': 'Canciones que no se pudieron guardar la última vez.',
                  'same_title': 'Varias canciones con el mismo título: quizá la misma dos veces.'}
FIND_NOTHING = 'Ninguna canción coincide. Esc las muestra todas otra vez.'
WITH_COUNT = '{words}: {count}'
HIDDEN_UNSAVED = Plural('{count} de ellas no se ve ahora.', '{count} de ellas no se ven ahora.')

# ----- the editor -----
EDITING = Plural('Editando {count} canción', 'Editando {count} canciones')
SELECT_SONGS = 'Selecciona canciones para editar'
NOT_SAVED_YET = '· {count} sin guardar'
CHANGES_KEPT = '· los cambios se conservan hasta que guardes'
NAMES = 'Nombres'
NAMES_TIP = 'Arregla los nombres de las canciones seleccionadas (o de todas) o los de sus archivos.'
TIDY_NAMES = 'Arreglar nombres…'
TIDY_NAMES_TIP = ('Quita “(Official Video)” y cosas así de los títulos, llena las etiquetas vacías con el nombre del '
                  'archivo, busca y reemplaza palabras, completa Artista álbum y numera álbumes. Antes ves cada cambio.')
RENAME_FILES = 'Renombrar archivos…'
RENAME_FILES_TIP = 'Da a los archivos que hizo esta app un nombre según sus etiquetas. Antes ves cada nombre nuevo.'
NUMBER_TRACKS = 'Numerar pistas'
NUMBER_TRACKS_TIP = 'Las filas seleccionadas, de arriba abajo, se numeran como pista 1, 2, 3…'
REVERT = 'Descartar cambios'
REVERT_TIP = ('Descarta todos los cambios sin guardar de las canciones seleccionadas: todos los campos, la '
              'portada y Borrar metadatos. Los archivos ya guardados no cambian.')
CLEAR_META = 'Borrar metadatos…'
GENRE_PRESETS_NAME = 'Géneros comunes'
GENRE_PRESETS_TIP = 'Géneros…: elige un género común.'
EXPLICIT_TIP = 'Marca Explícito / Limpio. Apple Music la muestra en archivos M4A.'
EXPLICIT_GREYED = 'Explícito está desactivado para {formats}: Apple Music solo lee esta marca en archivos M4A.'
EXPLICIT_ONLY_M4A = 'Explícito solo cambia los archivos M4A seleccionados: Apple Music no lee esta marca en {formats}.'
EDITED_TIP = 'Editado, sin guardar todavía'
EDITED_NAME = ', editado, sin guardar'
MULTIPLE_NAME = ', varios valores'
NEXT_SONG_TIP = '{next} / {previous}: el mismo campo de la canción siguiente / anterior.'
KEY_NEXT_SONG = 'Canción siguiente, mismo campo (al editar)'
KEY_PREVIOUS_SONG = 'Canción anterior, mismo campo (al editar)'
KEY_MOVE_UP = 'Subir las canciones seleccionadas (Reordenar)'
KEY_MOVE_DOWN = 'Bajar las canciones seleccionadas (Reordenar)'
LAST_SONG = 'Es la última canción de la lista.'
FIRST_SONG = 'Es la primera canción de la lista.'
UNDO = 'Deshacer'
UNDO_TIP = 'Deshace el último cambio que aún no se guarda (escribir en un campo cuenta como un solo cambio).'
REDO = 'Rehacer'
REDO_TIP = 'Vuelve a hacer el cambio que se deshizo.'
UNDONE = Plural('Se deshizo: {what} en {count} canción.', 'Se deshizo: {what} en {count} canciones.')
REDONE = Plural('Se rehízo: {what} en {count} canción.', 'Se rehízo: {what} en {count} canciones.')
NOTHING_TO_UNDO = 'No hay nada que deshacer: todos los cambios están guardados o ya se deshicieron.'
NOTHING_TO_REDO = 'No hay nada que rehacer.'
WHAT_NUMBERS = 'Números de pista'
WHAT_ORDER = 'Orden'
WHAT_CROP = 'Recortar en cuadrado'
WHAT_TIDY = 'Arreglar nombres'
CLEAR_FIELD = 'Quitar este campo'
CLEAR_FIELD_TIP = 'Quita este campo de todas las canciones seleccionadas.'
CLEAR_FIELD_MENU = Plural('Quitar {field} de {count} canción', 'Quitar {field} de {count} canciones')
KEEP_INDIVIDUAL = 'Conservar valores individuales'
KEEP_INDIVIDUAL_TIP = 'Conservar valores individuales: devuelve a cada canción su propio valor en este campo.'

# ----- the cover beside the editor -----
COVER = 'Portada'
NO_TRACK_SELECTED = 'Ninguna canción seleccionada'
SET_COVER = 'Elegir…'
SET_COVER_TIP = ('Elige una imagen para las canciones seleccionadas (JPEG y PNG se usan tal cual; las demás se convierten '
                 'a JPEG).')
REMOVE_COVER = 'Quitar'
REMOVE_COVER_TIP = 'Quita la portada de las canciones seleccionadas.'
COVER_MORE = 'Pegar o recortar la portada'
PASTE_COVER = 'Pegar imagen'
PASTE_COVER_TIP = 'La imagen que copiaste será la portada de las canciones seleccionadas. En la lista: {keys}.'
KEY_PASTE_COVER = 'Pegar una imagen copiada como portada'
CROP_COVER = 'Recortar en cuadrado'
CROP_COVER_TIP = 'Corta los lados (o arriba y abajo) de una portada que no es cuadrada.'
READING_COVER = 'Leyendo la portada…'
COVER_REMOVED_CAPTION = 'Se quitará la portada'
COVER_NEW_CAPTION = 'Portada nueva (sin guardar)'
COVER_EMBEDDED_CAPTION = 'Portada incrustada'
NO_COVER = 'Sin portada'
COVERS_REMOVED = Plural('Se quitó la portada de {count} canción. Guarda (o exporta) para aplicarlo.',
                        'Se quitó la portada de {count} canciones. Guarda (o exporta) para aplicarlo.')
NO_COVER_TO_REMOVE = 'No hay ninguna portada que quitar.'
PREVIEW_UNAVAILABLE = 'Vista previa no disponible'
PREVIEW_UNAVAILABLE_BOX = 'Vista previa\nno disponible'
FIRST_TRACK = 'Primera canción seleccionada: {caption}'

# ----- the bottom row -----
PLAY = 'Reproducir'
PLAY_TIP = ('Reproduce las canciones seleccionadas en el Reproductor (clic derecho para Agregar a la cola). '
            'Reproduce el archivo como está guardado en el disco, sin los cambios sin guardar.')
SEND_TO_CONVERT = 'Enviar a Convertir'
SEND_TO_CONVERT_TIP = 'Abre las canciones seleccionadas (o todas) en Convertir.'
EXPORT_FOR = 'Exportar para'
EXPORT_FOR_TIP = 'Exporta las canciones seleccionadas (o todas) para Apple Music o Spotify.'
EXPORT_APPLE_TIP = ('Guarda tus cambios y luego pide un nombre de carpeta, una portada y Explícito.\n'
                    'Crea .m4a AAC de 256 kbps (los archivos AAC se copian sin recodificar) en una carpeta nueva '
                    'dentro de “Apple Export”. Usa las canciones seleccionadas (o todas).')
EXPORT_SPOTIFY_TIP = ('Guarda tus cambios y luego pide un nombre de carpeta, una portada y Explícito.\n'
                      'Crea MP3 de 320 kbps (los archivos MP3 se copian sin recodificar), con etiquetas ID3v2.3 y '
                      'una portada JPEG cuadrada, en una carpeta nueva dentro de “Spotify Export”.\n'
                      'Usa las canciones seleccionadas (o todas).')
CANCEL = 'Cancelar'
SAVE_SELECTED = 'Guardar selección'
SAVE_ALL = 'Guardar todos los cambios'
SAVE_SELECTED_SHORT = 'Selección'
SAVE_ALL_ORIGINALS = 'Guardar todo en los originales'
SAVE_ALL_ORIGINALS_SHORT = 'Todo en originales'
SAVE_ALL_ORIGINALS_TIP = ('Escribe todos los cambios en los archivos mismos, en lugar de copias en “Tagged”. Las versiones anteriores '
                          'van a la Papelera de reciclaje (Papelera en Mac). En Configuración → Archivos eliges qué hace este '
                          'botón.')
SAVE_SELECTED_TAGGED = 'Guardar selección en Tagged'
SAVE_SELECTED_TAGGED_SHORT = 'En Tagged'
SAVE_ALL_SHORT = 'Guardar todo'
SAVE_TIP = 'Los archivos guardados van a “Tagged”; tus originales nunca se modifican.'
KEEP_FOLDERS = 'Conservar carpetas en Tagged'
KEEP_FOLDERS_TIP = ('Las copias guardadas en Tagged conservan la carpeta que agregaste y las que tiene dentro, así los '
                    'álbumes no se mezclan. Desactivado: todas van directo a Tagged. Las canciones ya guardadas se quedan '
                    'donde están.')
SAVE_ORIGINAL = 'Guardar en el original'
SAVE_ORIGINAL_SHORT = 'En el original'
SAVE_ORIGINAL_TIP = ('Escribe los cambios de las canciones seleccionadas en los archivos mismos, en lugar de una copia en '
                     '“Tagged”. Las versiones anteriores van a la Papelera de reciclaje (Papelera en Mac). '
                     'Si una canción ya se guardó como copia, se actualiza esa copia y su original se queda como está.')

# ----- the list's right-click menu -----
MENU_PLAY = 'Reproducir'
MENU_QUEUE = 'Agregar a la cola'
MENU_REVEAL = 'Mostrar en {manager}'
MENU_REMOVE = 'Quitar de la lista'
MADE_FROM = 'Hecho a partir de: {path}'
SELECT_FOR_DETAILS = 'Elige primero una canción.'

# ----- adding files -----
ADD_AUDIO_FILES = 'Agregar archivos de audio'
ADD_FOLDER_TITLE = 'Agregar todos los archivos de audio de esta carpeta (y sus subcarpetas)'
AUDIO_FILES = 'Archivos de audio'
ALL_FILES = 'Todos los archivos'
JOB_READ = Plural('Leer {count} elemento', 'Leer {count} elementos')
READING_OF = 'Leyendo {number} de {total}'
READ_DONE = Plural('Se leyó {count} canción', 'Se leyeron {count} canciones')
READ_DONE_SKIPPED = Plural('Se leyó {count} canción; archivos omitidos: {skipped}',
                           'Se leyeron {count} canciones; archivos omitidos: {skipped}')
READING_TAGS = 'Leyendo etiquetas…'
SKIP_NOT_FOUND = '{name} (no se encontró)'
SKIP_UNSUPPORTED = '{name} (tipo no compatible)'
SKIP_REASON = '{name} ({reason})'

# ----- removing, clearing, ordering -----
REMOVE_TITLE = 'Quitar de la lista'
REMOVE_CONFIRM = Plural('{count} canción que vas a quitar tiene cambios sin guardar. ¿Quitarla de todos modos? No se borran '
                        'archivos del disco.',
                        '{count} canciones que vas a quitar tienen cambios sin guardar. ¿Quitarlas de todos modos? No se '
                        'borran archivos del disco.')
CLEAR_TITLE = 'Vaciar la lista'
CLEAR_CONFIRM = ('Algunas canciones tienen cambios de etiquetas o portadas sin guardar. ¿Guardarlos antes de vaciar la '
                 'lista? No se borran archivos del disco.')
CLEAR_ANYWAY = 'Vaciar sin guardar'
CLEARED = 'Se vació la lista. No se borró ningún archivo.'
REORDER_ON = ('Modo reordenar: arrastra las filas seleccionadas, o presiona {key}+Arriba/Abajo. '
              'Las canciones se mueven dentro de su carpeta. Los números de pista las siguen.')
REORDER_OFF = 'Modo reordenar desactivado.'
MOVED = Plural('Se movió {count} canción.', 'Se movieron {count} canciones.')
NUMBERS_CHANGED = Plural('Cambió {count} número de pista. Guarda para escribirlo.',
                         'Cambiaron {count} números de pista. Guarda para escribirlos.')
NUMBERS_SAME = 'No cambió ningún número de pista.'
CANNOT_MOVE = ('Las canciones solo se pueden mover dentro de su propia carpeta (o entre las que se agregaron '
               'una por una).')

# ----- editing -----
BAD_NUMBER = '{field} debe verse como 3 o 3/12. Así no se puede guardar.'
NUMBER_TOO_LARGE = '{field} puede ser {most} como máximo en este tipo de archivo.'
BAD_GENRE = ('Escribe el género con palabras: los reproductores leen “{value}” como el código de otro género, así que no '
             'se puede guardar.')
BAD_YEAR = '{field} debe verse como 2024 o 2024-05-31. Así no se puede guardar.'
FIELD_REMOVED = Plural('{field}: se quitará de {count} canción cuando guardes.',
                       '{field}: se quitará de {count} canciones cuando guardes.')
NUMBERED = Plural('Se numeró {count} canción. Guarda para escribir el número.',
                  'Se numeraron {count} canciones. Guarda para escribir los números.')
CLEAR_META_TITLE = 'Borrar metadatos'
_CLEAR_META_REST = ('\n\nSe quitan los títulos, los artistas, las marcas de Explícito, las portadas y todas las demás '
                    'etiquetas. El audio se conserva.\n\nNo se escribe nada hasta que guardes. “Guardar selección” y “Guardar '
                    'todos los cambios” escriben una copia; “Guardar en el original” y “Guardar todo en los originales” cambian el '
                    'original, y su versión anterior '
                    'va a la Papelera de reciclaje (Papelera en Mac).')
CLEAR_META_CONFIRM = Plural('¿Borrar TODOS los metadatos de {count} canción seleccionada?' + _CLEAR_META_REST,
                            '¿Borrar TODOS los metadatos de {count} canciones seleccionadas?' + _CLEAR_META_REST)
CLEAR_META_QUEUED = Plural('Se borrarán todos los metadatos de {count} canción cuando guardes.',
                           'Se borrarán todos los metadatos de {count} canciones cuando guardes.')
CHOOSE_COVER_ART = 'Elegir portada'
COVER_ART_TITLE = 'Portada'
SELECT_FOR_COVER = 'Primero selecciona las canciones que llevarán la imagen.'
NO_PICTURE_COPIED = 'No hay ninguna imagen para pegar. Copia una primero.'
NO_PICTURE_DROPPED = 'No se pudo usar esa imagen. Guárdala como archivo y suelta aquí el archivo.'
PICTURE_UNREADABLE = 'No se pudo leer la imagen: {reason}'
JOB_CROP = Plural('Recortar la portada de {count} canción', 'Recortar las portadas de {count} canciones')
CROPPED = Plural('Se recortó la portada de {count} canción. Guarda (o exporta) para usarla.',
                 'Se recortaron las portadas de {count} canciones. Guarda (o exporta) para usarlas.')
NOTHING_TO_CROP = 'Nada que recortar: ninguna canción seleccionada tiene una portada que no sea cuadrada.'
JOB_COVER = 'Preparar una portada'
PREPARING_COVER = 'Preparando la portada…'
COVER_NOT_CHANGED = 'La portada no cambió.'
LARGE_COVER_TITLE = 'Imagen grande'
LARGE_COVER = Plural('Esta imagen pesa {size} ({width} × {height} píxeles) y se guarda dentro de la canción.\n\n¿Hacerla '
                     'más pequeña antes (máximo {side} × {side}, sigue nítida en cualquier pantalla)?',
                     'Esta imagen pesa {size} ({width} × {height} píxeles) y se guarda dentro de cada una de las {count} '
                     'canciones.\n\n¿Hacerla más pequeña antes (máximo {side} × {side}, sigue nítida en cualquier '
                     'pantalla)?')
MAKE_SMALLER = 'Hacerla más pequeña'
USE_AS_IT_IS = 'Usarla tal cual'
COVER_QUEUED = Plural('Portada nueva para {count} canción. Guarda (o exporta) para usarla.',
                      'Portada nueva para {count} canciones. Guarda (o exporta) para usarla.')

# ----- saving -----
NOTHING_TO_SAVE = 'No hay nada que guardar.'
JOB_SAVE = Plural('Guardar {count} archivo', 'Guardar {count} archivos')
SAVE_PROGRESS = 'Guardados {done} de {total}: {name}'
SAVE_DONE = 'Guardados: {count}'
SAVE_DONE_FAILED = 'Guardados: {count}, con error: {failed}'
SAVING = Plural('Guardando {count} archivo…', 'Guardando {count} archivos…')
SAVE_STOPPED = Plural('Se canceló el guardado o falló después de {count} archivo; los archivos que aún no se '
                      'guardaron conservan sus cambios.',
                      'Se canceló el guardado o falló después de {count} archivos; los archivos que aún no se '
                      'guardaron conservan sus cambios.')
SAVE_RESULT = Plural(
    'Guardados en “{folder}”: {done} de {count} (o se actualizó el archivo de la app). Con error: {failed}.',
    'Guardados en “{folder}”: {done} de {count} (o se actualizaron los archivos de la app). Con error: {failed}.')
EXPORT_SAVE_FAILED_TITLE = 'Algunos cambios no se guardaron'
EXPORT_SAVE_FAILED = 'No se guardó, así que no se exportará:\n\n{errors}\n\n¿Exportar lo demás?'
SAVE_ERRORS_TITLE = 'Errores al guardar'
SAVE_ERRORS = 'No se guardó:\n\n{errors}'
SAVE_ORIGINAL_TITLE = '¿Cambiar tus archivos originales?'
SAVE_ORIGINAL_CONFIRM = Plural(
    'Los cambios se escribirán en tu propio archivo, no en una copia. La versión anterior va a la Papelera '
    'de reciclaje (Papelera en Mac), así que puedes recuperarla desde ahí.\n\n¿Cambiar este archivo?',
    'Los cambios se escribirán en {count} de tus propios archivos, no en copias. Las versiones anteriores van a la '
    'Papelera de reciclaje (Papelera en Mac), así que puedes recuperarlas desde ahí.\n\n¿Cambiar estos {count} archivos?')
SAVE_ORIGINAL_OWN_TITLE = '¿Actualizar archivos que hizo la app?'
SAVE_ORIGINAL_OWN = Plural(
    '{count} canción seleccionada es un archivo que hizo la app, como una copia en “{folder}”. Los cambios se escriben en '
    'ese archivo; si salió de un original tuyo, el original se queda como está.',
    '{count} canciones seleccionadas son archivos que hizo la app, como las copias en “{folder}”. Los cambios se escriben '
    'en esos archivos; si salieron de originales tuyos, los originales se quedan como están.')
SAVE_ORIGINAL_OWN_CONFIRM = Plural(
    ' La versión anterior va a la Papelera de reciclaje (Papelera en Mac).\n\n¿Actualizar este archivo?',
    ' Las versiones anteriores van a la Papelera de reciclaje (Papelera en Mac).\n\n¿Actualizar estos {count} archivos?')
SAVE_ORIGINAL_SONGS = Plural('Canciones guardadas: {done} de {count}. Con error: {failed}.',
                             'Canciones guardadas: {done} de {count}. Con error: {failed}.')
SAVE_ORIGINAL_OWN_SAVED = Plural(
    ' {count} se guardó en el archivo que hizo la app (como una copia en “{folder}”), no en un original.',
    ' {count} se guardaron en los archivos que hizo la app (como las copias en “{folder}”), no en originales.')
SAVE_ORIGINAL_NEVER = 'No volver a preguntar (se reactiva en Configuración → Archivos)'
SAVE_ORIGINAL_NOTHING = 'Selecciona las canciones con cambios para guardarlos en sus archivos originales.'
SAVE_ORIGINAL_RESULT = Plural('Originales guardados: {done} de {count}. Con error: {failed}.',
                              'Originales guardados: {done} de {count}. Con error: {failed}.')
SAVE_ORIGINAL_IN_BIN = Plural(' {count} versión anterior está en la Papelera de reciclaje.',
                              ' {count} versiones anteriores están en la Papelera de reciclaje.')
SAVE_ORIGINAL_STOPPED = Plural('Se canceló o falló el guardado después de {count} archivo: ese original se cambió (su '
                               'versión anterior está en la Papelera de reciclaje); los demás conservan sus cambios.',
                               'Se canceló o falló el guardado después de {count} archivos: esos originales se '
                               'cambiaron (sus versiones anteriores están en la Papelera de reciclaje); los demás '
                               'conservan sus cambios.')
SAVE_ORIGINAL_KEPT = Plural(' {count} versión anterior no pudo ir a la Papelera de reciclaje y se guarda en “{folder}” '
                            'en la carpeta de salida.',
                            ' {count} versiones anteriores no pudieron ir a la Papelera de reciclaje y se guardan en '
                            '“{folder}” en la carpeta de salida.')

# ----- exporting (the page's side of it) -----
ADD_FILES_FIRST = 'Primero agrega algunos archivos.'
EXPORT_CANCELLED_EDITS = Plural('Se canceló la exportación para {target}. No se guardó nada; tu {count} cambio '
                                'sin guardar sigue aquí.',
                                'Se canceló la exportación para {target}. No se guardó nada; tus {count} cambios '
                                'sin guardar siguen aquí.')
EXPORT_CANCELLED = 'Se canceló la exportación para {target}. No se guardó nada.'
EXPORT_STOPPED = 'Se detuvo la exportación para {target}: ninguno de los archivos marcados se pudo guardar.'
EXPORT_JOB = 'Exportación para {target}: {name} ({count})'
EXPORT_PROGRESS = '{number} de {total}: {name}'
EXPORT_DONE = 'Exportados: {count}'
EXPORT_DONE_FAILED = 'Exportados: {count}, con error: {failed}'
EXPORTING = Plural('Exportando {count} archivo para {target} a “{name}”…',
                   'Exportando {count} archivos para {target} a “{name}”…')
EXPORT_CANCELLED_EARLY = 'Se canceló la exportación para {target} antes de terminar algún archivo.'
EXPORT_FAILED = 'Falló la exportación para {target}: {reason}'
EXPORT_CANCELLED_RESULT = ('Se canceló la exportación para {target}. Exportados a “{where}”: {done}, con error: {failed}, '
                           'sin exportar: {left}. Informe: {report}')
EXPORT_RESULT = '{target}: exportados a “{where}”: {done}, con error: {failed}. Informe: {report}'
BOX_TITLE = 'Exportación para {target}'
BOX_TITLE_CANCELLED = 'Exportación para {target} cancelada'
BOX_CANCELLED = Plural('Cancelada. {count} archivo se terminó y se conserva en “{where}”; {left} sin exportar.',
                       'Cancelada. {count} archivos se terminaron y se conservan en “{where}”; {left} sin exportar.')
BOX_DONE = Plural('Se exportó {count} archivo a “{where}”.', 'Se exportaron {count} archivos a “{where}”.')
BOX_FAILED = 'Con error ({count}):'
BOX_SPOTIFY_EXPLICIT = ('Se escribió la etiqueta Explícito, pero Spotify no muestra la insignia E en archivos '
                        'locales.')
OPEN_EXPORT_FOLDER = 'Abrir carpeta de la exportación'
OPEN_REPORT = 'Abrir informe'

# ----- Play, Send to Convert, closing -----
SELECT_TO_PLAY = 'Primero selecciona las canciones que quieres reproducir.'
PLAY_UNSAVED = Plural('Se reproduce el archivo guardado; no incluye {count} cambio sin guardar.',
                      'Se reproduce el archivo guardado; no incluye {count} cambios sin guardar.')
UNSAVED_EDITS_TITLE = 'Cambios sin guardar'
UNSAVED_TO_SEND = Plural('{count} de las canciones por enviar tiene cambios sin guardar. {tool} lee los archivos del '
                         'disco: guarda antes los cambios si quieres que se incluyan.',
                         '{count} de las canciones por enviar tienen cambios sin guardar. {tool} lee los archivos del '
                         'disco: guarda antes los cambios si quieres que se incluyan.')
SAVE_AND_SEND = 'Guardar cambios y enviar'
SEND_SAVED = 'Enviar archivos guardados'
EDITS_NOT_SENT = Plural('No incluye {count} cambio sin guardar.', 'No incluye {count} cambios sin guardar.')
UNSAVED_CHANGES_TITLE = 'Cambios sin guardar'
CLOSE_CONFIRM = Plural('{count} canción de Biblioteca y etiquetas tiene cambios sin guardar. ¿Guardarlos antes de '
                       'cerrar?\n\nAl guardar se crea una copia etiquetada en la carpeta Tagged; tu archivo se queda como '
                       'está.',
                       '{count} canciones de Biblioteca y etiquetas tienen cambios sin guardar. ¿Guardarlos antes de '
                       'cerrar?\n\nAl guardar se crean copias etiquetadas en la carpeta Tagged; tus archivos se quedan '
                       'como están.')
_CLOSE_ORIGINALS = (' cambios sin guardar. ¿Guardarlos antes de cerrar?\n\nAl guardar se escriben en tus propios archivos, no en '
                    'copias. Las versiones anteriores van a la Papelera de reciclaje (Papelera en Mac).')
CLOSE_CONFIRM_ORIGINALS = Plural('{count} canción de Biblioteca y etiquetas tiene' + _CLOSE_ORIGINALS,
                                 '{count} canciones de Biblioteca y etiquetas tienen' + _CLOSE_ORIGINALS)
CLOSE_ANYWAY = 'Cerrar sin guardar'
LEFT_BEHIND = Plural('{count} canción tenía cambios sin guardar cuando la app se cerró de forma inesperada.',
                     '{count} canciones tenían cambios sin guardar cuando la app se cerró de forma inesperada.')
LEFT_BEHIND_COVERS = 'Las portadas nuevas no se conservaron.'
BRING_BACK = 'Recuperarlos'
BRING_BACK_TIP = 'Agrega de nuevo estas canciones a la lista con sus cambios, todavía sin guardar.'
FORGET_EDITS = 'Olvidarlos'
FORGET_EDITS_TIP = 'Descarta estos cambios. Las canciones se quedan como están.'
FORGET_EDITS_TITLE = 'Olvidar los cambios sin guardar'
FORGET_EDITS_CONFIRM = Plural('¿Olvidar los cambios de {count} canción? Después no se podrán recuperar. El archivo del '
                              'disco se queda como está.',
                              '¿Olvidar los cambios de {count} canciones? Después no se podrán recuperar. Los archivos '
                              'del disco se quedan como están.')
JOB_BRING_BACK = 'Recuperar cambios sin guardar'
WHAT_BROUGHT_BACK = 'Cambios recuperados'
BROUGHT_BACK = Plural('Se recuperaron los cambios de {count} canción. Todavía no están guardados.',
                      'Se recuperaron los cambios de {count} canciones. Todavía no están guardados.')
OLDER_EDITS = Plural('{count} canción tenía cambios de dos cierres inesperados: volvieron los más nuevos y los anteriores siguen '
                     'aquí hasta que los olvides.',
                     '{count} canciones tenían cambios de dos cierres inesperados: volvieron los más nuevos y los anteriores '
                     'siguen aquí hasta que los olvides.')
NOT_BROUGHT_BACK = Plural('{count} canción quedó fuera: sus etiquetas cambiaron después. Sus cambios siguen aquí hasta que los olvides.',
                          '{count} canciones quedaron fuera: sus etiquetas cambiaron después. Sus cambios siguen aquí hasta que los olvides.')
SAVED_ALREADY = Plural('{count} canción ya estaba guardada con sus cambios.',
                       '{count} canciones ya estaban guardadas con sus cambios.')
NOT_REACHED = Plural('{count} canción no se puede leer ahora. ¿Está conectada su unidad? Sus cambios siguen aquí: inténtalo más tarde.',
                     '{count} canciones no se pueden leer ahora. ¿Está conectada su unidad? Sus cambios siguen aquí: inténtalo más tarde.')
EDITS_NOT_READ = 'Biblioteca: el archivo de recuperación está en uso, así que se leerá de nuevo en un momento: {reason}'
EDITS_NOT_KEPT = 'Biblioteca: no se pudieron escribir los cambios sin guardar en el archivo de recuperación: {reason}'

# ----- the Tidy names… window (tidy_ui.py) -----
TIDY_WINDOW_TITLE = 'Arreglar nombres'
TIDY_SWITCHES = {'extras': 'Quitar lo que sobra', 'split': 'Separar “Artista - Título”',
                 'fill': 'Llenar etiquetas vacías con el nombre del archivo', 'capitals': 'Corregir mayúsculas',
                 'album_artist': 'Artista en Artista álbum vacío', 'number': 'Numerar cada álbum',
                 'totals': 'Con totales (3/12)'}
TIDY_SWITCH_TIPS = {
    'extras': ('Se quitan “(Official Video)”, “[HD]”, “(Lyrics)”, “VEVO” y los espacios dobles. Live, remix, remaster y '
               'feat. se quedan.'),
    'split': 'Cuando el título dice “Artista - Título”, cada parte va a su propio campo.',
    'fill': ('Las canciones sin título, artista o número de pista reciben lo que dice el nombre de su archivo. Las etiquetas '
             'que ya dicen algo se quedan.'),
    'capitals': 'Los NOMBRES EN MAYÚSCULAS y los nombres en minúsculas quedan Escritos Así.',
    'album_artist': ('Las canciones sin Artista álbum reciben ahí su Artista. No lo uses con un recopilatorio: cada canción '
                     'parecería de otro álbum.'),
    'number': ('Las canciones de cada álbum y disco se numeran como pista 1, 2, 3… en el orden de la lista. Las canciones sin '
               'álbum conservan su número.'),
    'totals': 'También escribe cuántas canciones del álbum o disco hay en esta ventana: 3/12.'}
TIDY_NUMBER_FINDING = 'No se puede mientras Buscar oculta canciones: quedarían fuera de la cuenta.'
FIND_WORDS = 'Buscar'
REPLACE_WORDS = 'Reemplazar con'
REPLACE_WHERE = 'Dónde buscar y reemplazar'
TITLE_AND_ARTIST = 'Título y artista'
TIDY_LIST_NAME = 'Canciones que cambiarían'
TIDY_COLUMNS = ('Título actual', 'Título nuevo', 'Artista actual', 'Artista nuevo', 'Además')
NO_TITLE = 'sin título: {name}'
TIDY_NOTHING = 'Con estas opciones no hay nada que arreglar.'
TIDY_COUNT = Plural('Cambiaría {count} de {total} canciones.', 'Cambiarían {count} de {total} canciones.')
TIDY_GUESSES = Plural('{count} es una suposición y empieza sin marcar.', '{count} son suposiciones y empiezan sin marcar.')
TIDY_GUESS = 'Es una suposición: la etiqueta Artista dice “{artist}”. Marca la canción si el título es correcto.'
TIDY_NOTE = 'Solo cambian las etiquetas de la lista. No se escribe nada en ningún archivo hasta que guardes.'
TIDY_APPLY = Plural('Cambiar {count} canción', 'Cambiar {count} canciones')
TIDY_NONE_TICKED = 'Ninguna canción marcada'
TIDIED = Plural('Se arregló {count} canción. Guarda para escribir los cambios.',
                'Se arreglaron {count} canciones. Guarda para escribir los cambios.')

# ----- the Rename files… window (rename_ui.py) and names from tags in exports -----
RENAME_WINDOW_TITLE = 'Renombrar archivos'
NAME_PATTERN = 'Nombre del archivo'
NAME_PATTERNS = {'artist_title': 'Artista - Título', 'track_title': '01 - Título',
                 'track_artist_title': '01 - Artista - Título'}
RENAME_LOOKING = 'Revisando los archivos…'
RENAME_NO_LOOK = 'No se pudieron revisar los archivos: {reason}'
RENAME_LIST_NAME = 'Archivos y sus nombres nuevos'
RENAME_COLUMNS = ('Archivo actual', 'Nombre nuevo')
RENAME_COUNT = Plural('{count} de {total} archivos recibe un nombre nuevo.',
                      '{count} de {total} archivos reciben un nombre nuevo.')
RENAME_NOTE = ('Solo se renombran los archivos que hizo esta app; los tuyos nunca cambian. Las listas guardadas y la del '
               'Reproductor siguen buscando los nombres anteriores.')
RENAME_APPLY = Plural('Renombrar {count} archivo', 'Renombrar {count} archivos')
RENAME_NONE = 'Nada que renombrar'
STAYS_ORIGINAL = 'Se queda: no lo hizo esta app. Guarda una copia primero.'
STAYS_BACKUP = 'Se queda: es una copia de seguridad de un original tuyo.'
STAYS_GONE = 'Se queda: el archivo ya no está ahí.'
STAYS_UNSAVED = 'Se queda: guarda primero sus cambios.'
STAYS_MISSING = 'Se queda: le falta {fields}.'
STAYS_NAMED = 'Ya tiene este nombre.'
STAYS_CHANGED = 'se queda como está: otro programa lo cambió después de que lo hizo esta app.'
STAYS_IN_USE = 'se queda como está: otro programa lo está usando.'
RENAME_FAILED = 'No se pudo renombrar {name}: {reason}'
JOB_RENAME = Plural('Renombrar {count} archivo', 'Renombrar {count} archivos')
RENAMING = Plural('Renombrando {count} archivo…', 'Renombrando {count} archivos…')
RENAME_PROGRESS = 'Renombrados {done} de {total}: {name}'
RENAMED = Plural('Se renombró {count} archivo.', 'Se renombraron {count} archivos.')
RENAME_LEFT = Plural('Se detuvo: {count} archivo conserva su nombre.', 'Se detuvo: {count} archivos conservan su nombre.')
RENAME_BOTH = Plural('{count} sigue también con su nombre anterior: otro programa lo tiene abierto.',
                     '{count} siguen también con su nombre anterior: otro programa los tiene abiertos.')
RENAME_NOT = Plural('No se pudo renombrar {count} archivo.', 'No se pudieron renombrar {count} archivos.')
SQUARE_COVERS = 'Recortar las portadas en cuadrado'
SQUARE_COVERS_TIP = 'Las imágenes anchas, como las de los videos, se recortan al cuadrado del centro. Solo en los archivos exportados.'
NAME_FROM_TAGS = 'Nombrar los archivos según sus etiquetas'
NAME_FROM_TAGS_TIP = 'Una canción sin las etiquetas necesarias conserva el nombre de su archivo.'

# ----- the Export for Apple Music / Spotify window -----
EXPORT_WINDOW_TITLE = 'Exportar para {target}'
NAME_HEADING = 'Nombre del álbum o de la carpeta'
NAME_PLACEHOLDER = 'Nombre de la carpeta nueva para esta exportación'
TRACKS_HEADING = 'Canciones'
TRACKS_SELECTED = Plural('Seleccionadas: {count} de {total}', 'Seleccionadas: {count} de {total}')
SELECT_ALL = 'Marcar todas'
SELECT_ALL_NAME = 'Marcar todas las canciones para exportar'
SELECT_NONE = 'Desmarcar todas'
SELECT_NONE_NAME = 'Desmarcar todas las canciones para exportar'
TRACKS_TO_EXPORT_NAME = 'Canciones para exportar'
TRACKS_TO_EXPORT_TIP = ('Se exportan las canciones marcadas, en este orden (cambia el orden en la lista de '
                        'atrás).')
COVER_OPTIONAL = 'Portada (opcional)'
MARK_EXPLICIT = 'Marcar como explícito'
CHECKING_FILES = 'Revisando los archivos…'
PREVIEW_NAME = 'Qué hará la exportación'
FORMAT_LINE = 'Formato: {format}'
EXPORT_BUTTON = 'Exportar para {target}'
SAVE_AND_EXPORT = 'Guardar cambios y exportar'
SAVED_IN = 'Se guardará en una carpeta nueva: {path}'
SAVED_IN_EXISTS = '  (“{name}” ya existe)'
EVERY_EXPORT = 'Cada exportación tiene su propia carpeta nueva en {path}'
NO_ALBUM_TAG = Plural('{count} canción no tiene etiqueta de álbum: recibe este nombre como álbum.',
                      '{count} canciones no tienen etiqueta de álbum: reciben este nombre como álbum.')
_TICKED_REST = ('(en “{folder}”, o en la copia propia de la app) al exportar; las canciones sin marcar no se '
                'guardan. Cancelar no guarda nada.')
TICKED_UNSAVED = Plural('{count} canción marcada tiene cambios sin guardar. Se guarda ' + _TICKED_REST,
                        '{count} canciones marcadas tienen cambios sin guardar. Se guardan ' + _TICKED_REST)
_TICKED_ORIGINALS = ('en tu propio archivo, no en una copia, al exportar; las canciones sin marcar no se guardan. Cancelar no '
                     'guarda nada.')
TICKED_UNSAVED_ORIGINALS = Plural('{count} canción marcada tiene cambios sin guardar. Se guarda ' + _TICKED_ORIGINALS,
                                  '{count} canciones marcadas tienen cambios sin guardar. Cada una se guarda ' + _TICKED_ORIGINALS)
FORMATS = {
    'apple': 'AAC de 256 kbps .m4a (los archivos AAC se copian sin recodificar)',
    'spotify': 'MP3 de 320 kbps, etiquetas ID3v2.3, una portada cuadrada (los archivos MP3 se copian sin '
               'recodificar)',
}
FORMATS_SHORT = {'apple': 'AAC de 256 kbps (.m4a)', 'spotify': 'MP3 de 320 kbps'}
TYPE_A_NAME = 'Escribe un nombre de carpeta para exportar.'
TICK_A_SONG = 'Marca al menos una canción para exportar.'
EXPLICIT_NOTES = {'apple': 'Explícito: sin marcar, cada canción conserva el suyo. Apple Music muestra la insignia E.',
                  'spotify': 'Explícito: sin marcar, cada canción conserva el suyo. Spotify no muestra la insignia E en '
                             'archivos locales.'}
COVER_NOTES = {
    'apple': 'Se incrusta en cada canción exportada. Sin portada, cada canción conserva la suya.',
    'spotify': 'Se incrusta en cada canción exportada, recortada a un cuadrado central de máximo 1000 px. '
               'Sin portada, cada canción conserva la suya.',
}
EXPLICIT_TIPS = {
    'apple': 'Sin marcar: cada canción conserva su propio ajuste de Explícito. Apple Music muestra la insignia E.',
    'spotify': 'Sin marcar: cada canción conserva su propio ajuste de Explícito. La etiqueta se escribe para otros '
               'reproductores, pero Spotify nunca muestra la insignia E en archivos locales.',
}

# ----- the export preview -----
PREVIEW_ALL_COPIED = Plural('Todo ya es {kind} ({count}): se copia tal cual y conserva su calidad actual (los '
                            '{bitrate} kbps no se aplican).',
                            'Todo ya es {kind} ({count}): se copia tal cual y conserva su calidad actual (los '
                            '{bitrate} kbps no se aplican).')
PREVIEW_SOME_COPIED = Plural('{copied} de {total} ya son {kind}: se copian tal cual y conservan su calidad '
                             'actual. El resto ({count}) pasa a {kind} de {bitrate} kbps.',
                             '{copied} de {total} ya son {kind}: se copian tal cual y conservan su calidad '
                             'actual. El resto ({count}) pasa a {kind} de {bitrate} kbps.')
PREVIEW_NOT_CARRIED = 'No se conservan (no tienen lugar en la exportación): {listed}.'
PREVIEW_SONGS = Plural('{name} ({count} canción)', '{name} ({count} canciones)')

# ----- messages logic.py raises -----
COVER_UNREADABLE = 'No se pudo leer la imagen de la portada.'
NO_AUDIO_STREAM = '{name}: no se encontró ninguna pista de audio.'
WRONG_CODEC = '{name}: la salida es {found}, no {expected}.'
LENGTH_CHANGED = ('{name}: la duración decodificada cambió ({before:.3f} s → '
                  '{after:.3f} s), así que se descartó la exportación.')
WRONG_COVER_COUNT = '{name}: portadas esperadas: {expected}, encontradas: {found}.'
NOT_ID3V23 = '{name}: las etiquetas no se escribieron como ID3v2.3.'
NAME_THE_FOLDER = 'Ponle un nombre a la carpeta de la exportación.'

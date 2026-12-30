"""Spanish (Mexico) texts of ``core/texts.py``: same names, same {fields}. Informal "tú"; glossary in
docs/translation.md.
"""
from core.language import Plural

# ----- core.errors -----
CANCELLED = 'Cancelado'
DISK_FULL = 'La unidad está llena, así que no se pudo escribir “{name}”. Libera espacio e inténtalo de nuevo.'
ACCESS = ('La app no tuvo permiso para abrir “{name}”. Revisa que el archivo o la carpeta no estén protegidos, o elige '
          'otra carpeta de salida en Configuración.')
IN_USE = '“{name}” está abierto en otro programa. Ciérralo ahí e inténtalo de nuevo.'
TOO_LONG = ('El nombre o la ruta de la carpeta de “{name}” es demasiado largo. Usa un nombre de archivo más corto o una '
            'carpeta de salida más cerca de la raíz de la unidad.')
READ_ONLY = ('La unidad es de solo lectura, así que no se pudo escribir “{name}”. Elige otra carpeta de salida en '
             'Configuración.')
FILE_GONE = ('No se encontró “{name}”. Si está en una unidad externa o de red, revisa que esté conectada e inténtalo de '
             'nuevo.')
CONNECTION_LOST = ('Se perdió la conexión mientras se trabajaba con “{name}”. Revisa la red o la unidad e inténtalo de '
                   'nuevo.')
DRIVE_ERROR = ('La unidad reportó un error al trabajar con “{name}”. Revisa su cable y la unidad misma, e inténtalo de '
               'nuevo.')
BAD_NAME = ('El sistema no acepta el nombre “{name}”. Puede que sea demasiado largo o que tenga un carácter que ahí no se '
            'permite: cambia el nombre del archivo o de la carpeta e inténtalo de nuevo.')
UNKNOWN_FILE_PROBLEM = 'Algo salió mal con “{name}”: {reason}'
A_FILE = 'un archivo'
A_TEMPORARY_FILE = 'un archivo temporal en {folder}'

# ----- core.safety: cambiar los archivos originales -----
ORIGINAL_GONE = '“{name}” ya no está ahí, así que no se cambió nada.'
ORIGINAL_CHANGED = ('Otro programa cambió “{name}” después de cargarlo, así que no se cambió. Vuelve a cargarlo e '
                    'inténtalo otra vez.')
ORIGINAL_READ_ONLY = ('“{name}” o su carpeta es de solo lectura (o está bloqueado), así que no se cambió. Usa el Guardar '
                      'normal, que hace una copia.')
NOT_TRASHED = ('La versión anterior de “{name}” no se pudo mover a la Papelera de reciclaje, así que el archivo no se '
               'cambió. Puede que esté abierto en otro programa, como el Reproductor.')
SWAP_FAILED = 'No se pudo reemplazar “{name}”, así que se volvió a poner la versión anterior ({reason}).'
OLD_VERSION_AT = ('No se pudo volver a poner “{name}”. Su versión anterior está a salvo en {where}.')
TAKEN_MEANWHILE = ('Otro programa puso un archivo nuevo en “{name}” mientras se reemplazaba, así que ese archivo no se tocó '
                   'y tu cambio no se guardó ahí. La versión anterior está a salvo en {where}.')

# ----- core.proc -----
PATH_GONE = '{name}: la ruta indicada en Configuración no existe: {path}'
NOT_FOUND = ('No se encontró {name}. Instálalo en Configuración → Programas, o indica ahí su ruta completa.')
CANNOT_START = 'No se puede iniciar {program}: {reason}'
NOT_A_PROGRAM = 'el archivo está dañado o no es un programa. Vuelve a instalarlo.'
TOO_SLOW = '{program} tardó más de {seconds} s y se detuvo.'
FAILED = '{program} falló (código de salida {code}): {output}'

# ----- core.programs -----
AGE_TODAY = 'de hoy'
AGE_DAYS = Plural('de hace {count} día', 'de hace {count} días')
AGE_WEEKS = Plural('de hace {count} semana', 'de hace {count} semanas')
AGE_MONTHS = Plural('de hace {count} mes', 'de hace {count} meses')
AGE_YEARS = Plural('de hace {count} año', 'de hace {count} años')

# ----- core.widgets -----
STEP_LESS = 'Menos'
STEP_MORE = 'Más'
MORE_BUTTONS = 'Más acciones'
SHORTCUT = 'Atajo: {keys}'
OPEN = 'Abierto'
CLOSED = 'Cerrado'
OPENS_MENU = 'Abre un menú'
NOT_FOUND_TITLE = 'No encontrado'
MISSING_FOLDER = 'La carpeta “{name}”'
MISSING_FILE = '“{name}”'
MISSING = '{what} se movió o se borró, así que no se puede mostrar en {manager}.'
FOLDER_STILL_THERE = 'La carpeta donde estaba sigue ahí: {folder}'
FOLDER_GONE_TOO = 'La carpeta donde estaba tampoco existe ya: {folder}'
OPEN_CONTAINING_FOLDER = 'Abrir la carpeta'
EXPLORER = 'el Explorador de archivos'
FINDER = 'Finder'

# ----- core.details -----
DETAILS = 'Detalles'
COPY_DETAILS = 'Copiar detalles'
COPY_DETAILS_TIP = 'Copia todo lo que se muestra aquí, para pegarlo en otro lugar.'
COPIED = 'Copiado'
COPIED_NAME = 'Detalles copiados'
CLOSE = 'Cerrar'
DETAILS_KEY = 'Detalles de la fila seleccionada'
DETAILS_MENU = 'Detalles…'
JOB_LOG_HEADING = 'Lo que este trabajo escribió en el registro:'

# ----- core.album_form -----
NO_COVER = 'Sin portada'
CHOOSE_COVER = 'Elegir portada…'
REMOVE_COVER = 'Quitar'
NO_COVER_NAME = '{title}: no hay portada elegida'
CHOOSE_COVER_NAME = 'Elegir una imagen de portada: {title}'
REMOVE_COVER_NAME = 'Quitar la portada elegida: {title}'
CHOOSE_COVER_TITLE = 'Elegir la portada'
IMAGES_FILTER = 'Imágenes (*.jpg *.jpeg *.png *.webp *.bmp *.gif);;Todos los archivos (*.*)'
COVER_UNREADABLE = 'No se pudo leer “{name}” ({reason}).'
COVER_NOT_AN_IMAGE_NAMED = '“{name}” no es una imagen que esta app pueda usar.'
COVER_NOT_AN_IMAGE = 'Ese archivo no es una imagen que esta app pueda usar.'
COVER_CHOSEN_NAME = '{title}: portada elegida, {width} por {height} píxeles'
COVER_CROPPED_NAME = ', recortada en cuadrado'
COVER_PREVIOUS_KEPT = 'Sigue seleccionada la portada anterior.'
COVER_NONE_SELECTED = 'No hay ninguna portada seleccionada.'
COVER_CROPPED = 'Recortada al cuadrado central ({side} × {side} de {width} × {height})'
COVER_CROPPED_THEN = ', y luego reducida a {limit} × {limit}.'
COVER_CROPPED_END = '.'
COVER_MADE = 'Reducida a {limit} × {limit} (mide {width} × {height}).'

# ----- core.folders -----
SONGS = Plural('{count} canción', '{count} canciones')

# ----- core.columns -----
RESET_COLUMNS = 'Restablecer columnas'

# ----- core.bus -----
NOUN_FILE = Plural('archivo', 'archivos')
NOUN_SONG = Plural('canción', 'canciones')
BUSY = 'Ahora mismo {tool} está en uso. No se agregaron {what}; inténtalo de nuevo cuando termine.'
ADDED = Plural('Se agregó {count} {what}.', 'Se agregaron {count} {what}.')
ALREADY_IN_LIST = Plural('{count} ya estaba en la lista.', '{count} ya estaban en la lista.')
SKIPPED_UNUSABLE = Plural('Se omitió {count} que no se pudo usar.', 'Se omitieron {count} que no se pudieron usar.')
ALL_ALREADY_FILE = Plural('Ese archivo ya está en la lista.', 'Esos archivos ya están en la lista.')
ALL_ALREADY_SONG = Plural('Esa canción ya está en la lista.', 'Esas canciones ya están en la lista.')
NOTHING_USABLE = Plural('No se agregó nada: no se pudo usar {count} {what} (no es audio ni video, o no se puede '
                        'leer).', 'No se agregó nada: no se pudieron usar {count} {what} (no son audio ni video, o '
                        'no se pueden leer).')
NOTHING_FOUND = 'No se agregó nada: ahí no se encontraron archivos de audio ni de video.'

# ----- core.intake -----
INTAKE_READING = 'Leyendo archivos…'
INTAKE_CANCELLED = 'Cancelado. No se agregó nada.'
INTAKE_FAILED = 'No se pudieron agregar los archivos: {reason} (Actividad → Detalles… dice más).'
INTAKE_UNKNOWN = 'problema desconocido'
INTAKE_SKIPPED_TITLE = 'Archivos omitidos'
INTAKE_SKIPPED = Plural('Se omitió {count} archivo:\n\n{listing}', 'Se omitieron {count} archivos:\n\n{listing}')
INTAKE_MORE = '\n…y {count} más'

# ----- core.sendto -----
SEND_TO = 'Enviar a'
SEND_TARGETS = {'analyzer': 'BPM y tonalidad', 'converter': 'Convertir', 'library': 'Biblioteca y etiquetas'}
SEND_SENT = Plural('Se envió {count} archivo a {tool}.', 'Se enviaron {count} archivos a {tool}.')
SEND_NOTHING = 'No hay nada que enviar.'

# ----- reading media (core/media.py) and converting (core/encode.py): messages that reach a page -----
MEDIA_NOT_FOUND = '{name} (no encontrado)'
PLAYLIST_NAME = 'Lista'
PLAYLIST_UNREADABLE = '{name} (no se pudo leer; quizá esté abierto en otro programa)'
CLIP_NO_OUTPUT = 'No se pudo abrir la salida de sonido. ¿Está conectada, o la tiene otro programa?'
PLAYLIST_NOT_ONE = '{name} (no es una lista que esta app pueda leer)'
PLAYLIST_EMPTY = '{name} (no tiene canciones)'
PLAYLIST_MISSING = Plural('{name} ({count} canción no encontrada)', '{name} ({count} canciones no encontradas)')
PLAYLIST_WEB = Plural('{name} ({count} dirección web)', '{name} ({count} direcciones web)')
MEDIA_NOT_A_FILE = 'No es un archivo: {path}'
MEDIA_EMPTY = '{name} está vacío (0 bytes).'
MEDIA_NOT_MEDIA = 'No se pudo leer {name}: está dañado, incompleto o no es un archivo de audio ni de video.'
MEDIA_FFPROBE_FAILED = 'ffprobe no pudo leer {name}: {reason}'
MEDIA_FFPROBE_UNREADABLE = 'ffprobe devolvió datos ilegibles de {name}'
MEDIA_NO_AUDIO = 'No se encontró ningún flujo de audio en este archivo.'
MEDIA_NO_PACKETS_READ = 'No se pudieron leer los paquetes de audio de {name}: {reason}'
MEDIA_NO_PACKETS = 'No hay paquetes de audio en {name}'
MEDIA_NO_DECODE = 'No se pudo decodificar {name}: {reason}'
MEDIA_NO_DECODED = 'No hay audio decodificado en {name}'
ENCODE_FFMPEG_FAILED = 'FFmpeg falló (código de salida {code}). {detail}'
ENCODE_NOT_AVAILABLE = 'Ese codificador o contenedor no está disponible en esta versión de FFmpeg.'
ENCODE_BAD_EXTENSION = 'La extensión debe tener de 1 a 16 letras o números, sin punto.'
ENCODE_BAD_RATE = 'La frecuencia de muestreo debe ser positiva y los canales deben estar entre 1 y 64.'
ENCODE_BAD_BITRATE = 'La tasa de bits debe ser positiva.'
ENCODE_NO_BITRATE = 'Este codificador no tiene control de tasa de bits en esta app; usa "Predeterminado del codificador".'
ENCODE_QUALITY_RANGE = 'Rango de calidad de {encoder}: {limits}'
ENCODE_NOT_AVAILABLE_LIMITS = 'no disponible'
ENCODE_STREAM_GONE = 'El flujo de audio seleccionado ya no existe.'
ENCODE_RATES = '{encoder} admite estas frecuencias de muestreo: {rates}; se pidió {requested}.'
ENCODE_NO_COVER = 'Este contenedor no admite portada; el audio se convertirá de todos modos.'
ENCODE_LOSSY_TO_LOSSLESS = ('De formato con pérdida a sin pérdida conserva la calidad actual; no puede recuperar el '
                            'detalle que ya se perdió.')
ENCODE_LOSSY_AGAIN = 'El original ya está comprimido; convertirlo otra vez pierde un poco de calidad.'
ENCODE_LOSSY_BIGGER = ('El original ya está comprimido ({before} kbps): con {after} kbps el archivo es más grande, no '
                       'mejor.')
ENCODE_BITRATE_RANGE = 'Rango de tasa de bits de {encoder}: de {low} a {high} kbps.'
ENCODE_BITRATE_LOWERED = ('Tasa de bits: {before} → {after} kbps, lo máximo para esta frecuencia de muestreo y número de '
                          'canales.')
ENCODE_AIFF_TOO_BIG = ('Sería un archivo AIFF de unos {size} GB, y los AIFF no pueden pasar de 4 GB. Elige FLAC, ALAC o WAV en su '
                       'lugar.')
ENCODE_RF64 = 'Pesa más de 4 GB, así que es un WAV de tipo RF64; algunos programas antiguos no pueden abrirlo.'
ENCODE_NO_CHAPTERS = 'No se conservó: capítulos (este tipo de archivo no tiene).'
ENCODE_REJECTED = 'FFmpeg rechazó este códec/contenedor o esta configuración. {error}'
ENCODE_COVER_FAILED = 'No se pudo copiar la portada; se convertirá solo el audio.'
ENCODE_TAGS_LOST = 'No se conservó: {names}.'
ENCODE_TAGS_FAILED = 'No se pudieron escribir las etiquetas, así que no se guardó nada. {error}'
ENCODE_TAGS_DAMAGED = 'Al escribir las etiquetas cambió el audio, así que no se guardó nada. Elige otro formato.'
TAG_NAMES = {'title': 'título', 'artist': 'artista', 'album': 'álbum', 'album artist': 'artista del álbum',
             'track': 'número de pista', 'disc': 'número de disco', 'year': 'año', 'genre': 'género',
             'comment': 'comentario', 'key': 'tonalidad', 'explicit': 'marca de explícito', 'composer': 'compositor',
             'label': 'sello', 'remixer': 'remezclador', 'conductor': 'director de orquesta', 'lyricist': 'letrista',
             'lyrics': 'letra', 'synced lyrics': 'letra sincronizada', 'copyright': 'derechos de autor',
             'grouping': 'agrupación', 'subtitle': 'subtítulo', 'mood': 'ambiente', 'language': 'idioma',
             'original date': 'fecha original', 'encoded by': 'codificado por', 'compilation': 'marca de compilación',
             'title sort': 'orden de clasificación', 'artist sort': 'orden de clasificación',
             'album sort': 'orden de clasificación', 'album artist sort': 'orden de clasificación',
             'composer sort': 'orden de clasificación', 'sort order': 'orden de clasificación', 'rating': 'calificación',
             'play count': 'número de reproducciones', 'description': 'descripción', 'web link': 'enlace web',
             'credits': 'créditos', 'Serato data': 'datos de Serato (puntos cue, loops)',
             'embedded files': 'archivos incrustados', 'cue sheet': 'hoja de cortes (cue)', 'cover art': 'portada',
             'extra pictures': 'imágenes adicionales', 'chapters': 'capítulos',
             'second tag': 'una segunda etiqueta antigua (APEv2)', 'video': 'el video',
             'other audio tracks': 'otras pistas de audio', 'subtitles': 'subtítulos', 'loop points': 'puntos de loop',
             'cue points': 'puntos cue', 'recording notes': 'las notas de la grabación',
             'data of other programs': 'datos de otros programas'}
ENCODE_CANNOT_DELIVER = ('{key}: {requested} no funciona con este formato (el resultado tuvo {produced}). Elige otro '
                         'valor en Opciones avanzadas, u otro formato.')
ENCODE_CHANGED = '{key}: {before} → {after}'
ENCODE_KEYS = {'sample_rate': 'Frecuencia de muestreo', 'channels': 'Canales'}
ENCODE_BIT_DEPTH = 'Profundidad de bits: {before} → {after} bits'
ENCODE_NOT_REPLACED = ('Tu original no se reemplazó, porque al archivo nuevo le faltaría: {what}. '
                       'El archivo nuevo está junto a él: {name}.')
ENCODE_LESS_SOUND = 'parte del sonido (el original puede estar dañado)'
ENCODE_LESS_SECONDS = 'cerca de {seconds:.1f} s del sonido (el original puede estar dañado)'
ENCODE_SHORTER = 'La salida es {seconds:.1f} s más corta que el original; el archivo de origen puede estar dañado.'

# ----- tags (core/tags.py) -----
TAGS_UNREADABLE = 'No se pueden leer las etiquetas de {name}: {reason}'
TAGS_NOT_AUDIO = '{name} no es un archivo de audio compatible.'
TAGS_LOST = 'Se habrían perdido otras etiquetas de {name} ({tags}), así que no se guardó nada.'
TAGS_MAY_BE_SOUND = ('Una etiqueta de {name} está dañada: dice ocupar más espacio del que necesita y ahí puede haber parte de la '
                     'canción. El archivo se quedó como está, así que no se pierde sonido.')
TAGS_ODD_TEXT = ('Parte del texto de {name} ({tags}) está escrito de una forma antigua que no se puede leer y al guardar se '
                 'dañaría, así que no se guardó nada. Vuelve a escribir esos campos y guarda.')
TAGS_NOT_WRITTEN = 'No se pudieron escribir las etiquetas en {name}: {reason}'
TAGS_FIELD_NAMES = {'title': 'Título', 'artist': 'Artista', 'album': 'Álbum', 'album_artist': 'Artista del álbum',
                    'track': 'Pista', 'disc': 'Disco', 'date': 'Año', 'genre': 'Género', 'comment': 'Comentario',
                    'bpm': 'BPM', 'key': 'Tonalidad', 'explicit': 'Explícito'}
TAGS_CAME_OUT = '{field} quedó como {got!r} en vez de {want!r}'
TAGS_COVER_TYPE = 'La portada debe ser una imagen JPEG o PNG.'
TAGS_NUMBER_FORM = 'La pista o el disco debe verse como 3 o 3/12, no {value!r}.'
TAGS_NUMBER_RANGE = ('Los números de pista y disco en este tipo de archivo van de 0 a 65535, así que {value!r} no '
                     'cabe.')
TAGS_YEAR_FORM = 'El año debe verse como 2024 o 2024-05-31, no {value!r}.'
TAGS_BPM_FORM = 'El BPM debe ser un número como 128 o 127.5, no {value!r}.'
TAGS_GENRE_CODE = ('El género {value!r} no se puede guardar en este tipo de archivo: los reproductores lo leen como un '
                   'código y muestran {shown!r}. Escribe el género con palabras.')
TAGS_COVER_TOO_BIG = ('Esta portada pesa {size} MB, y los archivos FLAC admiten portadas de hasta 16 MB. Elige una '
                      'imagen más pequeña.')
TAGSAVE_GONE = '{name} ya no existe.'
TAGSAVE_COVER = '{name}: falló la revisión de la portada (imágenes encontradas: {found}, esperadas: {expected}).'
TAGSAVE_AUDIO = '{name}: el audio cambió al escribir las etiquetas, así que no se guardó nada.'

# ----- jobs (core/jobs.py, shown in Activity and Details) and the Play / Add to queue note (core/bus.py) -----
JOB_STATES = {'Queued': 'En cola', 'Running': 'En curso', 'Done': 'Listo', 'Failed': 'Falló',
              'Cancelled': 'Cancelado'}
JOB_CANCELLING = 'Cancelando…'
JOB_FAILED = 'Falló'
PLAY_MISSING = 'No se encontró {names} (se movió o se borró).'
PLAY_MISSING_MORE = 'No se encontró {names} ni otros (se movieron o se borraron).'
PLAY_NOTHING = 'No hay nada que reproducir.'
PLAY_SENT = Plural('Se envió {count} canción al Reproductor para reproducirla.',
                   'Se enviaron {count} canciones al Reproductor para reproducirlas.')
PLAY_ADDED = Plural('Se agregó {count} canción a la lista del Reproductor.',
                    'Se agregaron {count} canciones a la lista del Reproductor.')

# ----- core.safety: a folder typed for Settings → Output folder that cannot be used -----
FOLDER_EMPTY = 'Escribe una carpeta o usa Elegir….'
FOLDER_NOT_WHOLE_WINDOWS = 'Escribe la ruta completa, empezando con la letra de la unidad (por ejemplo, C:\\).'
FOLDER_NOT_WHOLE_MAC = 'Escribe la ruta completa, empezando con / (o ~ para tu carpeta personal).'
FOLDER_IS_A_FILE = '“{name}” es un archivo, no una carpeta.'
FOLDER_NOT_ALLOWED = 'Esta app no tiene permiso para escribir en “{folder}”. Elige otra carpeta.'

# ----- the skins (core/skins, shown by core/skinpicker.py): their names, a few words about each -----
SKIN_NAMES = {'silver': 'Hi-fi plata', 'mono': 'Monocromo', 'tagger': 'Escritorio', 'playlist': 'Playlist 98',
              'jukebox': 'Rocola', 'pocket': 'Sinte de bolsillo', 'twoink': 'Dos tintas', 'tracker': 'Tracker 87'}
SKIN_NOTES = {'silver': 'El original: un equipo plateado con pantalla verde',
              'mono': 'Blanco y negro, letras de máquina de escribir',
              'tagger': 'Windows clásico: listas compactas, íconos de color',
              'playlist': 'Un reproductor de los 90: verde sobre negro, teclas de acero',
              'jukebox': 'Metal cepillado, listas a rayas, azul brillante',
              'pocket': 'Cálido y redondeado, líneas finas, un color por herramienta',
              'twoink': 'Un cartel en tinta rosa y azul, con puntos de imprenta',
              'tracker': 'Una computadora de los 80: letras de pixeles, teclas cuadradas'}

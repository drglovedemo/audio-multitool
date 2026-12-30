"""Spanish (Mexico) texts of the Download tool: the same names and {fields} as ``texts.py`` (glossary and style:
docs/translation.md section 5)."""
from core.language import Plural

# ----- the sidebar tooltip -----
DESCRIPTION = 'Descarga audio (o video) de YouTube, SoundCloud, Bandcamp y más de 1,000 sitios.'

# ----- the page: link box, choices, More options -----
LINKS_NAME = 'Enlaces para descargar'
LINKS_PLACEHOLDER = 'YouTube, SoundCloud, Bandcamp… un enlace por línea'
ON_CLIPBOARD = Plural('En el portapapeles: {link}. Presiona Pegar para agregarlo.',
                      'En el portapapeles: {count} enlaces. Presiona Pegar para agregarlos.')
PASTE = 'Pegar'
PASTE_TIP = 'Pega los enlaces del portapapeles.'
MODE_AUDIO = 'Audio'
MODE_VIDEO = 'Video'
FORMAT_NAME = 'Formato de audio'
QUALITY_NAME = 'Calidad del video'
QUALITY_TIP = 'El tamaño de imagen más grande que puede tener un video. Los más chicos se descargan más rápido y ocupan menos.'
VIDEO_QUALITIES = {'best': 'La mejor calidad', '1080': 'Hasta 1080p', '720': 'Hasta 720p'}
AUDIO_RULES = {'m4a_else_mp3': 'M4A si hay, si no MP3 (V0)',
               'original': 'Conservar el original (WAV pasa a FLAC)',
               'mp3': 'Siempre MP3 (V0)'}
MORE_OPTIONS = 'Más opciones'
MORE_OPTIONS_TIP = ('Enlaces de listas, nombres y portadas, portadas de SoundCloud y Actualizar yt-dlp (hazlo primero cuando las '
                    'descargas empiecen a fallar de pronto).')
CANCEL = 'Cancelar'
DOWNLOAD = 'Descargar'
ADD_TO_DOWNLOADS = 'Agregar'
ADD_TO_DOWNLOADS_TIP = 'Descarga también estos enlaces, en cuanto haya lugar.'
DOWNLOAD_MENU_NAME = 'Otras formas de descargar'
ALBUM_ACTION = 'Descargar como álbum'
ALBUM_ACTION_TIP = ('Descarga los enlaces (un set, una lista o canciones sueltas) en una sola carpeta dentro de '
                    '“Albums”,\nnumeradas y etiquetadas como un álbum, con una portada opcional. Siempre es audio.')
PLAYLIST_NAME = 'Enlaces de listas'
PLAYLIST_CHOICES = {'ask': 'Enlaces de listas: preguntar', 'video': 'Enlaces de listas: solo el video',
                    'playlist': 'Enlaces de listas: toda la lista'}
PLAYLIST_TIP = 'Qué hacer con el enlace de un video que además es parte de una lista (…&list=…).'
TIDY = 'Arreglar nombres y portadas'
TIDY_TIP = ('Solo canciones: saca al artista de títulos como “Artista - Canción” cuando es el nombre del propio canal, quita\n'
            '“(Official Video)”, “[HD]” y parecidos (nunca remix, live, feat. ni remaster), usa la fecha de lanzamiento si\n'
            'el sitio la sabe y recorta la imagen ancha de los videos musicales de YouTube a una portada cuadrada. El sonido no se toca.')
PLAYLIST_FILE = 'Guardar también un archivo de lista (.m3u8)'
PLAYLIST_FILE_TIP = ('Para listas, sets y canales: guarda también sus canciones, en orden, como archivo de lista en la carpeta\n'
                     '“Playlists”. Lo abren el Reproductor y casi cualquier otro programa de música.')
ARTWORK_BUTTON = 'Obtener portadas de SoundCloud…'
ARTWORK_BUTTON_TIP = 'Guarda solo la portada en tamaño completo (sin audio) en la carpeta “Artwork”.'
UPDATE_YTDLP = 'Actualizar yt-dlp'
UPDATE_YTDLP_TIP = 'Hazlo primero cuando las descargas empiecen a fallar de pronto.'

# ----- the list -----
COLUMNS = ('Título', 'Estado', 'Progreso', 'Velocidad', 'Falta', 'Archivo')
LIST_NAME = 'Descargas'
LIST_EMPTY = 'Pega un enlace arriba y presiona Descargar. Las canciones aparecerán aquí.'
ROW_TITLE_DEFAULT = 'Elemento'
ROW_SUBJECT_DEFAULT = 'Enlace'
ARTWORK_TITLE_DEFAULT = 'Canción'

# ----- under the list -----
OPEN_FOLDER = 'Abrir carpeta'
OPEN_FOLDER_TIP = 'Abre la carpeta de una descarga.'
OUTPUT_FOLDER = 'Carpeta de salida'
OUTPUT_FOLDER_TIP = ('Abre la carpeta de la descarga más reciente de esta lista, o la carpeta “Downloads” (o '
                     '“Videos”).')
ALBUMS_FOLDER = 'Carpeta de álbumes'
ALBUMS_FOLDER_TIP = 'Abre la carpeta “Albums”, donde Descargar como álbum guarda sus álbumes.'
SEND_TO_LIBRARY_TIP = ('Abre los archivos descargados en Biblioteca y etiquetas: los de las filas seleccionadas, o '
                       'los de todas las filas de la lista. Solo se envían los archivos que aparecen en la lista.')
SEND_SELECTED = 'Enviar selección a Biblioteca{count}'
SEND_ALL = 'Enviar todo a Biblioteca{count}'
SEND_TO_LIBRARY = 'Enviar a Biblioteca'
RETRY_FAILED = 'Reintentar fallidas'
RETRY_FAILED_N = 'Reintentar fallidas ({count})'
RETRY_FAILED_TIP = ('Vuelve a intentar las canciones que fallaron, tal como se pidieron al principio (audio o video, '
                    'formato, toda la lista o un solo video). Las que sí se descargaron no se descargan dos veces.')
CONTINUE = 'Continuar canceladas'
CONTINUE_N = 'Continuar canceladas ({count})'
CONTINUE_TIP = ('Sigue con los enlaces que Cancelar detuvo, tal como se pidieron al principio. Las canciones que ya se '
                'guardaron no se descargan otra vez.')
FORCE = 'Descargar omitidas otra vez'
FORCE_N = 'Descargar omitidas otra vez ({count})'
FORCE_TIP = ('Descarga las canciones que se omitieron porque ya se habían descargado antes. Si el archivo anterior '
             'sigue ahí, el nuevo se guarda junto a él como “nombre (1)”; no se reemplaza nada.')
RETRY_SHORT = 'Reintentar ({count})'
CONTINUE_SHORT = 'Continuar ({count})'
FORCE_SHORT = 'Omitidas ({count})'
SEND_SHORT = 'Biblioteca{count}'
FOLDER_SHORT = 'Carpeta'
MORE_SHORT = 'Más'
CLEAR_LIST = 'Vaciar lista'
CLEAR_LIST_TIP = 'Vacía la lista. No se borra nada.'

# ----- right-click menu, Details window, Play -----
MENU_PLAY = 'Reproducir'
MENU_ADD_TO_QUEUE = 'Agregar a la cola'
MENU_RETRY_FAILED = 'Reintentar las canciones fallidas'
MENU_CANCEL_LINK = 'Cancelar este enlace'
MENU_CONTINUE = 'Continuar este enlace'
MENU_DOWNLOAD_AGAIN = 'Descargar otra vez (aunque ya se haya descargado)'
MENU_COPY_LINK = 'Copiar enlace'
MENU_SHOW_FILE = 'Mostrar en {manager}'
DETAILS_TITLE = 'Detalles de la descarga'
DETAILS_LINK = 'Enlace: {url}'
DETAILS_SAVED_AS = 'Guardado como: {file}'
OPEN_SETTINGS = 'Abrir Configuración'
PLAY_BUTTON = 'Reproducir'
PLAY_BUTTON_TIP = 'Reproduce en el Reproductor (clic derecho para Agregar a la cola).'
PLAY_BUTTON_NAME = 'Reproducir {title}'
NOT_ON_DISK = 'Esa canción ya no está en el disco (la moviste o la borraste), así que no se puede reproducir.'

# ----- questions and messages on the page -----
CLIPBOARD_EMPTY = 'El portapapeles no tiene enlaces.'
LINES_WITHOUT_LINK = Plural('{count} línea no tenía enlace y se queda en el cuadro.',
                            '{count} líneas no tenían enlace y se quedan en el cuadro.')
PLAYLIST_ASK_TITLE = 'Video dentro de una lista'
PLAYLIST_ASK_TEXT = ('Este enlace apunta a un video y a la lista a la que pertenece:\n\n{url}\n\n'
                     '¿Descargar solo este video o toda la lista?')
PLAYLIST_ASK_MANY = ('{count} de {total} enlaces apuntan a un video y también a la lista a la que pertenece.\n\n'
                     '¿Descargar solo los videos o las listas completas?')
PLAYLIST_JUST_VIDEOS = 'Solo los videos'
PLAYLIST_WHOLES = 'Listas completas'
PLAYLIST_EACH = 'Preguntar por cada uno'
PLAYLIST_JUST_VIDEO = 'Solo este video'
PLAYLIST_WHOLE = 'Toda la lista'
PLAYLIST_REMEMBER = 'Recordar mi elección'
COUNTING = 'Contando las canciones…'
COUNT_FAILED = 'No se pudieron contar las canciones de {url}, así que se descargan sin preguntar: {reason}'
COUNT_CANCELLED = 'No se inició. Los enlaces están otra vez en el cuadro.'
JOB_COUNT = Plural('Contar las canciones de {count} enlace', 'Contar las canciones de {count} enlaces')
PLAYLIST_FILE_SAVED = 'Archivo de lista: {name}, en {folder}.'
PLAYLIST_FILE_FAILED = 'No se pudo guardar el archivo de lista: {reason}'
LARGE_TITLE = 'Muchas canciones'
LARGE_ASK = Plural('Este enlace descargaría más de {most} archivos:\n\n{lines}\n\n¿Descargar todo?',
                   '{count} enlaces descargarían más de {most} archivos cada uno:\n\n{lines}\n\n¿Descargar todo?')
LARGE_LINE = '{files} archivos: {url}'
LARGE_LINE_OVER = 'más de {files} archivos: {url}'
LARGE_ALL = 'Descargar todo'
LARGE_OTHERS = 'Solo los demás enlaces'
PASTE_FIRST = 'Pega al menos un enlace (que empiece con http).'
PASTE_ALBUM_FIRST = 'Primero pega los enlaces del álbum: un set, una lista o canciones sueltas.'
PASTE_SOUNDCLOUD_FIRST = 'Primero pega un enlace de SoundCloud.'
ARTWORK_ONLY_SOUNDCLOUD = 'Las portadas solo funcionan con enlaces de SoundCloud.'
WAIT_FOR_DOWNLOADS = 'Primero espera a que terminen las descargas en curso.'
WAIT_BEFORE_CLEARING = 'Espera a que terminen las descargas (o cancélalas) antes de vaciar la lista.'
RIGHT_CLICK_FOR_DETAILS = ' Clic derecho en una fila → Detalles… para ver el motivo.'
UPDATING_YTDLP = 'Actualizando yt-dlp…'
YTDLP_SAYS = 'yt-dlp: {message}'

# ----- links that were not finished, offered at the next start -----
LEFT_OVER = Plural('{count} enlace no se terminó la última vez.', '{count} enlaces no se terminaron la última vez.')
LEFT_OVER_CONTINUE = 'Continuar'
LEFT_OVER_CONTINUE_TIP = 'Descarga lo que falta, tal como se pidió al principio. Las canciones que ya se guardaron se dejan fuera.'
LEFT_OVER_FORGET = 'Olvidarlos'
LEFT_OVER_FORGET_TIP = 'Descarta estos enlaces. Las canciones que se guardaron se quedan.'
LEFT_OVER_FORGET_TITLE = 'Olvidar los enlaces sin terminar'
LEFT_OVER_FORGET_CONFIRM = Plural('¿Olvidar {count} enlace sin terminar? Las canciones que se guardaron se quedan.',
                                  '¿Olvidar {count} enlaces sin terminar? Las canciones que se guardaron se quedan.')
LEFT_OVER_COVER = 'La portada que elegiste para el álbum no se conservó: agrégala en Biblioteca y etiquetas.'
AGAIN_CONTINUE_LEFT_MSG = 'Siguiendo con los enlaces sin terminar…'
LINKS_NOT_READ = 'Descargas: el archivo de los enlaces sin terminar está en uso, así que se leerá de nuevo en un momento: {reason}'
LINKS_NOT_KEPT = 'Descargas: no se pudieron escribir los enlaces sin terminar en su archivo: {reason}'

# ----- an old yt-dlp, mentioned after a failed download -----
OLD_YTDLP = 'yt-dlp, el programa que descarga, es {age}. Actualizarlo puede resolver lo que acaba de fallar.'
NOT_NOW = 'Ahora no'
OLD_YTDLP_NOT_NOW_TIP = 'No lo menciona otra vez hasta la próxima vez que se abra la app.'

# ----- the jobs (shown in Activity) and their messages under the list -----
JOB_DOWNLOAD = Plural('Descargar {count} enlace', 'Descargar {count} enlaces')
MSG_DOWNLOADING = 'Descargando…'
MSG_ADDED = Plural('{count} enlace agregado a las descargas.', '{count} enlaces agregados a las descargas.')
ALREADY_UNDER_WAY = Plural('Ese enlace ya está en las descargas.', 'Esos enlaces ya están en las descargas.')
JOB_AGAIN = Plural('{title}: {count} enlace', '{title}: {count} enlaces')
AGAIN_DOWNLOAD = 'Descargar otra vez'
AGAIN_DOWNLOAD_MSG = 'Descargando otra vez…'
AGAIN_RETRY_MSG = 'Reintentando las canciones fallidas…'
AGAIN_FORCE_MSG = 'Descargando las canciones omitidas…'
AGAIN_CONTINUE_MSG = 'Siguiendo con los enlaces cancelados…'
JOB_ALBUM = Plural('Álbum “{name}” ({count} canción)', 'Álbum “{name}” ({count} canciones)')
MSG_ALBUM = 'Descargando el álbum “{name}”…'
JOB_ARTWORK = Plural('Portadas de {count} enlace', 'Portadas de {count} enlaces')
MSG_ARTWORK = 'Obteniendo portadas…'
JOB_UPDATE_YTDLP = 'Actualizar yt-dlp'
JOB_YTDLP_AGE = 'Ver qué tan viejo es yt-dlp'
JOB_PROGRESS = '{number} de {total}: {url}'
JOB_LINKS_FINISHED = Plural('{finished} de {count} enlace terminado', '{finished} de {count} enlaces terminados')

# ----- row statuses (the code compares them: see the note at the top of texts.py) -----
STATUS_WAITING = 'En espera'
STATUS_WORKING = 'Trabajando…'
STATUS_STARTING = 'Iniciando'
STATUS_DOWNLOADING = 'Descargando'
STATUS_PROCESSING = 'Procesando'
STATUS_STEPS = {'ExtractAudio': 'Extrayendo audio', 'EmbedThumbnail': 'Incrustando portada',
                'Metadata': 'Escribiendo etiquetas', 'FFmpegMetadata': 'Escribiendo etiquetas',
                'Merger': 'Uniendo video', 'ThumbnailsConvertor': 'Preparando portada',
                'FixupM4a': 'Arreglando contenedor'}
STATUS_DONE = 'Listo'
STATUS_DONE_EARLIER = 'Listo en la ejecución anterior'
STATUS_DONE_SET_COVER = 'Listo (portada del set)'
STATUS_DONE_AVATAR = 'Listo (foto del artista: la canción no tiene portada)'
STATUS_SKIPPED = 'Omitido'
STATUS_SKIPPED_HISTORY = 'Omitido: ya se había descargado'
STATUS_SKIPPED_EXISTS = 'Omitido (el archivo ya existe)'
STATUS_FAILED = 'Falló'
STATUS_FAILED_WITH = 'Falló: {error}'
STATUS_CANCELLED = 'Cancelado'
STATUS_DOWNLOADED = 'Descargado'
STATUS_DOWNLOADED_TAGS_FAILED = 'Descargado (fallaron las etiquetas del álbum)'
STATUS_WRITING_ALBUM_TAGS = 'Escribiendo etiquetas del álbum'
STATUS_GETTING_ARTWORK = 'Obteniendo portada'
STATUS_SAME_COVER = 'Misma portada'
STATUS_SAME_COVER_AS = 'Misma portada que {name}'

# ----- what a link's row says when it is done -----
RESULT_ARTWORK_SAVED = Plural('{count} portada guardada', '{count} portadas guardadas')
RESULT_DOWNLOADED = Plural('{count} descargada', '{count} descargadas')
RESULT_EARLIER_RUN = Plural('{count} lista en la ejecución anterior', '{count} listas en la ejecución anterior')
RESULT_DUPLICATE = Plural('{count} repetida', '{count} repetidas')
RESULT_DOWNLOADED_BEFORE = Plural('{count} ya descargada antes', '{count} ya descargadas antes')
RESULT_FAILED = Plural('{count} fallida', '{count} fallidas')
RESULT_CANCELLED = '{saved}, luego se canceló'

# ----- the summary line under the list -----
SUMMARY_ARTWORK_SAVED = Plural('{count} portada guardada', '{count} portadas guardadas')
SUMMARY_DOWNLOADED = Plural('{count} descargada', '{count} descargadas')
SUMMARY_FAILED = Plural('{count} fallida', '{count} fallidas')
SUMMARY_SKIPPED_DUPLICATE = Plural('{count} omitida (repetida)', '{count} omitidas (repetidas)')
SUMMARY_SKIPPED_BEFORE = Plural('{count} omitida (ya descargada antes)', '{count} omitidas (ya descargadas antes)')
SUMMARY_NOT_FINISHED = Plural('{count} enlace sin terminar (cancelado)', '{count} enlaces sin terminar (cancelados)')
SUMMARY_NOTHING = 'No se guardó nada.'
SUMMARY_NOTHING_DOWNLOADED = 'No se descargó nada: {parts}'
SUMMARY_NOTHING_SAVED = 'No se guardó nada: {parts}'

# ----- Download as album window -----
ALBUM_TITLE = 'Descargar como álbum'
ALBUM_NAME = 'Nombre del álbum'
ALBUM_NAME_PLACEHOLDER = 'Nombre del álbum (también el de su carpeta)'
TRACKS = 'Canciones'
TRACKS_NAME = 'Canciones que van en el álbum'
TRACKS_TIP = 'Las canciones marcadas van en el álbum, en este orden (arrastra para reordenar).'
SELECT_ALL = 'Marcar todas'
SELECT_NONE = 'Desmarcar todas'
MOVE_UP = 'Subir'
MOVE_DOWN = 'Bajar'
MOVE_UP_TIP = 'Sube la canción seleccionada.'
MOVE_DOWN_TIP = 'Baja la canción seleccionada.'
SELECT_ALL_NAME = 'Marcar todas las canciones del álbum'
SELECT_NONE_NAME = 'Desmarcar todas las canciones del álbum'
MOVE_UP_NAME = 'Subir la canción seleccionada'
MOVE_DOWN_NAME = 'Bajar la canción seleccionada'
READING_LINKS = Plural('Leyendo {count} enlace…', 'Leyendo {count} enlaces…')
READING_PROGRESS = 'Leyendo enlaces… {done} de {total}'
READING_JOB = Plural('Leyendo {count} enlace para un álbum', 'Leyendo {count} enlaces para un álbum')
READING_JOB_NAME = 'Leer enlaces del álbum'
LINKS_NOT_READ = 'No se pudieron leer los enlaces.'
READING_FAILED = 'No se pudieron leer los enlaces.'
PROBLEMS_READING = Plural('{count} problema al leer los enlaces:', '{count} problemas al leer los enlaces:')
PROBLEMS_MORE = '… y {count} más (mira Detalles).'
PROBLEMS_DETAILS = 'Detalles…'
PROBLEMS_DETAILS_TIP = 'Todos los problemas completos, como texto que puedes copiar.'
PROBLEMS_DETAILS_NAME = 'Detalles de los problemas al leer los enlaces'
PROBLEMS_SUMMARY = Plural('{count} problema al leer los enlaces', '{count} problemas al leer los enlaces')
PROBLEMS_WINDOW = 'Enlaces del álbum: detalles'
COVER_TITLE = 'Portada del álbum (opcional)'
COVER_TIP = 'Se incrusta en todas las canciones del álbum. Sin portada, cada canción conserva la suya del sitio.'
AUDIO_FORMAT_LINE = 'Formato de audio: {rule}'
DOWNLOAD_ALBUM = 'Descargar álbum'
TRACKS_SELECTED = Plural('Seleccionadas: {count} de {total}', 'Seleccionadas: {count} de {total}')
SAVED_IN = 'Se guarda en {path}'
TRACK_UNNAMED = 'Canción {number}'
TRACK_NAME_LOADING = '{title} (leyendo su nombre…)'
READING_NAMES_JOB = 'Leer nombres de canciones'
ALBUM_FOLDER_EXISTS = '  ·  Esta carpeta de álbum ya existe: las canciones nuevas se agregan, no se reemplaza nada.'
EACH_ALBUM_FOLDER = 'Cada álbum tiene su propia carpeta en {path}'

# ----- SoundCloud artwork window -----
ARTWORK_WINDOW = 'Portadas de SoundCloud'
ARTWORK_LINK_NAME = 'Enlace para las portadas de SoundCloud'
ARTWORK_LINK_PLACEHOLDER = 'Enlace de una canción, un set o un perfil'
ARTWORK_NOTE = ('Guarda solo la portada en tamaño completo (sin audio) en la carpeta “Artwork”. De un set se guarda '
                'la de cada canción; las idénticas, una sola vez.')
ARTWORK_OPEN_FOLDER = 'Abrir carpeta'
ARTWORK_OPEN_FOLDER_TIP = 'Abre la carpeta “Artwork”.'
ARTWORK_GET = 'Obtener portadas'

# ----- problems yt-dlp reports -----
BROWSER_SETTING = 'Configuración → Archivos → Usar la sesión del navegador'
ERRORS = {
    'rate': 'El sitio está limitando las descargas en este momento. Espera como una hora y reintenta.',
    'live': 'Está en vivo ahora, así que todavía no tiene final. Inténtalo de nuevo cuando termine la transmisión.',
    'upcoming': 'Todavía no sale: es un estreno o una transmisión en vivo que no ha empezado. Inténtalo más tarde.',
    'private': 'Video privado. Si tu cuenta puede verlo, elige el navegador donde iniciaste sesión: {setting}',
    'members': 'Solo para miembros. Si eres miembro, elige el navegador donde iniciaste sesión: {setting}',
    'bot': ('El sitio pidió confirmar que no eres un robot. Elige el navegador donde iniciaste sesión ({setting}) o '
            'prueba Actualizar yt-dlp, y reintenta.'),
    'age': ('Con restricción de edad: necesita una cuenta con sesión iniciada. Elige el navegador donde iniciaste '
            'sesión: {setting}'),
    'login': 'Solo para usuarios con sesión iniciada. Elige el navegador donde iniciaste sesión: {setting}',
    'drm': 'Protegido con DRM: no se puede descargar',
    'geo': 'Bloqueado en tu país',
    'unsupported': 'Este enlace o sitio no es compatible',
    'format': 'No se ofreció ningún formato de audio descargable',
    'http404': 'No se encontró (404)',
    'http403': 'Acceso denegado (403). Prueba Actualizar yt-dlp y reintenta.',
    'unavailable': 'No disponible',
    'premium': 'Necesita una suscripción de pago',
    'no_playlist': 'Esta lista no existe (quizá es privada o la borraron)',
    'disk': 'El disco está lleno. Libera espacio y reintenta.',
    'ffmpeg': 'No se encontró FFmpeg. Instálalo en Configuración → Avanzado y reintenta.',
    'network': 'Falló la descarga. Revisa la conexión a internet y reintenta.',
}
COOKIE_ERRORS = {
    'locked': ('Cierra el navegador por completo y vuelve a intentarlo: sus datos de sesión están bloqueados. '
               'En Windows, también puede hacer falta que terminen los procesos del navegador en segundo plano. '
               'Para un enlace público, elige Ninguno en {setting}; '
               'si hace falta iniciar sesión, puedes iniciarla en el sitio con Firefox y elegir Firefox ahí.'),
    'not_found': ('No se encontraron los datos de sesión del navegador. Revisa que el navegador esté instalado y que '
                  'hayas iniciado sesión en el sitio con él, o elige otro navegador en {setting}.'),
    'unsupported_browser': 'yt-dlp no conoce este navegador. Elige otro en {setting}.',
    'safari': ('macOS no permitió leer los datos de sesión de Safari. Abre Configuración del Sistema → Privacidad y '
               'seguridad → Acceso total al disco y actívalo para la app que ejecuta Audio Multitool, o elige otro '
               'navegador en {setting}.'),
    'encrypted': ('No se pudieron leer los datos de sesión del navegador (están cifrados). Elige otro navegador en '
                  '{setting}.'),
}
ERROR_FALLBACK = 'Falló'
UNEXPECTED = 'Algo salió mal en la app: {error}. Actividad → Registro tiene los detalles.'
NOT_SAVED = 'Se descargó, pero no se pudo guardar: {error}'
FINISHED_FILE_GONE = 'el archivo terminado “{name}” desapareció (quizá lo quitó un antivirus).'
UNREADABLE = ('yt-dlp terminó, pero la app no pudo entender lo que respondió. Prueba Actualizar yt-dlp.')
EXIT_CODE = 'yt-dlp terminó con el código {code}; mira Actividad → Registro.'
UPDATE_PIP = ('yt-dlp se instaló con pip, así que hay que actualizarlo ahí. En una terminal, ejecuta: '
              'python3 -m pip install -U yt-dlp')
UPDATE_FAILED = 'No se pudo actualizar yt-dlp: {line}'
NOT_SOUNDCLOUD = 'No es un enlace de SoundCloud'
NO_ARTWORK = 'No se encontró ninguna portada'
ALBUM_NAME_NEEDED = 'Ponle un nombre al álbum.'
ALBUM_TRACKS_NEEDED = 'Elige al menos una canción para el álbum.'
COVER_UNREADABLE = 'No se pudo leer la portada del álbum como imagen. {error}'
COVER_CHECK_FAILED = Plural('falló la revisión de la portada ({count} imagen, se esperaba 1)',
                            'falló la revisión de la portada ({count} imágenes, se esperaba 1)')
AUDIO_CHANGED = 'el audio cambió al escribir las etiquetas, así que el archivo se dejó como se descargó'
ALBUM_TAGS_FAILED_ERROR = ('{position}. {name}: se descargó, pero no se pudieron escribir las etiquetas del álbum: '
                           '{error}')
ALBUM_TAGS_FAILED_ITEM = 'Se descargó, pero no se pudieron escribir las etiquetas del álbum: {error}'

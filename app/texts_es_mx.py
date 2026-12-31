"""Spanish (Mexico) texts of ``app/texts.py``: same names, same {fields}. Informal "tú"; glossary in
docs/translation.md.
"""
from core.language import Plural

# ----- the sidebar -----
TOOL_NAMES = {'downloader': 'Descargar', 'library': 'Biblioteca y etiquetas', 'converter': 'Convertir',
              'analyzer': 'BPM y tonalidad', 'player': 'Reproductor'}
SETTINGS = 'Configuración'

# ----- the title bar -----
MINIMIZE = 'Minimizar'
MAXIMIZE = 'Maximizar'
RESTORE = 'Restaurar'
CLOSE = 'Cerrar'

# ----- restarting -----
BUTTON_RESTART = 'Reiniciar ahora'
RESTART_TIP = 'Cierra Audio Multitool y lo vuelve a abrir.'
RESTART_TOUR_TITLE = '¿Reiniciar primero?'
RESTART_TOUR = 'La app se reinicia primero, para mostrar el recorrido en {language}. Las listas que tienes abiertas no se conservan.\n\n¿Reiniciar ahora?'
TOUR_FAILED = 'No se pudo iniciar el recorrido. Actividad → Registro dice por qué.'
RESTART_FAILED = 'Audio Multitool no pudo volver a abrirse solo ({reason}). Ábrelo tú de nuevo.'

# ----- the app could not start (app/startfail.py): a system message box, before any window -----
START_FAILED_TITLE = 'Audio Multitool no pudo iniciar'
START_FAILED = 'Audio Multitool no pudo iniciar.\n\nMotivo: {reason}'
START_FIX_SOURCE = ('Falta instalar algo que necesita. Abre una terminal en la carpeta de la app ({folder}), ejecuta esta '
                    'línea y vuelve a abrir la app:\n\n{command}')
START_FIX_PACKAGED = ('Una parte de la app falta o está dañada (quizá la quitó un antivirus). Descarga la app de nuevo y '
                      'reemplaza su carpeta:\n\n{page}')
START_FIX_OTHER = ('Ábrela una vez más. Si vuelve a fallar, quizá la causa sea uno de tus ajustes: cambia el nombre de este '
                   'archivo y la app iniciará con los ajustes estándar:\n\n{settings}')
START_LOG = 'Los detalles, para mostrárselos a quien te ayude con la app, están en:\n\n{log}'

# ===== the Settings page =====
GROUP_GENERAL = 'General'
GROUP_LOOK = 'Aspecto'
GROUP_PLAYER = 'Reproductor'
GROUP_FILES = 'Archivos'
GROUP_DOWNLOADS = 'Descargas'
GROUP_WINDOWS = 'Windows'
GROUP_MAC = 'Mac'
GROUP_COMPUTER = 'Esta computadora'
GROUP_OPENING = 'Abrir canciones'
GROUP_STARTING = 'Iniciar y cerrar'
GROUP_ADVANCED = 'Avanzado'
ALL_SETTINGS = 'Toda la configuración'
APPEARANCE_NOW = {'system': 'como tu computadora', 'light': 'siempre claro', 'dark': 'siempre oscuro'}
ANIMATIONS_NOW = {True: 'con animaciones', False: 'sin animaciones'}
COVER_PLACE_NOW = {'left': 'Portada a la izquierda', 'centre': 'Portada al centro', 'right': 'Portada a la derecha'}
REOPEN_LIST_NOW = {True: 'vuelve a abrir tu última lista', False: 'empieza con la lista vacía'}
SAVE_ORIGINALS_NOW = {True: 'los cambios de etiquetas van a tus archivos originales', False: 'los cambios de etiquetas se guardan en copias'}
RIGHT_CLICK_NOW = 'en el menú del clic derecho'
START_MENU_NOW = 'en el menú Inicio'
START_NOW = 'se inicia con Windows'
TRAY_NOW = 'sigue funcionando al cerrarla'
COMPUTER_NOW = 'abrir canciones, iniciar y cerrar'
FIND_SETTING = 'Buscar un ajuste'
FIND_SETTING_TIP = 'Escribe cualquier palabra de un ajuste, por ejemplo portada o carpeta ({keys})'
FIND_SETTING_CLEAR = 'Borrar la búsqueda'
FIND_SETTING_NONE = 'Ningún ajuste tiene “{text}”. Prueba con otra palabra, o con menos.'
FIND_WORDS = {
    'language': 'inglés español traducción language', 'updates': 'versión nueva actualizar automática segundo plano descargar buscar',
    'right_click': 'explorador menú contextual carpeta cola reproducir convertir etiquetas bpm agregar enviar', 'tours': 'recorrido guía ayuda tutorial introducción aprender set dj', 'skin': 'tema colores diseño estilo', 'appearance': 'modo oscuro noche tema colores negro blanco',
    'output': 'guardar ubicación directorio ruta destino dónde', 'sign_in': 'cookies iniciar sesión cuenta contraseña youtube premium yt-dlp edad',
    'tray': 'segundo plano minimizar salir ocultar', 'open_with': 'aplicación predeterminada doble clic asociar explorador finder',
    'programs': 'instalar actualizar descargar ruta', 'visualizer': 'visualizador ecualizador espectro ondas animación barras',
    'visualizer_colour': 'degradado portada carátula', 'visualizer_speed': 'velocidad tranquilo suave',
    'visualizer_low': 'bajo altura alto parejo',
    'cover_place': 'carátula imagen centro lado izquierda derecha posición', 'folder_rows': 'portada tamaño grandes chicas compactas amplias carpetas',
    'reopen_list': 'recordar canciones continuar cola inicio', 'media_keys': 'reproducir pausa siguiente anterior atajos',
    'status_bar': 'mensajes actividad', 'animations': 'movimiento efectos',
    'originals': 'biblioteca copias sobrescribir papelera', 'start_menu': 'acceso directo', 'start': 'arranque iniciar sesión',
    'bring_forward': 'doble clic explorador finder minimizada', 'downloads_at_once': 'paralelo simultáneas enlaces velocidad',
    'files_at_once': 'paralelo simultáneos velocidad etiquetar exportar convertir analizar hilos procesador'}

# ----- Files -----
OUTPUT_FOLDER = 'Carpeta de salida'
SAVE_ORIGINALS = 'Guardar los cambios de etiquetas en mis archivos originales'
SAVE_ORIGINALS_NOTE = 'Las versiones anteriores van a la Papelera de reciclaje (Papelera en Mac). Apagado: se guardan copias.'
ASK_ORIGINALS = 'Preguntar antes de cambiar mis archivos originales'
BUTTON_OPEN = 'Abrir'
OPEN_NAME = 'Abrir la carpeta de salida'
BUTTON_CHOOSE = 'Elegir…'
CHOOSE_NAME = 'Elegir la carpeta de salida'
OUTPUT_PROBLEM = '{problem} La carpeta de salida sigue siendo {folder}.'
OUTPUT_CHANGED = 'Los archivos nuevos van aquí. Los que ya existen se quedan donde están.'
LOG_OUTPUT_SET = 'Carpeta de salida cambiada a {folder}'
CREATED = 'Archivos creados en esta carpeta de salida'
CREATED_COLUMNS = ('Fecha y hora', 'Tipo', 'Archivo (dentro de la carpeta de salida)', 'Origen')
CREATED_TIP = 'Haz doble clic en un archivo para mostrarlo en {manager}.'
CREATED_EMPTY = 'Nada todavía.'
CREATED_NONE = 'Ninguno todavía'
CREATED_COUNT = Plural('{count} archivo',
                       '{count} archivos')
BUTTON_REFRESH = 'Recargar'
REFRESH_NAME = 'Recargar la lista de archivos creados'

# ----- Programs -----
PROGRAMS = 'ffmpeg, ffprobe, yt-dlp y deno'
BUTTON_CHECK_AGAIN = 'Revisar de nuevo'
CHECK_AGAIN_NAME = 'Revisar los programas de nuevo'
PATH_NAME = 'Ruta del programa {name}'
PATH_PLACEHOLDER = 'Se encuentra solo'
NOT_FOUND_INSTALL = 'No se encontró. Haz clic en {install} o elige su archivo con {browse}'
NOT_FOUND_BROWSE = 'No se encontró. Instálalo y luego elige su archivo con {browse}'
PATH_TIP = 'Déjalo vacío para usar la copia instalada.'
BUTTON_BROWSE = 'Buscar…'
BROWSE_NAME = 'Buscar {name}'
LOCATE = 'Ubicar {name}'
FILTER_PROGRAMS = 'Programas (*.exe)'
FILTER_ALL = 'Todos los archivos (*)'
SETUP = 'Configuración inicial'
TOURS = 'Recorridos guiados'
CHECKING = 'Revisando…'
CHECKING_NAME = '{name}: revisando'
FOUND_NAME = '{name}: encontrado, {text}'
PROBLEM_NAME = '{name}: problema: {text}'
DENO_FOUND_NAME = 'deno: encontrado'
DENO_MISSING_NAME = 'deno: no encontrado. {text}'
PROGRAMS_MISSING = 'Faltan o no funcionan: {names}'
PROGRAMS_ALL_FOUND = 'Se encontraron los cuatro'
PROGRAMS_OLD = 'Se encontraron los cuatro. yt-dlp es {age}: actualízalo si fallan las descargas.'
VERSION_NEWEST = '{version} · versión más nueva'
VERSION_AGE_ELSEWHERE = '{version} · {age}. Actualízalo en la página Descargar: Más opciones → Actualizar yt-dlp'

# ----- Downloads -----
SIGN_IN = 'Usar la sesión del navegador'
SIGN_IN_TIP = 'Para videos que piden una cuenta. Primero inicia sesión en el sitio con ese navegador.'
SIGN_IN_NONE = 'Ninguno'
DOWNLOADS_AT_ONCE = 'Descargas al mismo tiempo'
DOWNLOADS_AT_ONCE_TIP = 'Cuántos enlaces se descargan al mismo tiempo (cada uno en orden).'

# ----- App -----
LANGUAGE = 'Idioma'
LANGUAGE_NOTE = 'Requiere reiniciar.'
LANGUAGE_RESTART = 'Reinicia Audio Multitool para usar {language}.'
FILES_AT_ONCE = 'Archivos procesados al mismo tiempo'
FILES_AT_ONCE_TIP = 'Automático usa la mitad de los hilos del procesador de esta computadora (de 2 a 8).'
AUTOMATIC = 'Automático ({count})'
STATUS_BAR = 'Barra de estado abajo'
SKIN = 'Tema'
GROUP_LAYOUT = 'Distribución de los botones'
LAYOUT_PAGES = {'player': 'Reproductor', 'downloader': 'Descargar', 'library': 'Biblioteca y etiquetas', 'converter': 'Convertir',
                'analyzer': 'BPM y tonalidad'}
LAYOUT_ALL_SAME = 'La misma en todas las páginas'
LAYOUT_ALL_DIFFERENT = 'Distinta en algunas páginas'
LAYOUT_ALL_WITHOUT = '{pages} conserva la Clásica: tiene demasiados botones para una barra.'
LAYOUT_CHOICES = {'classic': 'Clásica', 'top': 'Barra superior', 'bottom': 'Barra inferior', 'side': 'Columna lateral', 'minimal': 'Mínima'}
LAYOUT_NOTES = {
    'classic': 'Botones arriba y abajo de la lista.',
    'top': 'Todos los botones en una barra arriba.',
    'side': 'Botones en una columna junto a la lista.',
    'minimal': 'Solo los botones principales. Lo demás está en el menú “…”.'}
LAYOUT_NOTES_OWN = {
    'downloader.classic': 'Opciones arriba de la lista, botones abajo.',
    'downloader.minimal': 'Solo las opciones y Descargar. Lo demás está en el menú “…”.',
    'player.classic': 'Portada, botones de reproducción y ecualizador arriba de la lista.',
    'player.top': 'Ecualizador en la barra de arriba, portada más pequeña, más espacio para la lista.',
    'player.bottom': 'Portada arriba, botones de reproducción abajo.',
    'player.side': 'Portada, botones de reproducción y ecualizador junto a la lista.',
    'player.minimal': 'Solo la portada, los botones de reproducción y Agregar archivos. Lo demás está en el menú “…”.'}
COVER_PLACE = 'Portada en la página Reproductor'
COVER_PLACE_CHOICES = {'left': 'Izquierda', 'centre': 'Centro', 'right': 'Derecha'}
FOLDER_ROWS = 'Altura de las filas en la lista del Reproductor'
FOLDER_ROWS_CHOICES = {'compact': 'Compactas', 'roomy': 'Amplias'}
APPEARANCE = 'Apariencia'
APPEARANCE_CHOICES = {'system': 'Sistema', 'light': 'Claro', 'dark': 'Oscuro'}
ANIMATIONS = 'Animaciones'
ANIMATIONS_NAME = 'Usar animaciones'
REDUCED_MOTION = 'Tu computadora pide menos movimiento, así que nada se mueve.'
BRING_FORWARD = 'Traer la ventana al frente cuando abro una canción'
VISUALIZER = 'Visualizador junto a la portada'
VISUALIZER_NOTE = 'Necesita “Animaciones”.'
VISUALIZER_CHOICES = {'off': 'Apagado', 'bars': 'Barras', 'wave': 'Onda', 'dots': 'Puntos'}
VISUALIZER_COLOUR = 'Color del visualizador'
VISUALIZER_COLOURS = {'skin': 'Color del tema', 'cover': 'Colores de la portada', 'one': 'Un color', 'two': 'Degradado de dos colores'}
VISUALIZER_PICK = ('Elegir un color', 'Elegir el color exterior')
VISUALIZER_SPEED = 'Movimiento del visualizador'
VISUALIZER_SPEEDS = {'calm': 'Tranquilo', 'normal': 'Medio', 'lively': 'Animado'}
VISUALIZER_LOW = 'Misma altura junto a la portada'
VISUALIZER_PREVIEW = 'Vista previa del visualizador'
REOPEN_LIST = 'Volver a abrir la última lista del Reproductor al iniciar la app'
MEDIA_KEYS = 'Usar las teclas multimedia del teclado para el Reproductor'
TRAY = 'Seguir en la bandeja cuando cierro la ventana'
TRAY_NOTE = 'Para salir, usa el menú del ícono de la bandeja.'
NO_TRAY = 'Esta computadora no muestra una bandeja, así que la app no puede ocultarse ahí.'
START_MENU = 'Mostrar en el menú Inicio y en la búsqueda de Windows'
START_MENU_MOVED = 'El acceso directo del menú Inicio abre la app desde otro lugar. Enciende esto para que abra esta.'
START_MENU_FAILED = 'No se pudo cambiar el menú Inicio: {error}'
START_WITH_WINDOWS = 'Iniciar con Windows, oculta en la bandeja'
START_READ_FAILED = 'No se pudo leer la lista de inicio de Windows: {error}'
START_MOVED = 'Configurado para otra copia de la app. Apágalo y vuelve a encenderlo.'
START_SWITCHED_OFF = 'Desactivado en el Administrador de tareas → Aplicaciones de arranque. Actívalo ahí.'
START_CHANGE_FAILED = 'No se pudo cambiar la lista de inicio de Windows: {error}'
OPEN_WITH = 'Abrir archivos de audio con Audio Multitool'
BUTTON_REMOVE = 'Quitar'
REMOVE_TIP = 'Quita Audio Multitool de "Abrir con". Las otras apps no cambian.'
REMOVE_NAME = 'Quitar Audio Multitool de Abrir con'
BUTTON_SET_UP = 'Configurar'
SET_UP_TIP = 'Agrega Audio Multitool a "Abrir con" para archivos de audio (no videos).'
SET_UP_NAME = 'Configurar que los archivos de audio se abran con Audio Multitool'
OPEN_WITH_WINDOWS_ABOUT = 'La agrega a "Abrir con". Luego la eliges en Windows.'
OPEN_WITH_WINDOWS_DONE = ('Listo. Ahora haz clic derecho en un archivo de audio → Abrir con → Elegir otra aplicación → Audio Multitool '
                          '→ Siempre.')
OPEN_WITH_MOVED = 'Está configurado para otra carpeta u otro Python. Presiona Configurar de nuevo.'
OPEN_WITH_MAC_ABOUT = 'La agrega a "Abrir con". Luego la eliges en Finder.'
OPEN_WITH_MAC_DONE = ('Listo. Ahora selecciona un archivo de audio en Finder, presiona ⌘I, elige Audio Multitool en "Abrir con" y luego '
                      'Cambiar todo….')
RIGHT_CLICK = 'Menú del clic derecho'
RIGHT_CLICK_MORE = 'En el Explorador, en Mostrar más opciones.'
RIGHT_CLICK_ON = Plural('{count} activa', '{count} activas')
RIGHT_CLICK_OFF = 'Apagado'
RIGHT_CLICK_ALL_ON = 'Activar todas'
RIGHT_CLICK_ALL_OFF = 'Apagar todas'
RIGHT_CLICK_GROUP = 'Agruparlas en un submenú'
RIGHT_CLICK_GROUP_NOTE = 'Mientras no elijas: a partir de tres.'
RIGHT_CLICK_AGAIN = 'Corregir'
RIGHT_CLICK_MOVED = 'Configurado para otra copia de la app.'
RIGHT_CLICK_FAILED = 'No se pudo cambiar el menú del clic derecho: {error}'
OPEN_WITH_SETTING_UP = 'Configurando…'
OPEN_WITH_JOB = 'Configurar la apertura de archivos de audio'
OPEN_WITH_FAILED = 'No funcionó: {error}'
OPEN_WITH_REMOVED = 'Listo. Audio Multitool ya no aparece en "Abrir con". Las otras apps no cambiaron.'

# ----- Advanced → Run tests -----
RUN_TESTS = 'Ejecutar pruebas'
RUN_TESTS_NOTE = 'Tus archivos y tu configuración no se tocan.'
TEST = 'Prueba'
TEST_NAME = 'Qué pruebas ejecutar'
SUITES = {'All tools': 'Todas las herramientas', 'Download': 'Descargar', 'Library & Tags': 'Biblioteca y etiquetas',
          'Convert': 'Convertir', 'BPM & Key': 'BPM y tonalidad', 'Player': 'Reproductor',
          'App and shared parts': 'App y partes compartidas'}
ONLINE = 'Incluir pruebas en línea'
BUTTON_DETAILS = 'Detalles…'
DETAILS_TIP = 'Qué pruebas fallaron y por qué, como texto que puedes copiar.'
DETAILS_NAME = 'Detalles de los resultados de las pruebas'
TESTING = 'Probando {suite}… El avance se ve en la barra de abajo y en Actividad.'
TEST_JOB = 'Prueba: {suite}'
TESTS_PASSED = 'Todas las pruebas pasaron: {summary}'
TESTS_CANCELLED = 'Pruebas canceladas.'
TEST_RESULTS = 'Resultados de las pruebas'
TESTS_PACKAGED = ('Las pruebas automáticas se ejecutan en la versión de código fuente de la app (run.pyw con el .venv '
                  'del proyecto). Esta copia empaquetada se revisó automáticamente al crearla.')
TESTS_NOT_INSTALLED = ('Las herramientas de prueba no están instaladas. Instálalas con:\n'
                       'python -m pip install pytest pytest-qt')
UNKNOWN_SUITE = 'Conjunto de pruebas desconocido: {suite}'
TESTS_STARTING = 'Iniciando…'
TESTS_PASSED_COUNT = Plural('{count} correcta', '{count} correctas')
TESTS_FAILED_COUNT = Plural('{count} falló', '{count} fallaron')
TESTS_FINISHED_IN = 'terminó en {seconds} s'
TESTS_NONE = 'No se encontraron pruebas.'
TESTS_COULD_NOT_RUN = ('Las pruebas no pudieron ejecutarse (código de salida {code}). Los detalles están en Actividad → '
                       'Registro.')
LOG_TESTS_RUNNING = 'Ejecutando pruebas: {suite}'
LOG_TESTS_RUNNING_ONLINE = 'Ejecutando pruebas: {suite} (con pruebas en línea)'
LOG_TESTS_FINISHED = 'Pruebas terminadas: {summary}'

# ----- Activity (the job list, the technical log), the bottom bar and the pop-up message -----
CLOSE_ACTIVITY = 'Cerrar Actividad'
FULLSCREEN = 'Activar o quitar la pantalla completa'

# ----- the list of keyboard shortcuts (keys_window.py, v.8.10.0) -----
SHORTCUTS = 'Atajos de teclado'
SHORTCUTS_SETTING_NOTE = '{key} los abre desde cualquier lugar.'
SHORTCUTS_SHOW = 'Mostrar atajos'
SHORTCUTS_NOTE = 'Los atajos de una página funcionan mientras esa página está abierta.'
SHORTCUTS_COLUMNS = ('Qué hace', 'Teclas')
SHORTCUTS_EVERYWHERE = 'En toda la app'

ACTIVITY = 'Actividad'
ACTIVITY_TIP = 'Muestra todos los trabajos y el registro técnico.'
MESSAGE_TIP = 'Haz clic para abrir Actividad.'
COPY_MESSAGE = 'Copiar mensaje'
ACTIVITY_RUNNING = 'Actividad · {count} en curso'
ACTIVITY_WAITING = 'Actividad · {count} en espera'
ACTIVITY_BOTH = 'Actividad · {running} de {count} en curso'
ACTIVITY_SHOWN = ', mostrada'
ACTIVITY_HIDDEN = ', oculta'
TAB_JOBS = 'Trabajos'
TAB_LOG = 'Registro'
JOBS_COLUMNS = ('Trabajo', 'Estado', 'Progreso')
JOBS_NAME = 'Trabajos'
LOG_NAME = 'Registro técnico'
LOG_COPY = 'Copiar'
LOG_COPY_TIP = 'Copia todo el registro, para pegarlo en otro lugar.'
LOG_COPY_NAME = 'Copiar el registro'
LOG_COPIED = 'Copiado'
LOG_OPEN = 'Abrir archivo'
LOG_OPEN_TIP = 'Abre el archivo del registro ({path}).'
LOG_OPEN_NAME = 'Abrir el archivo del registro'
LOG_NO_FILE = 'Todavía no hay archivo de registro.'
JOB_TOOLS = {'Download': 'Descargar', 'Library': 'Biblioteca y etiquetas', 'Convert': 'Convertir',
             'BPM & Key': 'BPM y tonalidad', 'Player': 'Reproductor'}
JOB_TOOLTIP = '{tool}: {title}'
JOB_PROGRESS_NAME = 'Progreso de {title}'
JOB_CANCEL = 'Cancelar'
JOB_CANCEL_NAME = 'Cancelar el trabajo: {title}'
JOB_CANCEL_TIP = 'Cancelar: {title}'
JOB_STATUS = '{state} · {message}'
JOB_RUNNING_LINE = '{title} · {message}'
JOB_FAILED_LINE = '{title} falló: {message}'
JOB_DETAILS_TITLE = 'Detalles del trabajo'
JOB_OPEN_SETTINGS = 'Abrir Configuración'
CANCEL_ALL = 'Cancelar todo'
CANCEL_ALL_NAME = 'Cancelar todos los trabajos en curso'
CLEAR_FINISHED = 'Quitar terminados'
CLEAR_FINISHED_NAME = 'Quitar de la lista los trabajos terminados'

# ----- the window's own messages, the close question and the tray menu -----
TOOL_LOAD_FAILED = 'No se pudo cargar la herramienta “{name}”. Las demás herramientas siguen funcionando.'
SIDE_MENU = 'Menú lateral: nombres o solo iconos'
NAV_UNFOLD, NAV_FOLD = 'Mostrar lo que hay en {title}', 'Ocultar lo que hay en {title}'
SIDE_MENU_NARROWER = 'Mostrar solo los iconos'
SIDE_MENU_WIDER = 'Mostrar los nombres'
NAV_MORE = 'Más'
NAV_MORE_NAME = '{title}: {what}'
READY = 'Listo'
# Problemas con el archivo de ajustes (core.settings.Settings.problem), se muestran una vez después de iniciar
SETTINGS_DAMAGED = ('Tu archivo de ajustes estaba dañado, así que Audio Multitool inició con los ajustes estándar. '
                    'El archivo anterior se guardó como “{name}” en la misma carpeta.')
SETTINGS_DAMAGED_NOT_KEPT = ('Tu archivo de ajustes estaba dañado y no se pudo apartar, así que Audio Multitool inició '
                             'con los ajustes estándar y esta vez no guardará cambios. Cierra la app y revisa el '
                             'archivo “{name}”.')
SETTINGS_UNREADABLE = ('Tu archivo de ajustes no se pudo leer en este momento (quizá otro programa lo está usando), '
                       'así que Audio Multitool inició con los ajustes estándar y esta vez no guardará cambios. '
                       'Cierra la app y ábrela de nuevo.')
SETTINGS_WRONG_VALUES = 'Algunos ajustes tenían valores que no se pueden usar, así que se usan los estándar: {names}.'
SETTINGS_NOT_SAVED = ('No se pudieron guardar tus ajustes: quizá otro programa está usando el archivo de ajustes o el disco '
                      'está lleno. Siguen como los dejaste mientras la app esté abierta, y se intentará guardarlos de '
                      'nuevo con tu próximo cambio y cuando cierres la app.')
FILES_NO_TOOL = 'Esa herramienta no está disponible, así que no se agregaron los archivos.'
FILES_NOT_ADDED = 'No se pudieron agregar los archivos (el registro técnico en Actividad dice por qué).'
PLAYER_UNAVAILABLE_SONG = 'El Reproductor no está disponible, así que no se puede reproducir la canción.'
PLAYER_UNAVAILABLE_SONGS = 'El Reproductor no está disponible, así que no se pueden reproducir las canciones.'
# Una canción que la app estaba reemplazando cuando se detuvo (app/lostsongs.py)
LOST_TITLE = 'Una canción no está en su carpeta'
LOST_SUMMARY = Plural('“{name}” no está en su carpeta.', '{count} canciones no están en sus carpetas.')
LOST_WHY = ('Audio Multitool se detuvo (una falla, un corte de luz…) mientras ponía una versión modificada en lugar del '
            'original. La app no ha movido nada desde entonces; aquí está cada versión.')
LOST_SONG = ('{name}\n{folder}\n\nVersión anterior, como estaba antes:\n{old}\n\n'
             'Versión nueva, con los cambios y un nombre temporal:\n{new}')
LOST_OLD_IN_BIN = 'Búscala en la Papelera de reciclaje (Papelera en Mac)'
LOST_WHAT_NOW = ('Para recuperar una canción, cambia el nombre de su versión nueva por el nombre de la canción, o copia la '
                 'versión anterior a su carpeta. Este mensaje vuelve a salir cada vez que abres la app hasta que la canción '
                 'esté de nuevo en su carpeta. Si ya lo resolviste de otra forma, borra el archivo con el nombre temporal.')
CLOSE_QUESTION = Plural('Todavía hay {count} trabajo en curso. ¿Cancelarlo y cerrar?',
                        'Todavía hay {count} trabajos en curso. ¿Cancelarlos y cerrar?')
UNEXPECTED_ERROR = 'Error inesperado: {error} (detalles en Actividad → Registro)'
TRAY_SHOW = 'Mostrar Audio Multitool'
TRAY_QUIT = 'Salir'

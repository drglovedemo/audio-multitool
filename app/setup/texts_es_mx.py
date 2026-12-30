"""Spanish (Mexico) texts of ``app/setup/texts.py``: same names, same {fields}. Informal "tú"; glossary in
docs/translation.md.
"""
from core.language import Plural

# ----- the language step -----
LANGUAGE_TITLE = 'Idioma'
LANGUAGE_INTRO = 'Elige el idioma de Audio Multitool. Puedes cambiarlo después en Configuración → Aplicación.'

# ----- its second step: the skin (v.8.9.0; the cards: core/skinpicker.py) -----
LOOK_TITLE = 'Elige un tema'
LOOK_INTRO = 'Elige cómo se ve Audio Multitool. Puedes cambiarlo después en Configuración → Aplicación.'

# ----- its third step: the button layout (v.8.24.0); the names are those of Settings (app/texts.py) -----
LAYOUT_TITLE = 'Elige dónde van los botones'
LAYOUT_INTRO = ('Elige dónde van los botones en todas las páginas. En Configuración → Distribución de los botones cada página '
                'puede tener la suya.')
LAYOUT_NOTES = {'classic': 'Botones arriba y abajo de la lista.', 'top': 'Todos los botones en una barra arriba.',
                'side': 'Todos los botones en una columna junto a la lista.',
                'minimal': 'Solo los principales. Lo demás está en el menú “…”.'}

# ----- its fourth step: the options (v.8.18.0); their names are those of Settings (app/texts.py) -----
OPTIONS_TITLE = 'Elige tus opciones'
OPTIONS_INTRO = 'Activa lo que quieras. Puedes cambiar todo después en Configuración.'
START_MENU_NOTE = 'Si quieres guardar la carpeta de la app en otro lugar, muévela primero.'
TRAY_NOTE = 'Las canciones que abras después suenan de inmediato. Para cerrar la app: Salir en el menú del ícono de la bandeja.'
START_NOTE = 'Se abre oculta en la bandeja cuando inicias sesión.'
RIGHT_CLICK_NOTE = 'Para archivos de audio y carpetas en el Explorador, en Mostrar más opciones.'
REOPEN_NOTE = 'Tus canciones regresan donde las dejaste, en pausa.'
SAVE_ORIGINALS_NOTE = ('En Biblioteca y etiquetas. Las versiones anteriores van a la Papelera de reciclaje (Papelera en Mac). '
                       'Apagado: crea copias.')
OPEN_WITH_NOTE = 'Configurar agrega la app a "Abrir con". Luego tú la eliges para tus archivos.'

# ----- the setup window -----
WINDOW_TITLE = 'Configurar programas'
INTRO = ('Audio Multitool usa estos programas gratuitos. Instalar descarga cada uno de quien lo publica a la carpeta '
         'propia de la app; nada más cambia en esta computadora.')
UNIT_NAMES = {'ffmpeg': 'ffmpeg y ffprobe', 'yt-dlp': 'yt-dlp', 'deno': 'deno'}
PURPOSE = {'ffmpeg': 'Convierte, reproduce y analiza audio',
           'yt-dlp': 'Descarga de YouTube, SoundCloud y otros sitios',
           'deno': 'Ayuda a yt-dlp con YouTube'}
FROM = '{purpose} · de {publisher}'
PUBLISHERS = {"Gyan's GitHub releases": 'Gyan en GitHub', 'yt-dlp on GitHub': 'yt-dlp en GitHub',
              'Deno on GitHub': 'Deno en GitHub'}
STATUS_FOUND = 'Encontrado'
STATUS_INSTALLED = 'Instalado'
STATUS_MISSING = 'No encontrado'
STATUS_BROKEN = 'Encontrado, pero no arranca.'
STATUS_MISSING_MANUAL = 'No encontrado. {manual}'
STATUS_WAITING = 'Iniciando…'
STATUS_CANCELLED = 'Cancelado'
ALL_READY = 'Todos los programas están listos.'
BUTTON_INSTALL = 'Instalar'
BUTTON_REINSTALL = 'Reinstalar'
BUTTON_UPDATE = 'Actualizar'
BUTTON_TRY_AGAIN = 'Reintentar'
BUTTON_CANCEL = 'Cancelar'
BUTTON_INSTALL_ALL = 'Instalar todos'
BUTTON_CONTINUE = 'Continuar'
CONTINUE_TIP = 'Cierra esta ventana. Las instalaciones en curso siguen; Actividad las muestra.'
INSTALL_NAME = 'Instalar {unit}'
REINSTALL_NAME = 'Reinstalar {unit}'
UPDATE_NAME = 'Actualizar {unit}'
CANCEL_NAME = 'Cancelar la instalación de {unit}'
PROGRESS_NAME = 'Avance de {unit}'

# ----- installing by hand -----
MANUAL_MAC = 'Instálalo en Terminal con Homebrew: brew install {package}'
MANUAL_OTHER = 'Instálalo con el gestor de paquetes de esta computadora.'

# ----- progress -----
JOB_TITLE = 'Instalar {unit}'
JOB_TITLE_UPDATE = 'Actualizar {unit}'
STATUS_CONNECTING = 'Conectando…'
STATUS_DOWNLOADING = 'Descargando… {done} de {total} MB'
STATUS_DOWNLOADING_SIZE_UNKNOWN = 'Descargando… {done} MB'
STATUS_CHECKING = 'Revisando la descarga…'
STATUS_TESTING = 'Probando {program}…'
STATUS_PLACING = 'Instalando…'

# ----- Settings → Programs -----
RUN_SETUP_AGAIN = 'Repetir la configuración inicial'
RUN_SETUP_AGAIN_TIP = 'Elige el idioma, el tema, dónde van los botones y las opciones, mira qué programas se encontraron e instala los que faltan.'
INSTALL_TIP = 'Descarga {unit} de {publisher} a la carpeta de programas propia de la app.'
REINSTALL_TIP = ('Descarga {unit} de {publisher} otra vez. La copia que no funciona se reemplaza cuando la nueva ya está '
                 'revisada.')
UPDATE_TIP = ('Consigue la versión más nueva de {unit} de {publisher}. La copia propia de la app se reemplaza cuando la '
              'nueva ya está descargada y revisada.')
UPDATE_OTHER_TIP = ('Descarga la versión más nueva de {unit} de {publisher} a la carpeta de programas propia de la app. '
                    'La app usa entonces esa copia; la que ya está en esta computadora no cambia.')
DENO_VERSION = '{version} · ayuda a yt-dlp con YouTube'
DENO_FOUND = 'deno encontrado (ayuda a yt-dlp con YouTube)'
DENO_MISSING_INSTALL = 'deno no encontrado: las descargas de YouTube pueden fallar. Presiona Instalar.'
DENO_MISSING_MANUAL = 'deno no encontrado: las descargas de YouTube pueden fallar. Instálalo con: {command}'
BAR_MISSING = Plural('Falta: {names}. Instálalo en Configuración → Programas.',
                     'Faltan: {names}. Instálalos en Configuración → Programas.')
BAR_BROKEN = Plural('{names} no arranca. Instálalo de nuevo en Configuración → Programas.',
                    '{names} no arrancan. Instálalos de nuevo en Configuración → Programas.')

# ----- why an install failed -----
NOT_HERE = 'Audio Multitool no puede instalar {unit} en esta computadora. {manual}'
NO_CONNECTION = 'No se pudo conectar con {host} ({reason}). Revisa la conexión a internet e inténtalo de nuevo.'
NOT_SECURE = ('No se pudo comprobar que la conexión con {host} fuera segura, así que no se descargó nada. Revisa que '
              'la fecha y la hora de la computadora estén bien e inténtalo de nuevo.')
HTTP_ERROR = ('{host} respondió con un error ({code}). Inténtalo más tarde; si sigue pasando, quizá quien lo publica '
              'movió el archivo y hace falta una versión más nueva de Audio Multitool.')
MOVED = ('La dirección de descarga de {unit} ahora lleva a otro sitio ({host}), así que no se descargó nada. Quizá '
         'haga falta una versión más nueva de Audio Multitool.')
NOT_HTTPS = 'La descarga de {host} se mandó a una dirección que no es segura (no es https), así que se detuvo.'
TOO_BIG = 'La descarga de {unit} es mucho más grande de lo esperado, así que se detuvo.'
CUT_OFF = 'La descarga de {unit} se detuvo antes de terminar. Inténtalo de nuevo.'
NO_CHECKSUM = '{publisher} no publicó una suma de verificación para {file}, así que no se instaló.'
BAD_CHECKSUM = ('La descarga de {unit} no coincide con la suma de verificación que publicó {publisher}, así que no se '
                'instaló (quizá se dañó en el camino). Inténtalo de nuevo.')
BAD_ARCHIVE = 'La descarga de {unit} no es el archivo comprimido esperado ({problem}), así que no se instaló.'
ARCHIVE_DAMAGED = 'está dañado'
ARCHIVE_MISSING = '{file} no está dentro'
ARCHIVE_TWICE = '{file} está dentro más de una vez'
BAD_SIGNATURE = '{program} no está firmado por quien lo publica, así que no se instaló.'
DOES_NOT_RUN = '{program} se descargó pero no arranca en esta computadora, así que no se instaló: {output}'
NO_RELEASE_FILE = ('{publisher} no tiene un único archivo de versión con un nombre como {pattern}, así que no se '
                   'descargó nada.')
BUSY = ('{program} se está usando en este momento, así que se dejó como estaba. Espera a que terminen las descargas e '
        'inténtalo de nuevo.')
UPDATED = 'La versión más nueva de {unit} ya quedó instalada.'
ALREADY_NEWEST = 'La versión más nueva de {unit} ya está instalada.'
ALREADY_THERE = '{program} ya está en la carpeta de programas de la app ({folder}); se dejó como estaba.'

# ----- Activity → Log -----
LOG_SOURCE = 'Descargando {file} de {url}'
LOG_CHECKSUM_OK = '{file}: la suma de verificación coincide ({sha256})'
LOG_SIGNATURE_OK = '{program}: firmado por quien lo publica (equipo {team})'
LOG_RUNS = '{program} arranca: {version}'
LOG_PLACED = 'Se instaló {program} en {folder}'
LOG_ALREADY_NEWEST = '{program} ya es la versión más nueva: {version}'
LOG_NOT_PUT_BACK = ('No se pudo regresar la copia anterior de {program} a su lugar ({reason}). Está en {folder}; '
                    'presiona Instalar para conseguir una nueva.')
REASON_HTTP = 'error {code}'
REASON_CERTIFICATE = 'no se pudo comprobar su certificado'
REASON_CUT_OFF = 'la descarga se detuvo antes de terminar'
REASON_TIMED_OUT = 'se agotó el tiempo de espera de la conexión'
REASON_NO_NAME = 'no se pudo buscar la dirección: ¿esta computadora está conectada a internet?'
REASON_DROPPED = 'se cortó la conexión'
REASON_REFUSED = 'se rechazó la conexión'
REASON_NO_ANSWER = 'sin respuesta'
LOG_MIRROR = 'No se pudo conectar con {publisher} ({reason}); se descarga la misma versión desde {mirror}.'
LOG_NOTHING_TO_DO = 'Nada que instalar: {unit} ya se encontró.'
LOG_CLEARED_PATH = ('Se borró la ruta de {program} en Configuración ({path}), que ya no existe: ahora se usa la copia '
                    'propia de la app.')

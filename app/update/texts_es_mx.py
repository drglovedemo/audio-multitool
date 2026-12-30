"""Spanish (Mexico) texts of ``app/update/texts.py``: same names, same {fields}. Informal "tú"; glossary in
docs/translation.md.
"""

# ----- Settings → General → Updates -----
GROUP_TITLE = 'Actualizaciones'
THIS_VERSION = 'Esta copia: {version}'
SOURCE_COPY = ('Esta copia se ejecuta desde la carpeta del proyecto y se actualiza con git (git pull en esa carpeta), '
               'no desde aquí.')
NO_DOWNLOADS_HERE = 'No hay un Audio Multitool listo para esta computadora, así que aquí no puede actualizarse solo.'
BUTTON_CHECK = 'Buscar actualizaciones'
CHECK_TIP = 'Pregunta a GitHub si se publicó un Audio Multitool más nuevo.'

# ----- the two settings under it -----
EVERY = 'Buscar actualizaciones por su cuenta'
EVERY_NOTE = 'Cada cuánto busca la aplicación por su cuenta. “Buscar actualizaciones” siempre funciona.'
EVERY_CHOICES = {'start': 'Cada vez que se abre', 'day': 'Todos los días', 'week': 'Cada 7 días', 'month': 'Cada mes',
                 'never': 'Nunca'}
THEN = 'Cuando hay una actualización'
THEN_NOTE = ('“Prepararla” la descarga y la prueba en segundo plano, y luego te pide reiniciar. La aplicación nunca se reinicia '
             'sola.')
THEN_CHOICES = {'ready': 'Prepararla', 'tell': 'Solo avisarme'}

BUTTON_UPDATE = 'Actualizar'
UPDATE_TIP = ('Descarga la versión nueva, la revisa y prueba que arranque. Tu configuración, tus programas, tu música y '
              'tu carpeta de salida no se tocan.')
UPDATE_NAME = 'Actualizar a la versión {version}'
BUTTON_CANCEL = 'Cancelar'
CANCEL_NAME = 'Cancelar la actualización'
BUTTON_RESTART = 'Reiniciar ahora'
RESTART_TIP = 'Cierra Audio Multitool y abre la versión nueva.'
BUTTON_RELEASES = 'Abrir la página de versiones'
RELEASES_TIP = 'Muestra en GitHub todas las versiones publicadas, para descargar una a mano.'
NOTES_NAME = 'Novedades de la versión {version}'

STATUS_CHECKING = 'Buscando…'
STATUS_NEWEST = 'Esta es la versión más nueva (revisado el {when}).'
STATUS_AVAILABLE = 'Hay una versión {version} disponible.'
STATUS_CHECK_FAILED = 'No se pudo buscar actualizaciones: {reason}'
STATUS_CANCELLED = 'Actualización cancelada. No se cambió nada.'
STATUS_FAILED = 'La actualización se detuvo y no se cambió nada: {reason}'
STATUS_READY = 'La versión {version} está descargada y probada. Presiona Reiniciar ahora para terminar de actualizar.'
STATUS_UPDATED = 'Se actualizó de la versión {old} a la {new}.'
STATUS_NOT_FINISHED = 'La actualización a la versión {new} no terminó: {reason}'
WHEN = '{day} de {month}, {time}'
MONTHS = ('enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre',
          'noviembre', 'diciembre')

# ----- the update job -----
JOB_TITLE = 'Actualizar a la versión {version}'
STEP_CONNECTING = 'Conectando…'
STEP_DOWNLOADING = 'Descargando… {done} de {total} MB'
STEP_DOWNLOADING_SIZE_UNKNOWN = 'Descargando… {done} MB'
STEP_CHECKING = 'Revisando la descarga…'
STEP_UNPACKING = 'Descomprimiendo…'
STEP_TESTING = 'Probando la versión nueva…'
STEP_READY = 'Lista: presiona Reiniciar ahora para terminar'

# ----- the restart question -----
RESTART_TITLE = 'Actualización lista'
RESTART_QUESTION = ('La versión {version} está descargada y probada. ¿Reiniciar para terminar de actualizar?\n\n'
                    'Audio Multitool se cierra y se vuelve a abrir en unos segundos. Si algo sale mal, se regresa la '
                    'versión {old}.')
BUTTON_LATER = 'Más tarde'
STRIP_READY = 'La versión {version} está lista. Reinicia cuando te convenga.'
LATER_TIP = 'Reiniciar ahora se queda en Configuración → General → Actualizaciones.'

# ----- the bottom bar -----
NOTE_AVAILABLE = 'Nueva versión {version}'
NOTE_READY = 'La versión {version} está lista'
NOTE_UPDATED = 'Actualizado a {version}'
NOTE_NOT_FINISHED = 'Actualización a {version} sin terminar'
NOTE_TIP = 'Abre Configuración → General.'

# ----- why an update cannot start or stopped -----
NOT_WRITABLE = ('Audio Multitool no puede reemplazarse a sí mismo en {folder} ({reason}). Mejor descarga la versión '
                'nueva desde la página de versiones.')
TRANSLOCATED = ('macOS ejecuta esta copia desde un lugar temporal de solo lectura porque se abrió donde se descargó. '
                'Mueve Audio Multitool a Aplicaciones, ábrelo desde ahí y luego actualiza.')
NOT_A_LIST = 'La respuesta de GitHub no era una lista de versiones'
NOT_GITHUB = 'La dirección de descarga no está en la página de GitHub de la app ({url}), así que no se descargó nada.'
NO_CHECKSUM = 'GitHub no muestra una suma de verificación para {file}, así que no se descargó.'
BAD_CHECKSUM = ('La descarga no coincide con la suma de verificación que GitHub muestra para {file} (quizá se dañó en '
                'el camino). Inténtalo de nuevo.')
BAD_ARCHIVE = 'La descarga no es el zip esperado ({problem}).'
ARCHIVE_DAMAGED = 'está dañado'
ARCHIVE_UNSAFE = 'tiene un archivo fuera de su carpeta: {name}'
ARCHIVE_TOO_BIG = 'al descomprimirse ocupa mucho más de lo esperado'
ARCHIVE_NO_APP = '{name} no está dentro'
UNPACK_FAILED = 'No se pudo descomprimir la descarga: {reason}'
NOT_SIGNED = 'La firma de la versión nueva no es válida ({reason}), así que no se usó.'
CHECK_FAILED = 'La versión nueva no pasó su prueba de arranque: {problem}'
CHECK_NO_REPORT = 'se cerró sin avisar (código de salida {code}). {output}'
CHECK_TOO_SLOW = 'no se abrió en {seconds} segundos'
CHECK_WRONG_VERSION = 'dice que es la versión {found}, no la {expected}'
CHECK_PARTS_MISSING = 'no se pudieron cargar partes de ella ({names})'
HELPER_FAILED = 'No se pudo iniciar el paso final ({reason}). No se cambió nada.'
HELPER_ENDED = 'terminó de inmediato, código {code}'

# ----- what the finishing step reports -----
RESULTS = {
    'ok': 'Terminado.',
    'unconfirmed': ('La versión nueva está en su lugar, pero no confirmó que arrancó. La versión anterior se guardó en '
                    '{kept}; se borra en un inicio posterior.'),
    'not-closed': 'Audio Multitool no se cerró en un minuto, así que no se cambió nada.',
    'in-use': ('Otro programa seguía usando la carpeta de la app (un antivirus o una ventana abierta), así que no se '
               'cambió nada. Ciérralo e inténtalo de nuevo.'),
    'move-new': 'No se pudo poner la versión nueva en su lugar, así que se regresó la versión {old}.',
    'did-not-start': 'La versión nueva no arrancó, así que se regresó la versión {old}.',
    'rollback-failed': ('La versión nueva no arrancó y la anterior no se pudo regresar sola. La versión {old} está en '
                        '{kept}: muévela a mano de vuelta a {folder}.'),
    'error': ('El paso final tuvo un problema inesperado, así que se conservó la versión {old}. Los detalles están en '
              'Actividad → Registro.'),
}
RESULT_UNKNOWN = 'El paso final terminó de forma inesperada ({code}).'

# ----- Activity → Log -----
LOG_CHECKED = 'Actualizaciones: la versión publicada más nueva es {newest}; esta es {current}.'
LOG_NOTHING_NEWER = 'Actualizaciones: no hay una versión más nueva para esta computadora (esta es {current}).'
LOG_CHECK_FAILED = 'Actualizaciones: no se pudo buscar ({reason}).'
LOG_LATER = 'Actualizaciones: no se pudo preparar la versión {version} en segundo plano ({reason}). La próxima búsqueda lo intenta de nuevo.'
LOG_ONLY_TOLD = 'Actualizaciones: hay una versión {version}, pero no se puede instalar desde aquí: {reason}'
LOG_SOURCE = 'Descargando {file} de {url}'
LOG_RETRY = 'Actualizaciones: no se pudo conectar con GitHub ({reason}); se reintenta en {seconds} s.'
LOG_GAVE_UP = 'Actualizaciones: no se pudo conectar con GitHub ({reason}); se dejó de intentar tras {tries} intentos.'
LOG_TEST_SOURCE = ('Actualizaciones: se usan las versiones de prueba de {folder} (AUDIO_MULTITOOL_UPDATE_SOURCE), no '
                   'GitHub.')
LOG_CHECKSUM_OK = '{file}: la suma de verificación coincide ({sha256})'
LOG_SIGNATURE_OK = 'La firma de la versión nueva es válida.'
LOG_TEST_OK = 'La versión {version} arrancó y cargó {modules} partes en un arranque de prueba ({seconds:.1f} s).'
LOG_READY = 'La versión {version} está lista en {folder}.'
LOG_READY_EARLIER = 'Actualizaciones: la versión {version} ya se había descargado y probado; está lista en {folder}.'
LOG_READY_CHANGED = ('Actualizaciones: la versión {version} ya estaba lista en {folder}, pero sus archivos ya no son los que '
                     'se probaron, así que no se usa.')
LOG_NOT_REMEMBERED = ('Actualizaciones: no se pudo anotar que esta versión está lista ({reason}); la próxima vez se '
                      'descarga de nuevo.')
LOG_HELPER = ('Se inició el paso final ({script}); reemplaza {folder} en cuanto Audio Multitool se cierre.')
LOG_RESULT = 'Actualización de {old} a {new}: {message}'
LOG_HELPER_LINE = '  {line}'
LOG_SWEPT = 'Actualizaciones: se borró {folder}, que quedó de una actualización anterior.'

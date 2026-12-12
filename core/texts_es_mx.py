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
A_FILE = 'un archivo'
A_TEMPORARY_FILE = 'un archivo temporal en {folder}'

# ----- core.proc -----
PATH_GONE = '{name}: la ruta indicada en Configuración no existe: {path}'
NOT_FOUND = ('No se encontró {name}. Instálalo en Configuración → Programas, o indica ahí su ruta completa.')
CANNOT_START = 'No se puede iniciar {program}: {reason}'
TOO_SLOW = '{program} tardó más de {seconds} s y se detuvo.'
FAILED = '{program} falló (código de salida {code}): {output}'

# ----- core.widgets -----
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

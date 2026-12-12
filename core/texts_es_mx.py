"""Spanish (Mexico) texts of ``core/texts.py``: same names, same {fields}. Informal "tú"; glossary in
docs/translation.md.
"""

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

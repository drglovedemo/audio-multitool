"""The sound engine's texts in Spanish (Mexico)."""
STREAM_PROBLEMS = {
    'missing': 'no se encontró (se movió o se borró).',
    'permission': 'no se pudo abrir: la app no tiene permiso para leerlo.',
    'invalid': 'no se pudo reproducir: está dañado o no es un archivo de sonido.',
    'silent': 'no se pudo reproducir: no tiene sonido.',
    'io': 'se detuvo: ya no se pudo leer el archivo (¿se desconectó su unidad?).',
}
STREAM_NAMED = '“{name}” {words}'
STREAM_UNPLAYABLE = '“{name}” no se pudo reproducir.'
STREAM_SAID = ' ffmpeg dijo: {detail}'
STREAM_FAILED = '“{name}” no se pudo reproducir: {error}'
NO_SCIPY = ('El ecualizador no pudo iniciar porque el paquete “scipy” no está instalado. Vuelve a instalar los '
            'requisitos de la app (mira el README), o apaga el ecualizador.')
NO_OUTPUT = ('No se encontró ninguna salida de sonido. Conecta bocinas o audífonos, o elige una salida de sonido en '
             'la configuración de sonido de tu computadora, y vuelve a presionar Reproducir.')
DISCONNECTED = ('La salida de sonido “{name}” se desconectó y no se encontró otra. La reproducción está en pausa: '
                'conecta bocinas o audífonos y presiona Reproducir.')
NOT_RESPONDING = ('La salida de sonido “{name}” dejó de funcionar. La reproducción está en pausa: presiona '
                  'Reproducir para intentarlo otra vez, o elige otra salida en la configuración de sonido de tu '
                  'computadora.')
EMPTY = '“{name}” no se pudo reproducir: no tiene sonido.'
CHOSEN_MISSING = ('La salida de sonido “{name}” no está conectada, así que el Reproductor usa “{using}” por ahora. '
                  'Vuelve a “{name}” cuando se conecte de nuevo.')
CHOSEN_BUSY = ('No se pudo abrir la salida de sonido “{name}” (puede que otra app la use sola), así que el Reproductor '
               'usa “{using}” por ahora y vuelve a intentar con “{name}” más tarde.')
CHOSEN_BACK = 'El Reproductor vuelve a sonar en “{name}”.'
OUTPUT_COULD_NOT_OPEN = ('No se pudo abrir la salida de sonido “{name}”. Elige otra salida en la configuración de '
                         'sonido de tu computadora y vuelve a presionar Reproducir.')

"""Joins a folder of pictures into contact sheets (development tool).  python design/contact_sheet.py DIR [--cols 3] [--tile 560]"""
import sys
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

app = QGuiApplication(sys.argv[:1])
folder = Path(sys.argv[1])
cols = int(sys.argv[sys.argv.index('--cols') + 1]) if '--cols' in sys.argv else 3
tile = int(sys.argv[sys.argv.index('--tile') + 1]) if '--tile' in sys.argv else 560
per = int(sys.argv[sys.argv.index('--per') + 1]) if '--per' in sys.argv else 12
files = sorted(p for p in folder.glob('*.png') if not p.name.startswith('sheet'))
for number, start in enumerate(range(0, len(files), per), 1):
    group = files[start:start + per]
    images = [QImage(str(p)).scaledToWidth(tile, Qt.TransformationMode.SmoothTransformation) for p in group]
    rows = (len(images) + cols - 1) // cols
    height = max(i.height() for i in images) + 22
    sheet = QImage(cols * (tile + 8) + 8, rows * (height + 8) + 8, QImage.Format.Format_RGB32)
    sheet.fill(QColor('#777777'))
    painter = QPainter(sheet)
    for n, (path, image) in enumerate(zip(group, images)):
        x, y = 8 + (n % cols) * (tile + 8), 8 + (n // cols) * (height + 8)
        painter.setPen(QColor('white'))
        painter.drawText(x, y + 14, path.stem)
        painter.drawImage(x, y + 20, image)
    painter.end()
    sheet.save(str(folder / f'sheet{number}.png'))
print('sheets in', folder)

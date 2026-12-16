"""Joins the dark-tile pictures into one sheet (design/dark-tile/style-tile-dark.png). Qt only, hidden."""
import sys
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
ROOT = Path(__file__).resolve().parent
src = Path(sys.argv[1]); out = ROOT / 'dark-tile'; out.mkdir(exist_ok=True)
app = QGuiApplication(sys.argv[:1])
names = ['app-settings-top', 'library-edits', 'player-playing', 'gallery']
imgs = [QImage(str(src / f'{n}.png')) for n in names]
w, h, g = 1280, 800, 24
sheet = QImage(2 * w + 3 * g, 2 * h + 3 * g, QImage.Format.Format_RGB32)
sheet.fill(QColor('#0b0c0d'))
p = QPainter(sheet)
for i, im in enumerate(imgs):
    im = im.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    p.drawImage(g + (i % 2) * (w + g), g + (i // 2) * (h + g), im)
p.end()
sheet.save(str(out / 'style-tile-dark.png'))
for n in names:
    QImage(str(src / f'{n}.png')).save(str(out / f'{n}.png'))
print('ok')

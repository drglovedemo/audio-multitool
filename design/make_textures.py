"""Draws the skins' textures (assets/skins/*.png): our own pixels, no outside picture. Jukebox's brushed metal, Two-ink
print's paper and printed dots, Tracker 87's drag bars.

    python design/make_textures.py
"""
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter

OUT = Path(__file__).resolve().parent.parent / 'assets' / 'skins'
SIZE = 512


def brushed(name: str, base: tuple[int, int, int], strength: float):
    """Fine horizontal scratches: noise smeared along each row; it repeats without a seam."""
    noise = np.random.default_rng(1998).normal(size=(SIZE, SIZE))
    spectrum = np.fft.rfft(noise, axis=1)
    spectrum *= np.exp(-np.arange(spectrum.shape[1]) / 5.0)
    streaks = np.fft.irfft(spectrum, n=SIZE, axis=1)
    streaks = np.clip(streaks / streaks.std(), -2.2, 2.2) * strength
    pixels = np.clip(np.array(base)[None, None, :] + streaks[:, :, None], 0, 255).astype(np.uint8)
    image = QImage(pixels.tobytes(), SIZE, SIZE, SIZE * 3, QImage.Format.Format_RGB888)
    image.save(str(OUT / name), 'PNG')


def paper(name: str, base: tuple[int, int, int], strength: float, size: int = 256):
    """Uncoated paper: fine grain over soft clouds; it repeats without a seam."""
    def noise(seed: int, blur: float):
        spectrum = np.fft.fft2(np.random.default_rng(seed).normal(size=(size, size)))
        away = np.fft.fftfreq(size)[:, None] ** 2 + np.fft.fftfreq(size)[None, :] ** 2
        grain = np.fft.ifft2(spectrum * np.exp(-away * blur ** 2 * 20)).real
        return grain / grain.std()
    grain = noise(9, 0.5) * strength + noise(13, 18) * strength / 2
    pixels = np.clip(np.array(base)[None, None, :] + grain[:, :, None], 0, 255).astype(np.uint8)
    QImage(pixels.tobytes(), size, size, size * 3, QImage.Format.Format_RGB888).save(str(OUT / name), 'PNG')


def halftone(name: str, ink: str, width: int = 420, height: int = 620, pitch: float = 8, solid: int = 64):
    """Printed dots that grow towards the foot, which is solid ink (the Settings button's words lie there)."""
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(ink))
    step, end = pitch * 2 ** 0.5 / 2, height - solid
    painter.fillRect(QRectF(0, end, width, solid), QColor(ink))
    for row in range(int(end / step) + 2):
        radius = max(0.0, (row * step / end - 0.12) / 0.88) ** 1.15 * pitch * 0.74
        for column in range(int(width / (2 * step)) + 2):
            if radius > 0.35:
                painter.drawEllipse(QPointF((column * 2 + row % 2) * step, row * step), radius, radius)
    painter.end()
    image.save(str(OUT / name), 'PNG')


def drag_bar(name: str, ground: str, bars: list[tuple[int, int, str]]):
    """A slice of the title bar (32 px high), repeated sideways: (top, height, colour) on ``ground``."""
    image = QImage(8, 32, QImage.Format.Format_RGB32)
    image.fill(QColor(ground))
    painter = QPainter(image)
    for top, height, colour in bars:
        painter.fillRect(0, top, 8, height, QColor(colour))
    painter.end()
    image.save(str(OUT / name), 'PNG')


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    brushed('brushed-light.png', (201, 201, 203), 3.2)
    brushed('brushed-dark.png', (54, 56, 59), 2.2)
    paper('riso-light.png', (244, 239, 227), 1.3)
    paper('riso-dark.png', (11, 22, 80), 1.6)
    halftone('halftone-light.png', '#ff48b0')
    halftone('halftone-dark.png', '#a81d73')
    drag_bar('drag-light.png', '#6688bb', [(0, 1, '#ffffff'), (31, 1, '#000000')])
    drag_bar('drag-dark.png', '#ffffff', [(8, 5, '#0055aa'), (19, 5, '#0055aa')])

"""Draws the Jukebox skin's brushed metal (assets/skins/brushed-*.png): our own pixels, no outside picture.

    python design/make_textures.py
"""
from pathlib import Path

import numpy as np
from PySide6.QtGui import QImage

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


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    brushed('brushed-light.png', (201, 201, 203), 3.2)
    brushed('brushed-dark.png', (54, 56, 59), 2.2)

"""Two or three colours of a cover that can be seen on the page's ground (v.8.37.0): for the visualizer's "Cover colors"."""
from __future__ import annotations

import colorsys
import math

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage

SIDE = 40                       # px: the cover is looked at this small
HUES = 18                       # the colour circle in this many parts
SHADES = 3                      # and each of those by how bright it is
MOST = 3                        # colours
APART = 0.30                    # how different two of them are, at least (0-1.7: red, green and blue together)
LEAST_SHARE = 0.03              # of all the colour in the cover: less than this is not one of its colours
READABLE = 3.6                  # contrast with the ground, at least
COLOURFUL = 45                  # below this a cover counts as black and white
GREYS_ON_DARK, GREYS_ON_LIGHT = (0.95, 0.72, 0.50), (0.10, 0.30, 0.45)

Colour = tuple[float, float, float]         # red, green, blue: 0-1


def luminance(colour: Colour) -> float:
    red, green, blue = (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in colour)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def readable(colour: Colour, ground: Colour, least: float = READABLE) -> Colour:
    """The colour, made lighter on a dark ground (or darker on a light one) until it stands out from it."""
    hue, light, full = colorsys.rgb_to_hls(*colour)
    back = luminance(ground)
    step = 0.02 if back < 0.2 else -0.02
    for _ in range(50):
        own = luminance(colour)
        if (max(own, back) + 0.05) / (min(own, back) + 0.05) >= least:
            break
        light = min(1.0, max(0.0, light + step))
        colour = colorsys.hls_to_rgb(hue, light, full)
    return colour


def of_cover(image: QImage, ground: QColor) -> list[Colour]:
    """The colours that say most in the cover, the strongest first; greys for one without colour; [] without a cover."""
    if image is None or image.isNull():
        return []
    back = ground.getRgbF()[:3]
    dark = luminance(back) < 0.2
    small = image.scaled(SIDE, SIDE, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    data = bytes(small.convertToFormat(QImage.Format.Format_RGBX8888).constBits())
    parts: dict[tuple[int, int], list[float]] = {}
    for at in range(0, len(data), 4):
        red, green, blue = data[at] / 255, data[at + 1] / 255, data[at + 2] / 255
        hue, full, bright = colorsys.rgb_to_hsv(red, green, blue)
        if full > 0.18 and bright > 0.12:
            weight = full ** 1.3 * bright ** 0.8
            part = parts.setdefault((int(hue * HUES) % HUES, min(int(bright * SHADES), SHADES - 1)), [0.0, 0.0, 0.0, 0.0])
            for number, value in enumerate((1, red, green, blue)):
                part[number] += value * weight
    total = sum(part[0] for part in parts.values())
    if total < COLOURFUL:
        return [readable((grey,) * 3, back) for grey in (GREYS_ON_DARK if dark else GREYS_ON_LIGHT)]
    found: list[Colour] = []
    for weight, *sums in sorted(parts.values(), reverse=True):
        if len(found) == MOST or found and weight < LEAST_SHARE * total:
            break
        hue, full, bright = colorsys.rgb_to_hsv(*(value / weight for value in sums))
        colour = readable(colorsys.hsv_to_rgb(hue, min(1.0, full * 1.2), max(bright, 0.75) if dark else bright), back)
        if all(math.dist(colour, one) >= APART for one in found):
            found.append(colour)
    if len(found) == 1:                         # one colour alone: a neighbour of it makes the gradient
        hue, light, full = colorsys.rgb_to_hls(*found[0])
        light = min(0.85, light + 0.15) if dark else light * 0.7
        found.append(readable(colorsys.hls_to_rgb((hue + 0.05) % 1, light, full), back))
    return found

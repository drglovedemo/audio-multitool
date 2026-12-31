"""Download's part of the guided tour (``core/tour.py``)."""
from __future__ import annotations

from core.tour import Step, spots

from . import texts


def steps(page) -> list[Step]:
    return [Step(texts.TOUR_TITLE, texts.TOUR_TEXT.format(download=texts.DOWNLOAD), lambda: spots(page.urls, page.download))]

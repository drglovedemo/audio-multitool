"""Library & Tags' part of the guided tour (``core/tour.py``)."""
from __future__ import annotations

from core.tour import Step

from . import texts


def steps(page) -> list[Step]:
    return [Step(texts.TOUR_TITLE, texts.TOUR_TEXT, lambda: page.buttons.spots(page.add_files_button, page.add_folder_button))]

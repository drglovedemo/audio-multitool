"""Convert's part of the guided tour (``core/tour.py``)."""
from __future__ import annotations

from core.tour import Step, spots

from . import texts


def steps(page) -> list[Step]:
    return [Step(texts.TOUR_TITLE, texts.TOUR_TEXT.format(convert=texts.CONVERT), lambda: [
        *page.buttons.spots(page.add_files_button, page.add_folder_button), *spots(page.fields['preset'][0])])]

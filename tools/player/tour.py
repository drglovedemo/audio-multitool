"""The Player's part of the guided tour (``core/tour.py``)."""
from __future__ import annotations

from core.tour import Spot, Step, spots

from . import texts


def _adding(page) -> list[Spot]:
    """Add files and Add folder; in the Minimal layout the "…" button has the second."""
    if page.add_folder_button.isVisibleTo(page):
        return spots(page.add_files_button, page.add_folder_button)
    return [Spot(page.add_files_button), Spot(page.more_button, in_menu=texts.ADD_FOLDER)]


def steps(page) -> list[Step]:
    return [Step(texts.TOUR_TITLE, texts.TOUR_TEXT.format(add=texts.ADD_FOLDER), lambda: _adding(page))]


def first_action(page) -> Step:
    """What the tour of the app ends on: the one thing to do now."""
    return Step(texts.TOUR_FIRST_TITLE, texts.TOUR_FIRST_TEXT.format(add=texts.ADD_FOLDER), lambda: _adding(page)[1:])

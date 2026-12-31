"""Scenes of the guided tours (app/tour): one picture per step, ``tour-app-1`` … and ``tour-dj-1`` …"""
from __future__ import annotations

APP_STEPS, DJ_STEPS = 9, 15


def _step(key: str, number: int):
    """Step ``number`` (from 1), reached with Next as a person does."""
    def scene(window, temp):
        from PySide6.QtWidgets import QApplication
        tours = window.ctx.tours
        tours.close()
        window.bottom_bar.show_message('Ready')
        window.show_tool('player')
        QApplication.processEvents()
        tours.start(key)
        for _ in range(number - 1):
            tours.guide.next()
    return scene


SCENES = {f'tour-app-{n}': _step('app', n) for n in range(1, APP_STEPS + 1)}
SCENES |= {f'tour-dj-{n}': _step('analyzer', n) for n in range(1, DJ_STEPS + 1)}

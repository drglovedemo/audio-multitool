"""The guided tours of BPM & Key (``core/tour.py``): its step in the tour of the app, and the tour of DJ sets, which shows a made-up
example (``tour_example.py``). The person's own songs and set are not touched, so it can run during an analysis too."""
from __future__ import annotations

from PySide6.QtCore import QPoint

from core import safety
from core.tour import Spot, Step, Tour, cells, spots

from . import texts
from .setview import TOUR_KEY


def steps(page) -> list[Step]:
    return [Step(texts.TOUR_TITLE, texts.TOUR_TEXT.format(add=texts.ADD_FILES), lambda: page.buttons.spots(
        page.add_files_button, page.add_folder_button), offer=TOUR_KEY)]


def tour(page) -> Tour:
    from .setrows import BPM, CHANGE, ENERGY, NUMBER, SONG
    from .tour_example import ASIDE, HARD, PINNED, UNSURE, Example
    from .ui import BPM as LIST_BPM
    from .ui import CAMELOT, FILE, KEY, NOTES
    example = Example(page)

    def on_list(*names: str):
        return lambda: example.tab.buttons.spots(*(getattr(example.tab, name) for name in names))

    def on_set(*names: str):
        return lambda: example.view.buttons.spots(*(getattr(example.view, name) for name in names))

    def values() -> list[Spot]:
        table = example.tab.table
        return cells(table, table.songs(), (LIST_BPM, KEY, CAMELOT))

    def unsure() -> list[Spot]:
        return [*cells(example.tab.table, [example.row(UNSURE)], (FILE, LIST_BPM, KEY, CAMELOT, NOTES)),
                *example.tab.buttons.spots(example.tab.range_box.parentWidget())]

    def orders() -> list[Spot]:
        return [*on_set('shape_box')(), *cells(example.view.table, example.placed(), (ENERGY,))]

    def hint() -> list[Spot]:
        view = example.view
        line = view.hint_sign.geometry().united(view.hint.geometry())
        return [Spot(view, line), *cells(view.table, [example.placed()[UNSURE]], (BPM,)), *on_set('order_button')()]

    def offers() -> list[Spot]:
        """The Swap panel down to its last song: in a small window the whole of it would leave the card no room."""
        panel = example.view.panel
        part = panel.rect()
        if panel.buttons:
            part.setBottom(min(part.bottom(), panel.buttons[-1].mapTo(panel, QPoint(0, panel.buttons[-1].height() + 8)).y()))
        beside = example.view.table.isVisibleTo(example.view)       # else the panel has the list's place, and the card needs the rest
        if not beside:
            part.setTop(panel.area.y())
        return [Spot(panel, part), *(on_set('swap_button')() if beside else [])]

    def moved() -> list[Spot]:
        return [*cells(example.view.table, [example.placed()[PINNED]], (NUMBER, SONG)), *on_set('pin_button', 'undo_button')()]

    def aside() -> list[Spot]:
        table = example.view.table
        rows = [table.topLevelItem(n) for n in range(table.placed, table.topLevelItemCount())]
        return cells(table, rows, range(table.columnCount())) or spots(example.view.aside)

    change = texts.CHANGE_WORDS
    return Tour([
        Step(texts.TOUR_ADD_TITLE, texts.TOUR_ADD_TEXT, on_list('add_files_button', 'add_folder_button'), example.songs),
        Step(texts.TOUR_KEY_TITLE, texts.TOUR_KEY_TEXT, values, example.songs),
        Step(texts.TOUR_UNSURE_TITLE, texts.TOUR_UNSURE_TEXT.format(range=texts.RANGE_LABEL), unsure, example.songs),
        Step(texts.TOUR_MIX_TITLE, texts.TOUR_MIX_TEXT.format(mix=texts.MIX_MENU), lambda: spots(example.tab.mix_bar),
             lambda: example.songs(mix=True)),
        Step(texts.TOUR_MAKE_TITLE, texts.TOUR_MAKE_TEXT, on_list('set_button'), example.songs),
        Step(texts.TOUR_ORDER_TITLE, texts.TOUR_ORDER_TEXT.format(**texts.SHAPES), orders, example.set),
        Step(texts.TOUR_CHANGES_TITLE, texts.TOUR_CHANGES_TEXT.format(**{key: change[key] for key in ('good', 'possible', 'hard')}),
             lambda: cells(example.view.table, example.placed(), (CHANGE,)), example.set),
        Step(texts.TOUR_HINT_TITLE, texts.TOUR_HINT_TEXT.format(order=texts.SET_ORDER), hint, example.set),
        Step(texts.TOUR_SWAP_TITLE, texts.TOUR_SWAP_TEXT.format(swap=texts.SET_SWAP),
             offers, lambda: example.set(select=HARD, swap=True, decided=True)),
        Step(texts.TOUR_MOVE_TITLE, texts.TOUR_MOVE_TEXT.format(pin=texts.SET_PIN, order=texts.SET_ORDER, undo=texts.SET_UNDO), moved,
             lambda: example.set(select=PINNED + 1, pinned=True, decided=True)),
        Step(texts.TOUR_ASIDE_TITLE, texts.TOUR_ASIDE_TEXT, aside, lambda: example.set(decided=True, select=ASIDE)),
        Step(texts.TOUR_LATER_TITLE, texts.TOUR_LATER_TEXT.format(add=texts.SET_MENU_ADD), on_set('back_button'),
             lambda: example.set(decided=True)),
        Step(texts.TOUR_HEAR_TITLE, texts.TOUR_HEAR_TEXT.format(listen=texts.LISTEN, play=texts.SET_PLAY),
             on_set('listen_button', 'play_button'), lambda: example.set(select=0, decided=True)),
        Step(texts.TOUR_SAVE_TITLE, texts.TOUR_SAVE_TEXT.format(save=texts.SAVE_SET, folder=safety.DJ_SETS, saved=texts.SAVED_SETS),
             on_set('save_button', 'saved_button'), lambda: example.set(decided=True)),
        Step(texts.TOUR_TAGS_TITLE, texts.TOUR_TAGS_TEXT, on_list('tags_button'), example.songs),
    ], note=texts.TOUR_EXAMPLE, begin=example.begin, end=example.end)

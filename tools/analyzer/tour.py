"""The guided tours of BPM & Key (``core/tour.py``): its step in the tour of the app, and the tour of DJ sets, which shows a made-up
example (``tour_example.py``). The person's own songs and set are not touched, so it can run during an analysis too."""
from __future__ import annotations

from PySide6.QtCore import QRect

from core import safety
from core.tour import Spot, Step, Tour, cells, spots

from . import texts
from .setview import TOUR_KEY

LINKS = 240         # px of the changes' width that is lit: their first words, so the card has room beside them


def steps(page) -> list[Step]:
    return [Step(texts.TOUR_TITLE, texts.TOUR_TEXT.format(add=texts.ADD_FILES), lambda: page.buttons.spots(
        page.add_files_button, page.add_folder_button), offer=TOUR_KEY)]


def tour(page) -> Tour:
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
        line = example.view.line                # (a low window has no room for it)
        return [*on_set('shape_box')(), *(spots(line) if line.isVisibleTo(example.view) else ())]

    def in_chain(*places) -> list[Spot]:
        """Parts of the chain, as one field from the first to the last."""
        port = example.view.table.viewport()
        whole = QRect()
        for place in places:
            whole = whole.united(place)
        whole = whole.intersected(port.rect())
        return [Spot(port, whole)] if whole.height() > 4 else []

    def changes() -> list[Spot]:
        table = example.view.table
        links = [table.link(number) for number in range(len(table.changes))]
        return in_chain(*(QRect(link.left(), link.top(), min(link.width(), LINKS), link.height()) for link in links))

    def ways() -> list[Spot]:
        table = example.view.table
        places = [table.how_place(number) for number in range(len(table.changes))]
        return in_chain(*places) if places and places[0].width() > 4 else changes()     # (a narrow list does not show them)

    def hint() -> list[Spot]:
        view = example.view
        speeds = [place for _bpm, place in view.table.choices(example.placed()[UNSURE])]
        return [Spot(view.hint.parentWidget()), *in_chain(*speeds), *on_set('order_button')()]

    def moved() -> list[Spot]:
        view = example.view
        return [*in_chain(view.table.card(example.placed()[PINNED])), *spots(view.pin_button), *on_set('undo_button')()]

    def aside() -> list[Spot]:
        table = example.view.table
        return in_chain(*(table.visualItemRect(table.topLevelItem(n)) for n in range(table.placed, table.topLevelItemCount())))

    change = texts.CHANGE_WORDS
    return Tour([
        Step(texts.TOUR_ADD_TITLE, texts.TOUR_ADD_TEXT, on_list('add_files_button', 'add_folder_button'), example.songs),
        Step(texts.TOUR_KEY_TITLE, texts.TOUR_KEY_TEXT, values, example.songs),
        Step(texts.TOUR_UNSURE_TITLE, texts.TOUR_UNSURE_TEXT.format(range=texts.RANGE_LABEL), unsure, example.songs),
        Step(texts.TOUR_MIX_TITLE, texts.TOUR_MIX_TEXT.format(mix=texts.MIX_MENU), lambda: spots(example.tab.mix_bar),
             lambda: example.songs(mix=True)),
        Step(texts.TOUR_MAKE_TITLE, texts.TOUR_MAKE_TEXT.format(sets=texts.SETS_TITLE), on_list('set_button'), example.songs),
        Step(texts.TOUR_ORDER_TITLE, texts.TOUR_ORDER_TEXT.format(peak=texts.SHAPES['peak']), orders, example.set),
        Step(texts.TOUR_CHANGES_TITLE, texts.TOUR_CHANGES_TEXT.format(**{key: change[key] for key in ('good', 'possible', 'hard')}),
             changes, example.set),
        Step(texts.TOUR_HINT_TITLE, texts.TOUR_HINT_TEXT.format(order=texts.SET_ORDER), hint, example.set),
        Step(texts.TOUR_SWAP_TITLE, texts.TOUR_SWAP_TEXT.format(swap=texts.SET_SWAP),
             lambda: spots(example.view.panel), lambda: example.set(select=HARD, swap=True, decided=True)),
        Step(texts.TOUR_MOVE_TITLE, texts.TOUR_MOVE_TEXT.format(pin=texts.SET_PIN, order=texts.SET_ORDER, undo=texts.SET_UNDO), moved,
             lambda: example.set(select=PINNED + 1, pinned=True, decided=True)),
        Step(texts.TOUR_ASIDE_TITLE, texts.TOUR_ASIDE_TEXT, aside, lambda: example.set(decided=True, select=ASIDE)),
        Step(texts.TOUR_LATER_TITLE, texts.TOUR_LATER_TEXT, on_set('add_button'),
             lambda: example.set(decided=True)),
        Step(texts.TOUR_HEAR_TITLE, texts.TOUR_HEAR_TEXT.format(listen=texts.PANEL_LISTEN, play=texts.SET_PLAY),
             lambda: [*spots(example.view.listen_button), *on_set('play_button')()], lambda: example.set(select=0, decided=True)),
        Step(texts.TOUR_WAY_TITLE, texts.TOUR_WAY_TEXT.format(auto=texts.MIX_KINDS[''], filter=texts.MIX_KINDS['filter'], echo=texts.MIX_KINDS['echo']),
             ways, lambda: example.set(decided=True)),
        Step(texts.TOUR_SAVE_TITLE, texts.TOUR_SAVE_TEXT.format(save=texts.SAVE_SET, folder=safety.DJ_SETS, saved=texts.SAVED_SETS),
             on_set('save_button', 'saved_button'), lambda: example.set(decided=True)),
        Step(texts.TOUR_TAGS_TITLE, texts.TOUR_TAGS_TEXT, on_list('tags_button'), example.songs),
    ], note=texts.TOUR_EXAMPLE, begin=example.begin, end=example.end)

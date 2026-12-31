"""The Player's button layouts (Settings → Look → Button layout, v.8.17.0). The other pages have ``core/buttonlayout.py``; this page is
built differently, so it has its own.

Nothing is made twice: the parts of the page (``PlayerTab.__init__`` makes them) go to other places.

- **Classic**: the buttons, the cover with the song's name and the play buttons, the position, the equalizer, the list.
- **Top bar**: the equalizer's row joins the buttons at the top, the sound output the volume; the cover is smaller.
- **Bottom bar**: the song's name, the play buttons, the equalizer and the volume along the bottom. A cover in the middle is at
  the top of the page; one at a side stands in the bar, beside the name.
- **Side column**: all of that in a column, on the side where the cover is (Settings: the cover's place). Classic without room.
- **Minimal**: the cover, the play buttons and Add files; "…" has the rest.

The big view always looks the same. In every layout but Classic and Minimal the equalizer's row (``EqPanel.header``) is apart
from its sliders, which open over the list. ``CoverSize`` decides where the cover is and how big, and asks for ``put``."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QSize, Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from core.buttonlayout import PAGE_ROOM
from core.flow import FlowRow
from core.narrow import SCROLL_BAR, OneLine
from core.settings import (BUTTON_LAYOUT, BUTTON_LAYOUTS, COVER_CENTRE, COVER_RIGHT, LAYOUT_BOTTOM, LAYOUT_CLASSIC,
                           LAYOUT_MINIMAL, LAYOUT_SIDE, LAYOUT_TOP)
from core.widgets import divider, empty_layout, set_words

from . import look, texts

COLUMN_LEAST = 220              # px: the side column's parts are at least this wide (a bigger cover makes it wider)
COLUMN_MARGINS = 28, 8, 20, 11  # px: outside, above, towards the list, below
KEYS_WIDTH = 4 * look.KEY + look.PLAY_WIDTH + 6 * look.KEY_GAP      # px: the play buttons, with the gap on both sides
VOLUME_WIDTH = 110              # px: the volume's slider, but in the side column
FOLD_LEAST = 36                 # px: "Adjust bands ›" as the › alone


class _Rows:
    """Several rows side by side, for ``OneLine``. ``halves``: the row has one half of the page beside the play buttons, and the
    other half must stay as wide, or they would not be in the middle."""

    def __init__(self, whole, *parts, halves: bool = False):
        self.whole, self.parts, self.halves = whole, (whole, *parts), halves

    def _items(self) -> list:
        return [part.itemAt(n) for part in self.parts for n in range(part.count())]

    def count(self) -> int:
        return len(self._items())

    def itemAt(self, index):            # noqa: N802 (as Qt's layouts)
        return self._items()[index]

    def invalidate(self):
        for part in self.parts[1:]:
            part.invalidate()
            part.parentWidget().updateGeometry()        # a layout keeps what its widgets asked for
        self.whole.invalidate()

    def sizeHint(self) -> QSize:        # noqa: N802
        hint = self.whole.sizeHint()
        return QSize(2 * hint.width() + KEYS_WIDTH, hint.height()) if self.halves else hint


class PlayerLayout(QObject):
    def __init__(self, tab, across: QHBoxLayout, rows: QVBoxLayout):
        super().__init__(tab)
        self.tab, self.across, self.rows = tab, across, rows
        self.shown = LAYOUT_CLASSIC
        self.equalizer_open = False             # Minimal: "…" → Equalizer shows its row
        self._header_low = False                # Bottom bar: the equalizer's row beside the play buttons (else at the top)
        self._header_in_bar = True              # ... and there: in one line with the buttons, or in a line of its own
        self._column_needs = 0                  # px: the side column's height with the smallest cover, once it was built
        self.words: list[OneLine] = []          # what gives way in a narrow window
        self.corner = QWidget(tab)              # Minimal: Add files and "…" beside the song's name
        corner = QHBoxLayout(self.corner)
        corner.setContentsMargins(0, 0, 0, 0)
        corner.setSpacing(4)
        self.corner.setVisible(False)
        self.line = divider()
        self.line.setParent(tab)                # never without a parent, also in the layouts that do not show it (docs/lessons.md)
        self.line.setFixedSize(1, 16777215)
        self.line.setMinimumHeight(0)
        self.column = QWidget(tab)
        self.stack = QVBoxLayout(self.column)
        self.stack.setSpacing(look.ROW_GAP)
        self.page_keys = QWidget(self.column)   # Edit tags, Big view and Mini player there
        FlowRow(self.page_keys, spacing=4)
        for widget in (self.line, self.column):
            widget.setVisible(False)
        slot = QHBoxLayout(tab.no_volume)       # the other half beside the play buttons: Bottom bar's equalizer
        slot.setContentsMargins(0, 0, 0, 0)
        # neither half asks for more than the other: the play buttons stay in the middle
        tab.no_volume.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self._made = {widget: n for n, widget in enumerate(self._focus_chain())}       # (the order inside each part)
        tab.eq_panel.bands_shown.connect(self.show_parts)
        for watched in (tab, tab.eq_panel.header):
            watched.installEventFilter(self)
        tab.ctx.settings.on_change(self._setting_changed)

    # ----- which layout -----
    def wanted(self) -> str:
        saved = self.tab.ctx.settings.section(BUTTON_LAYOUT).get('player')
        return saved if saved in BUTTON_LAYOUTS['player'] else LAYOUT_CLASSIC

    def _setting_changed(self, key: str):
        if key == BUTTON_LAYOUT:
            try:
                self.arrange()
            except RuntimeError:                # the window is gone
                pass

    def eventFilter(self, watched, event):      # noqa: N802 (Qt's name)
        kind = event.type()
        if watched is self.tab and kind in (QEvent.Type.Resize, QEvent.Type.Show) \
                or watched is not self.tab and kind == QEvent.Type.LayoutRequest:
            self.arrange()
        elif watched is self.tab and kind in (QEvent.Type.StyleChange, QEvent.Type.FontChange):
            self._column_needs = 0              # other letters: measured again once every part has them
            QTimer.singleShot(0, self, self.arrange)
        return False

    def _side_fits(self) -> bool:
        left, _above, right, _below = COLUMN_MARGINS
        return (self.tab.width() - COLUMN_LEAST - left - right - 1 >= PAGE_ROOM
                and self.tab.height() >= self._column_needs)

    def side_needs(self, height: int):
        """The side column would be this high with the smallest cover (from ``CoverSize``)."""
        if height > self._column_needs:
            self._column_needs = height

    def across_margins(self) -> int:
        margins = self.rows.contentsMargins()
        return margins.left() + margins.right() + SCROLL_BAR

    def _header_width(self) -> int:
        """The equalizer's row on one line, with "Adjust bands" as the › alone."""
        panel = self.tab.eq_panel
        others = [w for w in (panel.eq_switch, panel.preset_box, panel.preset_more, panel.limiter_note) if not w.isHidden()]
        return sum(w.sizeHint().width() + panel.header.layout().spacing() for w in others) + FOLD_LEAST

    def _header_fits_low(self) -> bool:
        """Room for the equalizer's row beside the play buttons?"""
        return 2 * self._header_width() + KEYS_WIDTH <= self.tab.scroll.width() - self.across_margins()

    def _header_fits_bar(self) -> bool:
        """Room for the equalizer's row in one line with the buttons, all but Add files as icons? (Measured on the two buttons
        whose words never change: an answer that depended on the words now shown could take turns with them.)"""
        tab = self.tab
        files, quiet, gap = tab.add_files_button, tab.more_button.sizeHint().width(), tab.add_row.layout().spacing()
        folder = files.sizeHint().width() - files.fontMetrics().horizontalAdvance(files.text())
        buttons = files.sizeHint().width() + folder + tab.bar_line.sizeHint().width() + 6 * quiet + 9 * gap
        return buttons + 8 + self._header_width() <= tab.scroll.width() - self.across_margins()

    def arrange(self):
        """The layout chosen in Settings, or Classic where that has no room. Does nothing when it is there already."""
        tab, sizes = self.tab, getattr(self.tab, 'cover_size', None)
        if sizes is None:                       # the page is still being built
            return
        layout = LAYOUT_CLASSIC if tab.big_view else self.wanted()
        if layout == LAYOUT_SIDE and not self._side_fits():
            layout = LAYOUT_CLASSIC
        low = layout == LAYOUT_BOTTOM and self._header_fits_low()
        in_bar = layout not in (LAYOUT_TOP, LAYOUT_BOTTOM) or self._header_fits_bar()
        if (layout, low, in_bar) != (self.shown, self._header_low, self._header_in_bar):
            self.shown, self._header_low, self._header_in_bar = layout, low, in_bar
            sizes.arrange_again()
            if layout == LAYOUT_SIDE and not self._side_fits():     # only now it is known how high the column is
                self.arrange()

    # ----- placing -----
    @property
    def middle(self) -> bool:
        """Can the cover stand in the middle of the page?"""
        return self.shown not in (LAYOUT_SIDE, LAYOUT_MINIMAL)

    def cover_over_page(self, place: str | None) -> bool:
        """Is the cover a row of its own at the top of the page, away from the song's name?"""
        return self.shown == LAYOUT_BOTTOM and place == COVER_CENTRE

    def put(self, place: str):
        """Every part of the page where this layout has it, with the cover at ``place``."""
        tab, layout = self.tab, self.shown
        side, low = layout == LAYOUT_SIDE, layout == LAYOUT_BOTTOM
        for words in self.words:
            words.close()
        self.words = []
        self._put_bar(place)
        self._put_head(place)
        self._put_sound(place)
        # the rows of the page
        head = [] if side else [tab.head_box, tab.seek_row]
        own_line = self._header_on_top(place) and not self._header_in_bar
        rows = [tab.bar_box, *([tab.eq_panel.header] if own_line else []), tab.big_panel]
        if self.cover_over_page(place):
            rows.append(tab.cover)
        rows += ([tab.list_head, tab.table, tab.sound_row, *reversed(head)] if low
                 else [*head, tab.sound_row, tab.list_head, tab.table])
        rows.append(tab.foot_row)
        empty_layout(self.rows)
        for row in rows:
            self.rows.addWidget(row, 1 if row in (tab.big_panel, tab.table) else 0,
                                Qt.AlignmentFlag.AlignHCenter if row is tab.cover else Qt.AlignmentFlag(0))
        self._put_column(place)
        self.show_parts()
        self._order_tabs(place)
        margins = self.across_margins()
        self.words = []
        if layout != LAYOUT_MINIMAL:
            steps = [{tab.remove_button: '', tab.clear_button: ''}, {tab.add_folder_button: ''}]
            parts = [tab.add_row.layout()]
            if tab.bar_box.isAncestorOf(tab.eq_panel.header):
                steps.insert(1, {tab.eq_panel.toggle_button: ''})
                parts.append(tab.eq_panel.header.layout())
            if not side:
                steps.insert(0, {tab.edit_button: '', tab.view_button: '', tab.mini_button: ''})
            self.words.append(OneLine(_Rows(tab.bar, *parts), tab.scroll, margins, steps))
        if tab.volume_part.isAncestorOf(tab.output_button):
            self.words.append(OneLine(_Rows(tab.volume_part.layout(), halves=True), tab.scroll, margins,
                                      [{tab.output_button: ''}]))
        if tab.no_volume.isAncestorOf(tab.eq_panel.header):
            self.words.append(OneLine(_Rows(tab.eq_panel.header.layout(), halves=True), tab.scroll, margins,
                                      [{tab.eq_panel.toggle_button: ''}]))
        self.fit()

    def _put_bar(self, place: str):
        """The buttons at the top: adding and removing songs, the equalizer in some layouts, Edit tags and the views."""
        tab, layout, header = self.tab, self.shown, self.tab.eq_panel.header
        adding = [tab.add_files_button, tab.add_folder_button, tab.bar_line, tab.remove_button, tab.clear_button, tab.more_button]
        if layout == LAYOUT_MINIMAL:
            for button in (tab.add_files_button, tab.more_button):
                adding.remove(button)
                self.corner.layout().addWidget(button)
        tab.add_row.layout().fill(adding, [])
        empty_layout(tab.bar)
        keys = [tab.edit_button, tab.view_button, tab.mini_button]
        with_header = self._header_on_top(place) and self._header_in_bar
        tab.bar.addWidget(tab.add_row, 0 if with_header else 1)
        if self._header_on_top(place):
            tab.eq_panel.layout().removeWidget(header)
        if with_header:
            tab.bar.addSpacing(8)
            tab.bar.addWidget(header, 1)
        tab.bar.addStretch()                    # takes the room when the add buttons are hidden (big view)
        if layout == LAYOUT_SIDE:
            self.page_keys.layout().fill(keys, [])
        else:
            for key in keys:
                tab.bar.addWidget(key, 0, Qt.AlignmentFlag.AlignTop)

    def _header_beside_keys(self, place: str) -> bool:
        return self.shown == LAYOUT_BOTTOM and self._header_low and place == COVER_CENTRE

    def _header_on_top(self, place: str) -> bool:
        return self.shown == LAYOUT_TOP or self.shown == LAYOUT_BOTTOM and not self._header_beside_keys(place)

    def _put_head(self, place: str):
        """The cover, the song's name and the transport row (v.8.15.0). ``place`` of the cover: in the middle the three stand
        under each other; left or right the cover is as high as the other two together and the name stands beside it. The
        transport row always lies across the whole width, so its buttons stay in the middle of the page; the volume is at
        the end where the cover is not."""
        tab, head, at = self.tab, self.tab.head, Qt.AlignmentFlag
        for widget in (tab.cover, tab.now_words, tab.transport_row, self.corner):
            head.removeWidget(widget)
        column = self.shown == LAYOUT_SIDE
        centre, right = column or place == COVER_CENTRE, not column and place == COVER_RIGHT
        side = at.AlignHCenter if centre else at.AlignRight if right else at.AlignLeft
        if centre:
            if not self.cover_over_page(place):
                head.addWidget(tab.cover, 0, 0, 1, 3, at.AlignTop | side)
            head.addWidget(tab.now_words, 1, 0, 1, 3)
            head.addWidget(tab.transport_row, 2, 0, 1, 3, at.AlignHCenter if column else Qt.AlignmentFlag(0))
        else:
            head.addWidget(tab.cover, 0, 2 if right else 0, 2, 1, at.AlignTop | side)
            head.addWidget(tab.now_words, 0, 1)
            head.addWidget(tab.transport_row, 1, 0, 1, 3)
            if self.shown == LAYOUT_MINIMAL:
                head.addWidget(self.corner, 0, 0 if right else 2, at.AlignTop)
        head.setColumnStretch(1, 1)
        head.setRowStretch(0, 0 if centre else 1)
        gap = 0 if centre else look.COVER_GAP
        tab.now_words.layout().setContentsMargins(0 if right else gap, 0, gap if right else 0, 0)
        for words in (tab.title_label, tab.detail_label):
            words.setAlignment(side | at.AlignTop)
        row = tab.transport_row.layout()
        for widget in (tab.no_volume, tab.volume_part):
            row.removeWidget(widget)
        if not column:
            row.insertWidget(0, tab.volume_part if right else tab.no_volume, 1)
            row.addWidget(tab.no_volume if right else tab.volume_part, 1)
            row.setAlignment(tab.volume_part, (at.AlignLeft if right else at.AlignRight) | at.AlignVCenter)
        tab.cover.raise_()                      # over the transport row's empty end: its corner can be dragged

    def _put_sound(self, place: str):
        """The equalizer's sliders, its row where that belongs to them, and where the Player plays."""
        tab, layout, header = self.tab, self.shown, self.tab.eq_panel.header
        if self._header_beside_keys(place):
            tab.no_volume.layout().addWidget(header)
        elif layout in (LAYOUT_CLASSIC, LAYOUT_MINIMAL):
            tab.eq_panel.layout().insertWidget(0, header)
        if layout in (LAYOUT_TOP, LAYOUT_BOTTOM):
            volume = tab.volume_part.layout()
            volume.insertWidget(volume.count() if place == COVER_RIGHT else 0, tab.output_button)
        elif layout != LAYOUT_SIDE:
            tab.sound_row.layout().addWidget(tab.output_button, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)

    def _put_column(self, place: str):
        tab, on, right = self.tab, self.shown == LAYOUT_SIDE, place == COVER_RIGHT
        empty_layout(self.stack)
        for widget in (self.column, self.line, tab.scroll):
            self.across.removeWidget(widget)
        order = [self.column, self.line, tab.scroll] if on else [tab.scroll]
        for widget in reversed(order) if right else order:
            self.across.addWidget(widget, 1 if widget is tab.scroll else 0)
        if on:
            outside, above, inside, below = COLUMN_MARGINS
            self.stack.setContentsMargins(inside if right else outside, above, outside if right else inside, below)
            for widget in (tab.head_box, tab.seek_row, tab.volume_part, tab.output_button, tab.eq_panel.header):
                self.stack.addWidget(widget)
            self.stack.setAlignment(tab.output_button, Qt.AlignmentFlag.AlignLeft)
            self.stack.addStretch(1)
            self.stack.addWidget(self.page_keys)

        # the volume's slider: as long as there is room for in the column, else always the same
        tab.volume_slider.setMinimumWidth(60 if on else VOLUME_WIDTH)
        tab.volume_slider.setMaximumWidth(16777215 if on else VOLUME_WIDTH)

    def set_column_width(self, cover: int):
        outside, _above, inside, _below = COLUMN_MARGINS
        self.column.setFixedWidth(max(COLUMN_LEAST, cover) + outside + inside)

    # ----- what is seen -----
    def show_parts(self, *_):
        """What this layout and the big view show (moving a widget hides it: shown now, not one frame later)."""
        tab, layout, big = self.tab, self.shown, self.tab.big_view
        minimal, side = layout == LAYOUT_MINIMAL, layout == LAYOUT_SIDE
        panel, header = tab.eq_panel, tab.eq_panel.header
        inside = panel.isAncestorOf(header) and (not minimal or self.equalizer_open)
        song = not big and (side or not tab.tall_list)      # the cover and the name: a taller list takes their room
        tab.list_head.show_tall(tab.tall_list, not side)
        for widget, on in ((tab.big_panel, big), (tab.cover, song), (tab.now_words, song), (tab.list_head, not big), (tab.list_head.times, not big),
                           (tab.table, not big), (tab.bar_box, not minimal), (self.corner, minimal), (self.column, side),
                           (self.line, side), (tab.sound_row, not big and (inside or panel.bands_open)), (panel, True),
                           (header, True), (tab.output_button, True), (tab.volume_part, True), (tab.no_volume, not side),
                           (tab.head_box, True), (tab.seek_row, True), (tab.transport_row, True), (tab.foot_row, True),
                           (tab.add_files_button, True), (tab.more_button, True), (tab.edit_button, True),
                           (tab.view_button, True), (tab.mini_button, True), (self.page_keys, side)):
            if widget.isHidden() or not on:     # (one just moved counts as hidden, and yet Qt would show it in a moment)
                widget.setVisible(on)

    def show_equalizer(self, on: bool):
        """Minimal: "…" → Equalizer."""
        self.equalizer_open = on
        if not on and self.tab.eq_panel.sliders_shown:
            self.tab.eq_panel.toggle_button.click()
        self.show_parts()

    def add_lines(self, menu):
        """Minimal: the lines of the "…" menu for what is not on the page."""
        tab = self.tab
        if self.shown != LAYOUT_MINIMAL:
            return
        for group in ((tab.add_folder_button, tab.remove_button, tab.clear_button),
                      (tab.edit_button, tab.view_button, tab.mini_button)):
            for button in group:
                action = menu.addAction(button.text().replace('&', '&&'))
                action.setEnabled(button.isEnabled())
                action.setToolTip(button.toolTip())
                action.triggered.connect(lambda _checked=False, b=button: b.click())
            menu.addSeparator()
        equalizer = menu.addAction(texts.EQ_NAME)
        equalizer.setCheckable(True)
        equalizer.setChecked(self.equalizer_open)
        equalizer.triggered.connect(self.show_equalizer)
        output = menu.addAction(texts.OUTPUT_LINE.format(name=tab.output_button.text() or tab.output_button.accessibleName()))
        output.triggered.connect(lambda: tab.show_outputs_at(tab.more_button))
        menu.addSeparator()

    # ----- words -----
    def say(self, button, words: str, tip: str | None = None):
        """New words for a button that may stand as an icon alone right now."""
        line = next((line for line in self.words if button in line.words), None)
        if line is not None:
            line.say(button, words, '', tip)
            return
        set_words(button, words)
        if tip is not None:
            button.setToolTip(tip)

    def fit(self):
        for line in self.words:
            line.fit()

    # ----- the Tab key -----
    def _focus_chain(self) -> list[QWidget]:
        chain, widget = [], self.tab.nextInFocusChain()
        while widget is not None and widget is not self.tab:
            if self.tab.isAncestorOf(widget) and widget.focusPolicy() != Qt.FocusPolicy.NoFocus and widget.focusProxy() is None:
                chain.append(widget)
            widget = widget.nextInFocusChain()
        return chain

    def _order_tabs(self, place: str):
        """The Tab key goes through the page as it is read, from the scroll area on (that one stays where it is)."""
        tab, layout, header = self.tab, self.shown, self.tab.eq_panel.header
        listed, playing = [tab.sound_row, tab.list_head, tab.row_size, tab.table], [tab.head_box, tab.seek_row]
        top = [tab.add_row, header, tab.bar_box] if self._header_in_bar else [tab.bar_box, header]
        order = [*top, self.corner, *playing, *listed, tab.foot_row]
        if layout in (LAYOUT_CLASSIC, LAYOUT_MINIMAL):
            order = [tab.bar_box, self.corner, *playing, tab.eq_panel, *listed, tab.foot_row]
        elif layout == LAYOUT_BOTTOM:
            order = [*(top if self._header_on_top(place) else [tab.bar_box]), tab.list_head, tab.row_size, tab.table, tab.sound_row, tab.seek_row,
                     header, *playing, tab.foot_row]
        elif layout == LAYOUT_SIDE:
            page = [tab.bar_box, *listed, tab.foot_row]
            order = [*page, self.column] if place == COVER_RIGHT else [self.column, *page]

        def at(widget) -> int:
            return next((n for n, part in enumerate(order) if part is widget or part.isAncestorOf(widget)), len(order))
        chain = sorted((w for w in self._focus_chain() if w is not tab.scroll), key=lambda w: (at(w), self._made.get(w, 0)))
        for before, after in zip([tab.scroll, *chain], chain):
            QWidget.setTabOrder(before, after)

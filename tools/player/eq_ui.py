"""The Player's equalizer panel: 3 to 20 vertical sliders with a typed frequency under each, a preset menu, On/Off,
Reset, Add band / Remove band / Standard bands, and the limiter switch. Qt only: no sound, no numpy, no scipy (the page
builds it when the window opens). The page sends ``changed`` on to the sound engine.

Layout (redesign step 2, v.8.1.0): one row with the Equalizer switch, the preset list and a quiet "Adjust bands ›"
that folds out a framed panel: the bands on the left, then Limiter, Reset, Add band, Remove band and Standard bands
on the right. Look (Player direction in docs/design.md; "Hi-fi silver" since v.8.5.0): a faint line at 0 dB runs
across all the sliders; the track is filled in the black key's colour from that line to the handle, so a boost reads as
a bar going up and a cut as a bar going down. The handle is a mixing desk's fader cap: a light square-cornered cap
with an outline and a dark index line, like the app's other sliders' handles, ringed in teal with the keyboard focus.
The dB value sits above each slider (Red Hat Mono, so the numbers line up) and the frequency below it. Off dims the
sliders but they stay usable. No new colours: everything comes from ``theme.PALETTE``.

The owner's own presets (v.8.8.0) sit in the same list under a "Your presets" heading, after the built-in ones. Save as
preset…, Rename and Delete are in a small "⋯" menu beside the list (not in the list itself, where the mouse wheel or the
arrow keys could land on them). The panel only keeps the presets; it sends every change out through ``presets_changed``
and the page stores it (``logic``).
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QBoxLayout, QComboBox, QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMenu,
                               QMessageBox, QScrollArea, QSizePolicy, QSlider, QStyle, QVBoxLayout, QWidget)

from core import motion, theme
from core.flow import FlowRow
from core.widgets import FoldButton, Switch, button, label, opens_menu, set_icon, set_role

from . import texts
from .eq_presets import (BANDS, CUSTOM, MAX_BANDS, MAX_GAIN, MAX_OWN, MIN_BANDS, PRESETS, check_name, free_frequency,
                         frequency_name, frequency_short, interpolate, own_preset_for, parse_frequency, preset_for,
                         preset_gains, usable_on)

OWN = 'own:'                        # item data of one of the owner's presets: OWN + its name
SAVE, RENAME, DELETE = 'save', 'rename', 'delete'       # the "⋯" menu's commands (action data)

SLIDER_HEIGHT = 96                  # the height it likes
SLIDER_MIN = 56
BAND_MIN_WIDTH = 52                 # room for "12.5k" in the frequency box; 20 bands then scroll sideways in 960 px
BAND_MAX_WIDTH = 90                 # the columns stop growing here (ten: 900 px), so a wide window does not stretch them
TRACK = 4                           # groove thickness, px (the horizontal sliders' too)
HANDLE = 6                          # px: half the fader cap's height (and the room kept above and below the track)
CAP_WIDTH = 18                      # px: the fader cap's width
PAGE_STEP = 3                       # Page Up / Page Down, in dB
PANEL_MARGIN = 12                   # px inside the fold-out's frame
HELD_BACK_FROM = 3.0                # dB: from here on the page says that a boost turns the whole song down
PANEL_GAP = 16                      # px between the bands, the divider and the tools


def frequency_text(freq: int, unit: bool = False) -> str:
    """31, 62 … 500, 1k, 1.5k … 16k (the short form under a slider); with ``unit``: 62 Hz, 1.5 kHz (names and tips)."""
    return frequency_name(freq) if unit else frequency_short(freq)


def gain_text(db: int) -> str:
    """+3, 0, −3: the number above a slider."""
    return '0' if db == 0 else (f'+{db}' if db > 0 else f'−{-db}')


def gain_spoken(db: int) -> str:
    """plus 3 dB, minus 3 dB, 0 dB: what a screen reader says."""
    return (texts.GAIN_ZERO if db == 0 else texts.GAIN_PLUS.format(db=db) if db > 0
            else texts.GAIN_MINUS.format(db=-db))


class BandSlider(QSlider):
    """One vertical gain slider, painted by hand so the coloured bar can start at 0 dB. Whole dB, ±12.
    Up / Down arrows move one dB, Page Up / Page Down three, Home / End go to −12 / +12."""

    def __init__(self):
        super().__init__(Qt.Orientation.Vertical)
        self.setRange(-int(MAX_GAIN), int(MAX_GAIN))
        self.setSingleStep(1)
        self.setPageStep(PAGE_STEP)
        self.setMinimumSize(BAND_MIN_WIDTH, SLIDER_MIN)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.dimmed = False                          # the equalizer is off: drawn quietly, still usable
        self.drawn: float | None = None              # where the handle is drawn while it glides (V5.2), else the value

    def glide_from(self, before: float):
        """Draw the handle moving from ``before`` to the value (a preset, Reset): the value itself is already set."""
        start = self.drawn if self.drawn is not None else before

        def step(value):
            self.drawn = value
            self.update()

        def done():
            self.drawn = None
            self.update()
        motion.tween(self, 'glide', start, self.value(), step, duration=motion.NORMAL, done=done)

    def _stop_gliding(self):
        if motion.stop(self, 'glide') or self.drawn is not None:
            self.drawn = None
            self.update()

    def sizeHint(self) -> QSize:
        return QSize(BAND_MIN_WIDTH, SLIDER_HEIGHT)

    def set_dimmed(self, dimmed: bool):
        self.dimmed = dimmed
        self.update()

    # ----- geometry -----
    def _top(self) -> float:
        return HANDLE + 4                  # room for the focus ring round the cap

    def _bottom(self) -> float:
        return self.height() - HANDLE - 4

    def _y(self, value: float) -> float:
        span = self.maximum() - self.minimum()
        return self._bottom() - (value - self.minimum()) / span * (self._bottom() - self._top())

    def _value_at(self, y: float) -> int:
        top, bottom = self._top(), self._bottom()
        position = int(max(0.0, min(bottom - top, y - top)))
        return QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), position, int(bottom - top), True)

    # ----- mouse: a click jumps there, dragging follows -----
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._stop_gliding()                     # never animate what the person is dragging
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            self.setSliderDown(True)
            self.setSliderPosition(self._value_at(event.position().y()))
            event.accept()

    def mouseMoveEvent(self, event):
        if self.isSliderDown():
            self.setSliderPosition(self._value_at(event.position().y()))
            event.accept()

    def mouseReleaseEvent(self, event):
        if self.isSliderDown():
            self.setSliderDown(False)
            event.accept()

    # ----- painting -----
    def paintEvent(self, _event):
        palette = theme.PALETTE
        quiet = self.dimmed
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width, zero, at = self.width(), self._y(0), self._y(self.value() if self.drawn is None else self.drawn)
        centre = width / 2

        painter.setPen(QPen(QColor(palette['border']), 1))
        painter.drawLine(QPointF(0, round(zero) + 0.5), QPointF(width, round(zero) + 0.5))      # the 0 dB line

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(palette['line' if quiet else 'key_disabled']))
        painter.drawRoundedRect(QRectF(centre - TRACK / 2, self._top(), TRACK, self._bottom() - self._top()),
                                TRACK / 2, TRACK / 2)
        if at != zero:
            painter.setBrush(QColor(palette['border' if quiet else 'fader']))
            painter.drawRoundedRect(QRectF(centre - TRACK / 2, min(zero, at), TRACK, abs(zero - at)), TRACK / 2, TRACK / 2)

        # the fader cap: light, outlined, a dark index line across its middle
        cap = QRectF(centre - CAP_WIDTH / 2 + 0.5, at - HANDLE + 0.5, CAP_WIDTH - 1, 2 * HANDLE - 1)
        painter.setPen(QPen(QColor(palette['border' if quiet else 'line_strong']), 1))
        painter.setBrush(QColor(palette['background' if quiet else 'panel']))
        painter.drawRoundedRect(cap, theme.RADIUS_SMALL, theme.RADIUS_SMALL)
        painter.setPen(QPen(QColor(palette['faint' if quiet else 'text']), 2))
        painter.drawLine(QPointF(cap.left() + 4, at), QPointF(cap.right() - 4, at))
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(palette['teal']), 2))
            painter.drawRoundedRect(cap.adjusted(-2.5, -2.5, 2.5, 2.5), theme.RADIUS, theme.RADIUS)




class BandColumn(QWidget):
    """One band: its dB value, its slider and its frequency box (typed: 62, 1.5k, 1500 …)."""

    def __init__(self):
        super().__init__()
        self.setMinimumWidth(BAND_MIN_WIDTH)
        self.setMaximumWidth(BAND_MAX_WIDTH)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(2)
        self.value = label('0', 'gain_zero')       # Red Hat Mono (look.page_sheet)
        self.value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.value.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.slider = BandSlider()
        self.box = QLineEdit()
        self.box.setProperty('role', 'band')
        self.box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.box.setMaxLength(12)
        self.box.setToolTip(texts.FREQUENCY_BOX_TIP.format(help=texts.FREQUENCY_HELP))
        self.box.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        column.addWidget(self.value)
        column.addWidget(self.slider, 1)
        column.addWidget(self.box)
        self.freq = 0

    def show_band(self, freq: int):
        self.freq = int(freq)
        self.slider.setProperty('band', self.freq)
        self.box.setText(frequency_short(self.freq))
        self.box.setAccessibleName(texts.FREQUENCY_NAME.format(name=frequency_name(self.freq)))


def name_dialog(parent, title: str, prompt: str, text: str, ok: str, done) -> QInputDialog:
    """Ask for a name; ``done(name)`` runs only on the ``ok`` button. Opens without waiting."""
    dialog = QInputDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setLabelText(prompt)
    for words in dialog.findChildren(QLabel):
        words.setTextFormat(Qt.TextFormat.PlainText)               # a name is shown as typed, never as markup
    dialog.setTextValue(text)
    dialog.setOkButtonText(ok)
    dialog.setCancelButtonText(texts.CANCEL)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    dialog.textValueSelected.connect(done)
    dialog.open()
    return dialog


class EqPanel(QWidget):
    """The equalizer controls. ``changed(gains, on)`` is emitted for every change made by the user (not for
    ``set_state``); ``gains`` is a list of whole dB values, one per band, low to high (``freqs()`` gives the bands'
    frequencies and ``limiter()`` whether the limiter is on)."""
    changed = Signal(object, bool)
    bands_shown = Signal()                  # the sliders open, or are closed now (the Player's page makes room, v.8.17.0)
    presets_changed = Signal(object)        # the owner's presets after a save, rename or delete: [{'name', 'freqs', 'gains'}]

    def __init__(self, gains=None, on: bool = True, parent=None, *, freqs=None, limiter: bool = True, own_presets=()):
        super().__init__(parent)
        self._own = [dict(p, freqs=list(p['freqs']), gains=list(p['gains'])) for p in own_presets]
        self._shown_key = None                      # what the preset menu was last filled for
        self._preferred = None                      # the owner's preset last chosen or saved: named first when it matches
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # one row: the Equalizer switch, the preset list and "Adjust bands ›" (wraps onto a second line when narrow). In some
        # of the page's button layouts it stands elsewhere, apart from the sliders (layouts.py)
        self.header = QWidget()
        header = FlowRow(self.header)
        self.eq_switch = Switch(texts.EQ_NAME, on, tip=texts.EQ_TIP)
        self.eq_switch.setAccessibleName(texts.EQ_NAME)
        self.eq_switch.toggled.connect(self._on_off_changed)
        header.addWidget(self.eq_switch)
        self.preset_box = QComboBox()
        self.preset_box.setAccessibleName(texts.PRESET_NAME)
        self.preset_box.setToolTip(texts.PRESET_TIP)
        self.preset_box.setMinimumWidth(130)
        self.preset_box.activated.connect(self._preset_chosen)
        header.addWidget(self.preset_box)
        self.preset_more = button('', None, 'icon', texts.PRESET_MORE_TIP)
        opens_menu(self.preset_more, self._show_preset_menu)
        set_icon(self.preset_more, 'more')
        self.preset_more.setAccessibleName(texts.PRESET_MORE)
        self.preset_menu = QMenu(self)
        header.addWidget(self.preset_more)
        self.toggle_button = FoldButton(texts.ADJUST, self.toggle_sliders, texts.ADJUST_TIP)
        header.addWidget(self.toggle_button)
        self.limiter_note = label(texts.LIMITER_NOTE, 'warning')        # on this row, so it shows with the sliders closed
        self.limiter_note.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        header.addWidget(self.limiter_note)
        self._held_back = 0.0                                           # dB, from the engine (show_held_back)
        self.room_note = label('', 'dim')
        self.room_note.setToolTip(texts.ROOM_TIP)
        self.room_note.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.room_note.setVisible(False)
        header.addWidget(self.room_note)
        layout.addWidget(self.header)

        # the fold-out: a framed panel with the bands on the left and their tools on the right
        self.bands_widget = QFrame()
        self.bands_widget.setProperty('role', 'panel')
        inside = QBoxLayout(QBoxLayout.Direction.LeftToRight, self.bands_widget)
        inside.setContentsMargins(PANEL_MARGIN, PANEL_MARGIN, PANEL_MARGIN, PANEL_MARGIN)
        inside.setSpacing(PANEL_GAP)
        self._inside = inside
        bands = QVBoxLayout()                               # the bands: scroll sideways when they do not fit
        bands.setContentsMargins(0, 0, 0, 0)
        bands.setSpacing(4)
        self.columns_widget = QWidget()
        self._columns_layout = QHBoxLayout(self.columns_widget)
        self._columns_layout.setContentsMargins(0, 0, 0, 0)
        self._columns_layout.setSpacing(0)
        self.bands_scroll = QScrollArea()
        self.bands_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.bands_scroll.setWidgetResizable(True)
        self.bands_scroll.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.bands_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.bands_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.bands_scroll.setWidget(self.columns_widget)
        self.bands_scroll.viewport().setAutoFillBackground(False)     # the panel's shade shows through
        bands.addWidget(self.bands_scroll)
        self.band_note = label('', 'error', wrap=True)          # a refused frequency, in plain words
        self.rate_note = label('', 'warning', wrap=True)        # bands too high for the sound output
        for note in (self.band_note, self.rate_note):
            note.setVisible(False)
            bands.addWidget(note)
        inside.addLayout(bands, 1)
        self.divider = QFrame()
        self.divider.setProperty('role', 'divider')
        self.divider.setFixedWidth(1)
        inside.addWidget(self.divider)
        # Limiter, Reset and the band buttons: one under another beside the bands, or in a row under them when the
        # window is too narrow for both (the ten standard bands at 960 px)
        self.tools_widget = QWidget()
        tools = QBoxLayout(QBoxLayout.Direction.TopToBottom, self.tools_widget)
        self._tools = tools
        self._side = True                                  # the tools beside the bands (see _arrange)
        tools.setContentsMargins(0, 0, 0, 0)
        tools.setSpacing(4)
        self.limiter_switch = Switch(texts.LIMITER, limiter, tip=texts.LIMITER_TIP)
        self.limiter_switch.toggled.connect(self._limiter_changed)
        tools.addWidget(self.limiter_switch)
        self.reset_button = button(texts.RESET, self.reset, 'ghost', texts.RESET_TIP, icon='undo')
        self.add_button = button(texts.ADD_BAND, self.add_band, 'ghost', icon='plus')
        self.remove_button = button(texts.REMOVE_BAND, self.remove_band, 'ghost', icon='remove')
        self.standard_button = button(texts.STANDARD_BANDS, self.standard_bands, 'ghost', icon='sliders')
        for widget in (self.reset_button, self.add_button, self.remove_button, self.standard_button):
            tools.addWidget(widget)
        tools.addStretch()
        inside.addWidget(self.tools_widget)
        layout.addWidget(self.bands_widget)
        self.bands_widget.setVisible(False)
        self._sliders_shown = False

        self.columns: list[BandColumn] = []          # made as needed, kept for reuse (the first len(freqs) are shown)
        self.sliders: list[BandSlider] = []          # the shown bands' sliders, low to high
        self.value_labels = []
        self._freqs: list[int] = []
        self._picked: int | None = None              # the band last clicked or typed in (Remove band removes it)
        self._rate: int | None = None                # the sound output's sample rate, once known
        self._limiter = limiter
        start = list(freqs) if freqs is not None else list(BANDS)
        self.set_state(gains if gains is not None else [0] * len(start), on, freqs=start, limiter=limiter)

    # ----- reading and writing the state -----
    def gains(self) -> list[int]:
        return [slider.value() for slider in self.sliders]

    def freqs(self) -> list[int]:
        return list(self._freqs)

    def on(self) -> bool:
        return self.eq_switch.isChecked()

    def limiter(self) -> bool:
        return self._limiter

    def state(self) -> tuple[list[int], bool]:
        return self.gains(), self.on()

    def set_state(self, gains, on: bool, *, freqs=None, limiter: bool | None = None):
        """Show these gains (and bands, limiter) and on/off without telling anyone (the page uses it to load remembered
        settings). No question is asked about the limiter here."""
        self._set_bands(list(freqs) if freqs is not None else self._freqs or list(BANDS), gains)
        self.eq_switch.blockSignals(True)
        self.eq_switch.setChecked(bool(on))
        self.eq_switch.blockSignals(False)
        if limiter is not None:
            self._show_limiter(limiter)
        self._dim(not on)
        self._update_limiter()

    def _set_bands(self, freqs, gains, focus: int | None = None, glide: bool = False):
        """Show these bands (sorted low to high), reusing columns. ``focus``: the band whose box gets the keyboard focus
        afterwards (a typed frequency keeps the focus after the bands are sorted again). ``glide``: the handles move to
        their new places (a preset, Reset, Standard bands; V5.2) instead of jumping."""
        before = [column.slider.value() for column in self.columns]
        pairs = sorted(zip((int(f) for f in freqs), (int(round(g)) for g in gains)))
        self._freqs = [f for f, _ in pairs]
        while len(self.columns) < len(pairs):
            column = BandColumn()
            column.slider.valueChanged.connect(lambda _v, c=column: self._slider_moved(c.slider))
            column.box.editingFinished.connect(lambda c=column: self._frequency_typed(c))
            for widget in (column.slider, column.box):
                widget.installEventFilter(self)
            self._columns_layout.addWidget(column, 1)
            self.columns.append(column)
        for index, column in enumerate(self.columns):
            shown = index < len(pairs)
            column.setVisible(shown)
            if shown:
                column.show_band(pairs[index][0])
                column.slider.blockSignals(True)
                column.slider.setValue(pairs[index][1])
                column.slider.blockSignals(False)
        active = self.columns[:len(pairs)]
        if glide:
            for column, old in zip(active, before):
                column.slider.glide_from(old)
        self.sliders = [column.slider for column in active]
        self.value_labels = [column.value for column in active]
        self.columns_widget.setMaximumWidth(BAND_MAX_WIDTH * len(pairs))
        for slider in self.sliders:
            self._refresh(slider)
        if self._picked not in self._freqs:
            self._picked = None
        self._sync_preset()
        self._update_band_buttons()
        self._update_rate_note()
        self._fit_scroll()
        if focus is not None and focus in self._freqs:
            box = active[self._freqs.index(focus)].box
            box.setFocus(Qt.FocusReason.OtherFocusReason)
            self.bands_scroll.ensureWidgetVisible(box)

    def _refresh(self, slider: BandSlider):
        freq, db = slider.property('band'), slider.value()
        index = self.sliders.index(slider)
        self.value_labels[index].setText(gain_text(db))
        set_role(self.value_labels[index], 'gain_zero' if db == 0 else 'gain')
        slider.setAccessibleName(f'{frequency_text(freq, True)}, {gain_spoken(db)}')
        slider.setToolTip(f'{frequency_text(freq, True)}: {gain_text(db)} dB')

    def own_presets(self) -> list[dict]:
        return [dict(p) for p in self._own]

    def _preset_key(self) -> str:
        """The menu entry the sliders match: the owner's preset last chosen or saved if it still matches, then a built-in
        preset (so choosing Flat shows Flat even when one of the owner's presets is flat too), then another of the
        owner's presets, else Custom."""
        preferred = self._own_named(self._preferred) if self._preferred else None
        if preferred is not None and own_preset_for(self.gains(), self._freqs, [preferred]) is not None:
            return OWN + preferred['name']
        built_in = preset_for(self.gains(), self._freqs)
        if built_in != CUSTOM:
            return built_in
        own = own_preset_for(self.gains(), self._freqs, self._own)
        return OWN + own if own is not None else CUSTOM

    def _sync_preset(self, refill: bool = False):
        """The preset menu names the preset the sliders match, or says Custom. It is filled again only when that
        changes (or ``refill``: the owner's list changed), not at every slider step."""
        key = self._preset_key()
        if refill or key != self._shown_key:
            self._fill_presets(key)

    def _fill_presets(self, key: str):
        """Built-in presets (the English name is the key), Custom when the sliders match none, then the owner's presets
        under their heading."""
        box = self.preset_box
        box.blockSignals(True)
        box.clear()
        for name in PRESETS:
            box.addItem(texts.PRESET_NAMES.get(name, name), name)
        if key == CUSTOM:
            box.addItem(texts.PRESET_NAMES.get(CUSTOM, CUSTOM), CUSTOM)
        if self._own:
            box.insertSeparator(box.count())
            box.addItem(texts.OWN_PRESETS)
            box.model().item(box.count() - 1).setEnabled(False)        # a heading, not a choice
            for preset in self._own:
                box.addItem(preset['name'], OWN + preset['name'])
                box.setItemData(box.count() - 1, texts.OWN_PRESET_TIP, Qt.ItemDataRole.ToolTipRole)
        box.setCurrentIndex(box.findData(key))
        box.blockSignals(False)
        self._shown_key = key

    def _dim(self, dimmed: bool):
        for slider in self.sliders:
            slider.set_dimmed(dimmed)

    def _update_band_buttons(self):
        count = len(self._freqs)
        self.add_button.setEnabled(count < MAX_BANDS)
        self.add_button.setToolTip(texts.ADD_TIP if count < MAX_BANDS else texts.ADD_FULL.format(count=MAX_BANDS))
        picked = self._picked
        self.remove_button.setText(texts.REMOVE_BAND_NAMED.format(name=frequency_name(picked)) if picked is not None
                                   else texts.REMOVE_BAND)
        self.remove_button.setAccessibleName(texts.REMOVE_BAND_NAME.format(name=frequency_name(picked))
                                             if picked is not None else texts.REMOVE_BAND)
        self.remove_button.setEnabled(count > MIN_BANDS and picked is not None)
        self.remove_button.setToolTip(texts.REMOVE_FEW.format(count=MIN_BANDS) if count <= MIN_BANDS
                                      else texts.REMOVE_BAND_TIP if picked is not None else texts.REMOVE_PICK)
        standard = tuple(self._freqs) == BANDS
        self.standard_button.setEnabled(not standard)
        self.standard_button.setToolTip(texts.STANDARD_ALREADY if standard else texts.STANDARD_TIP)

    def _fit_scroll(self):
        """The band block is as tall as the bands or the tools beside them (the sliders grow into that room), plus the
        sideways scroll bar only while they do not fit."""
        side = self._arrange()
        room = self.width() - 2 * PANEL_MARGIN - (self._tools_width() + 2 * PANEL_GAP + 1 if side else 0)
        needed = self.columns_widget.minimumSizeHint().width() > self.bands_scroll.viewport().width() + 1 \
            if self.bands_scroll.isVisible() else BAND_MIN_WIDTH * len(self._freqs) > room
        bar = self.bands_scroll.horizontalScrollBar().sizeHint().height() if needed else 0
        tall = self.columns_widget.sizeHint().height()
        if side:
            tall = max(tall, self.tools_widget.sizeHint().height())
        self.bands_scroll.setFixedHeight(tall + bar)

    def _tool_widths(self) -> list[int]:
        return [widget.sizeHint().width() for widget in (self.limiter_switch, self.reset_button, self.add_button,
                                                          self.remove_button, self.standard_button)]

    def _tools_width(self) -> int:
        """How wide the tools are when one under another (the widest of them)."""
        return max(self._tool_widths())

    def _arrange(self) -> bool:
        """Tools beside the bands when the bands fit at their narrowest next to them, else in a row under them, but
        only if that row fits (else the page would widen, and then the tools would go back beside the bands, back and
        forth). Returns True for beside."""
        width = self.width()
        need = BAND_MIN_WIDTH * len(self._freqs) + self._tools_width() + 2 * PANEL_MARGIN + 2 * PANEL_GAP + 1
        row = sum(self._tool_widths()) + 4 * self._tools.spacing() + 2 * PANEL_MARGIN
        side = need <= width or row > width
        if side != self._side:                       # only on a change: a new direction lays the panel out again
            self._side = side
            self._inside.setDirection(QBoxLayout.Direction.LeftToRight if side else QBoxLayout.Direction.TopToBottom)
            self._tools.setDirection(QBoxLayout.Direction.TopToBottom if side else QBoxLayout.Direction.LeftToRight)
            self.divider.setVisible(side)
        return side

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_scroll()

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Type.FocusIn, QEvent.Type.MouseButtonPress):   # the band last touched can be removed
            for column in self.columns[:len(self._freqs)]:
                if watched in (column.slider, column.box) and self._picked != column.freq:
                    self._picked = column.freq
                    self._update_band_buttons()
        return False

    # ----- notes -----
    def _say(self, text: str = ''):
        self.band_note.setText(text)
        self.band_note.setVisible(bool(text))

    def set_output_rate(self, rate: int):
        """The sound output's sample rate (from the engine): bands too high for it are switched off there, and said."""
        self._rate = int(rate) if rate else None
        self._update_rate_note()

    def _update_rate_note(self):
        off = [f for f, ok in zip(self._freqs, usable_on(self._rate, self._freqs)) if not ok] if self._rate else []
        if off:
            names = [frequency_name(f) for f in off]
            listed = names[0] if len(names) == 1 else ', '.join(names[:-1]) + texts.AND + names[-1]
            self.rate_note.setText(texts.RATE_NOTE.format(count=len(off), listed=listed,
                                                          rate=frequency_name(self._rate)))
        self.rate_note.setVisible(bool(off))

    # ----- what the user does -----
    @property
    def sliders_shown(self) -> bool:
        return self._sliders_shown

    @property
    def bands_open(self) -> bool:
        """Are the sliders seen (also while they are just closing)?"""
        return not self.bands_widget.isHidden()

    def toggle_sliders(self):
        """Show or hide the sliders. Since V5.2 they open and close over ``motion.NORMAL`` instead of the list below
        jumping; pressing again half-way turns round from where they are."""
        show = not self._sliders_shown
        self._sliders_shown = show
        area = self.bands_widget
        self.toggle_button.set_open(show)
        # turning round half-way starts from the height it has got to (its limit is the animated value)
        start = area.maximumHeight() if motion.running(self, 'reveal') else (0 if show else area.height())
        area.setVisible(True)
        self.bands_shown.emit()
        self._fit_scroll()
        target = area.sizeHint().height() if show else 0
        area.setMaximumHeight(start)

        def done():
            area.setMaximumHeight(16777215)          # QWIDGETSIZE_MAX: free again
            area.setVisible(show)
            self.bands_shown.emit()
        motion.tween(self, 'reveal', start, target, lambda value: area.setMaximumHeight(round(value)),
                     duration=motion.NORMAL, done=done)

    def _changed(self):
        self.changed.emit(*self.state())

    def _slider_moved(self, slider: BandSlider):
        self._refresh(slider)
        self._sync_preset()
        self._turn_on()
        self._changed()

    def _turn_on(self):
        """Someone who moves a slider or picks a preset wants to hear it: the equalizer goes on (v.8.24.0; before, the
        sliders moved and nothing happened). Not for a flat curve: there is nothing to hear."""
        if not self.on() and any(self.gains()):
            self.eq_switch.blockSignals(True)               # one ``changed``, sent by the caller
            self.eq_switch.setChecked(True)
            self.eq_switch.blockSignals(False)
            self._dim(False)
            self._update_limiter()

    def show_held_back(self, db: float):
        """The engine turns the whole song down by this much to make room for the boost at this volume. Said only from
        ``HELD_BACK_FROM`` dB, where it is heard."""
        self._held_back = float(db)
        self._update_limiter()

    def _preset_chosen(self, index: int):
        name = self.preset_box.itemData(index)
        if name in PRESETS:
            self._preferred = None
            self._set_bands(self._freqs, preset_gains(name, self._freqs), glide=True)
            self._turn_on()
            self._changed()
            return
        if isinstance(name, str) and name.startswith(OWN):
            preset = self._own_named(name[len(OWN):])
            if preset is not None:                          # its own bands and levels
                self._preferred = preset['name']
                self._say()
                self._picked = None
                self._set_bands(preset['freqs'], preset['gains'], glide=len(preset['freqs']) == len(self._freqs))
                self._dim(not self.on())
                self._turn_on()
                self._changed()

    # ----- the "⋯" menu: the owner's presets -----
    def _show_preset_menu(self):
        self._fill_preset_menu()
        self.preset_menu.popup(self.preset_more.mapToGlobal(self.preset_more.rect().bottomLeft()))

    def _fill_preset_menu(self):
        """Save as preset…, then Rename and Delete for the owner's preset the list shows (greyed for a built-in one)."""
        menu = self.preset_menu
        menu.clear()
        key = self._shown_key or self._preset_key()
        chosen = key[len(OWN):] if key.startswith(OWN) else None
        shown = chosen.replace('&', '&&') if chosen else None             # a "&" in a name is not a shortcut key
        for command, words in ((SAVE, texts.SAVE_PRESET),
                               (RENAME, texts.RENAME_PRESET.format(name=shown) if chosen else texts.RENAME_PRESET_NONE),
                               (DELETE, texts.DELETE_PRESET.format(name=shown) if chosen else texts.DELETE_PRESET_NONE)):
            action = menu.addAction(words)
            action.setData(command)
            action.setEnabled(command == SAVE or chosen is not None)
            action.triggered.connect(lambda _checked=False, c=command: self.preset_command(c))
            if command == SAVE:
                menu.addSeparator()

    def preset_command(self, name: str):
        """Save as preset… (asks a name), or Rename / Delete the owner's preset the list shows."""
        current = self._shown_key or self._preset_key()
        chosen = current[len(OWN):] if current.startswith(OWN) else None
        if name == SAVE:
            self.ask_name(texts.SAVE_PRESET_TITLE, texts.SAVE_PRESET_LABEL, '', texts.SAVE_BUTTON, self.save_preset)
        elif name == RENAME and chosen is not None:
            self.ask_name(texts.RENAME_PRESET_TITLE, texts.RENAME_PRESET_LABEL.format(name=chosen), chosen,
                          texts.RENAME_BUTTON, lambda typed: self.rename_preset(chosen, typed))
        elif name == DELETE and chosen is not None:
            self.ask_delete(chosen, lambda: self.delete_preset(chosen))

    # ----- the owner's presets -----
    def _own_named(self, name: str) -> dict | None:
        return next((p for p in self._own if p['name'].casefold() == name.casefold()), None)

    def save_preset(self, typed: str) -> bool:
        """Keep the sliders as they are now (bands and levels) as one of the owner's presets, named ``typed``. The name
        of one of their presets replaces that one. A name that cannot be used asks again, saying why. True if saved."""
        try:
            name = check_name(typed)
            if self._own_named(name) is None and len(self._own) >= MAX_OWN:
                raise ValueError(texts.PRESETS_FULL.format(count=MAX_OWN))
        except ValueError as problem:
            self.ask_name(texts.SAVE_PRESET_TITLE, f'{problem}\n\n{texts.SAVE_PRESET_LABEL}', typed, texts.SAVE_BUTTON,
                          self.save_preset)
            return False
        preset = {'name': name, 'freqs': self.freqs(), 'gains': self.gains()}
        old = self._own_named(name)
        if old is not None:
            self._own[self._own.index(old)] = preset
        else:
            self._own.append(preset)
        self._preferred = name
        self._own_changed()
        return True

    def rename_preset(self, old: str, typed: str) -> bool:
        preset = self._own_named(old)
        if preset is None:
            return False
        try:
            name = check_name(typed)
            other = self._own_named(name)
            if other is not None and other is not preset:
                raise ValueError(texts.NAME_TAKEN.format(name=other['name']))
        except ValueError as problem:
            self.ask_name(texts.RENAME_PRESET_TITLE, f'{problem}\n\n{texts.RENAME_PRESET_LABEL.format(name=old)}', typed,
                          texts.RENAME_BUTTON, lambda again: self.rename_preset(old, again))
            return False
        if self._preferred is not None and self._preferred.casefold() == old.casefold():
            self._preferred = name
        preset['name'] = name
        self._own_changed()
        return True

    def delete_preset(self, name: str) -> bool:
        """Remove one of the owner's presets (the built-in ones cannot be). The sliders stay as they are."""
        preset = self._own_named(name)
        if preset is None:
            return False
        self._own.remove(preset)
        if self._preferred is not None and self._preferred.casefold() == name.casefold():
            self._preferred = None
        self._own_changed()
        return True

    def _own_changed(self):
        self._sync_preset(refill=True)
        self.presets_changed.emit(self.own_presets())

    def ask_name(self, title: str, prompt: str, text: str, ok: str, done):
        """Ask for a preset's name; ``done(name)`` runs only on Save/Rename. Opens without waiting (tests replace this
        method)."""
        self._name_dialog = name_dialog(self, title, prompt, text, ok, done)
        return self._name_dialog

    def ask_delete(self, name: str, yes):
        """Ask before deleting one of the owner's presets; ``yes()`` runs only if they agree. Opens without waiting
        (tests replace this method)."""
        box = QMessageBox(QMessageBox.Icon.Question, texts.PRESET_NAME, texts.DELETE_PRESET_QUESTION.format(name=name),
                          parent=self)
        box.setTextFormat(Qt.TextFormat.PlainText)                  # a name is shown as typed, never as markup
        box.setInformativeText(texts.DELETE_PRESET_INFO)
        delete = box.addButton(texts.DELETE_BUTTON, QMessageBox.ButtonRole.DestructiveRole)
        keep = box.addButton(texts.KEEP_BUTTON, QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(keep)
        box.setEscapeButton(keep)
        box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        box.finished.connect(lambda _result: box.clickedButton() is delete and yes())
        box.open()
        self._delete_box = box
        return box

    def reset(self):
        self._set_bands(self._freqs, [0] * len(self._freqs), glide=True)
        self._changed()

    def add_band(self):
        if len(self._freqs) >= MAX_BANDS:
            return
        freq = free_frequency(self._freqs)
        self._say()
        self._picked = freq
        self._set_bands(self._freqs + [freq], self.gains() + [0])
        self._dim(not self.on())
        self.bands_scroll.ensureWidgetVisible(self.columns[self._freqs.index(freq)])
        self._changed()

    def remove_band(self):
        if len(self._freqs) <= MIN_BANDS or self._picked not in self._freqs:
            return
        index = self._freqs.index(self._picked)
        self._say()
        self._picked = None
        self._set_bands(self._freqs[:index] + self._freqs[index + 1:], self.gains()[:index] + self.gains()[index + 1:])
        self._changed()

    def standard_bands(self):
        if tuple(self._freqs) == BANDS:
            return
        gains = [int(round(g)) for g in interpolate(self._freqs, self.gains(), BANDS)]
        self._say()
        self._set_bands(list(BANDS), gains, glide=True)
        self._dim(not self.on())
        self._changed()

    def _frequency_typed(self, column: BandColumn):
        """A frequency typed in a band's box (Enter, or leaving the box). A wrong one is explained and the box shows the
        old frequency again; one another band already has is refused. Then the bands are sorted low to high again and
        the box keeps the focus if it had it."""
        if column not in self.columns[:len(self._freqs)] or column.box.text() == frequency_short(column.freq):
            return
        old = column.freq
        try:
            freq = parse_frequency(column.box.text())
        except ValueError as problem:
            column.box.setText(frequency_short(old))
            self._say(str(problem))
            return
        if freq == old:
            column.box.setText(frequency_short(old))
            self._say()
            return
        if freq in self._freqs:
            column.box.setText(frequency_short(old))
            self._say(texts.BAND_TAKEN.format(name=frequency_name(freq)))
            return
        self._say()
        focused = column.box.hasFocus()
        gains = self.gains()
        freqs = [freq if f == old else f for f in self._freqs]
        self._picked = freq
        self._set_bands(freqs, gains, focus=freq if focused else None)
        self._dim(not self.on())
        self._changed()

    def _on_off_changed(self, on: bool):
        self._dim(not on)
        self._update_limiter()
        self._changed()

    # ----- the limiter -----
    def _show_limiter(self, on: bool):
        self._limiter = bool(on)
        self.limiter_switch.blockSignals(True)
        self.limiter_switch.setChecked(self._limiter)
        self.limiter_switch.blockSignals(False)

    def _update_limiter(self):
        self.limiter_switch.setEnabled(self.on())
        self.limiter_note.setVisible(self.on() and not self._limiter)
        self.room_note.setText(texts.ROOM_NOTE.format(db=round(self._held_back)))
        self.room_note.setVisible(self.on() and self._held_back >= HELD_BACK_FROM)

    def _limiter_changed(self, checked: bool):
        if checked:
            self._limiter = True
            self._update_limiter()
            self._changed()
            return
        self._show_limiter(True)                         # stays on until the owner says yes
        self.ask_limiter_off(self._turn_limiter_off)

    def _turn_limiter_off(self):
        self._show_limiter(False)
        self._update_limiter()
        self._changed()

    def ask_limiter_off(self, yes):
        """Ask before switching the limiter off; ``yes()`` runs only if the owner agrees. Opens without waiting (tests
        replace this method)."""
        box = QMessageBox(QMessageBox.Icon.Warning, texts.LIMITER, texts.LIMITER_QUESTION, parent=self)
        box.setInformativeText(texts.LIMITER_WARNING)
        turn_off = box.addButton(texts.LIMITER_TURN_OFF, QMessageBox.ButtonRole.DestructiveRole)
        keep = box.addButton(texts.LIMITER_KEEP, QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(keep)
        box.setEscapeButton(keep)
        box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        box.finished.connect(lambda _result: box.clickedButton() is turn_off and yes())
        box.open()
        keep.setFocus(Qt.FocusReason.OtherFocusReason)
        self._limiter_box = box
        return box

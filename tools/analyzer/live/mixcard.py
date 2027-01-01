"""The card for one transition (v.8.45.0): its presets, how long it is, what is suggested, Listen. It has two sizes, the owner's wish: a small one beside the
player, and a wide one between the two songs in the list with the big picture of the mix. A key on it goes from one to the other.

Everything on it has a place in both sizes, and ``spread`` (0: small, 1: wide) says how far it is on the way: so the same tiles glide from one place to the
other instead of one card vanishing and another appearing. Where the card itself is: ``mixplace.py``."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QFrame, QLabel, QWidget

from core import theme
from core.widgets import button, label, set_icon

from .. import texts
from ..swappanel import Elided
from . import mixtiles
from .knobs import AUTO, CUT, How
from .mixlength import HEIGHT as LENGTH_HEIGHT, MixLength
from .mixpicture import RULER, MixPicture
from .mixtiles import MixTiles

SMALL_WIDTH = 432               # px
PAD, GAP, HEAD, KEY = 14, 10, 28, 28
NARROW = 480                    # px inside: with less the keys stand under the length
LINES_SMALL, LINES_WIDE = 3, 2          # lines of words there is always room for
PICTURE, PICTURE_LEAST = 118, 60        # px without its ruler: in a low list it is lower


def holds_keyboard(part: QWidget) -> bool:
    """Is the keyboard in this part of the page, or nowhere? (Asked of the window: it also knows while another program is in front.)"""
    now = part.window().focusWidget()
    return now is None or now is part or part.isAncestorOf(now)


class MixCard(QFrame):
    how_chosen = Signal(int, object)        # (id of the song that goes, How)
    listen_wanted = Signal(int)
    size_wanted = Signal(bool)              # wide?
    closed = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.setProperty('role', 'panel')
        self.setAccessibleName(texts.MIX_NAME)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)          # (it has the keyboard only until its presets can be used: no stop for Tab)
        self.one = self.other = None            # the two songs
        self.how, self.look, self.mix = How(), None, None       # chosen; plan.Look; what will be done
        self.unread, self.spread = False, 0.0
        self.name = Elided('', strong=True)
        self.name.setParent(self)
        self.size_key = button('', lambda: self.size_wanted.emit(self.spread < 0.5), 'icon', texts.MIX_GROW, icon='grow')
        self.close_key = button('', self.closed.emit, 'icon', texts.MIX_CLOSE, icon='close')
        self.tiles, self.picture, self.length = MixTiles(), MixPicture(), MixLength()
        self.words: QLabel = label('', 'dim', wrap=True)
        self.words.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.listen_key = button(texts.MIX_LISTEN, lambda: self.listen_wanted.emit(self.one.id), None, texts.LISTEN_TIP, icon='speaker')
        self.auto_key = button(texts.MIX_BACK, lambda: self._choose(How()), 'ghost')
        for part in (self.picture, self.tiles, self.words, self.length, self.size_key, self.close_key, self.listen_key, self.auto_key):
            part.setParent(self)
        for key, words in ((self.size_key, texts.MIX_GROW), (self.close_key, texts.MIX_CLOSE)):
            key.setAccessibleName(words)
        self.tiles.chosen.connect(lambda kind: self._choose(How(kind, self.how.beats)))
        self.length.chosen.connect(lambda beats: self._choose(How(self.how.kind, beats)))
        self.length.moving.connect(self._moving)

    # ----- what is shown -----
    def show_pair(self, number: int, one, other, how: How):
        """The transition into song ``number`` (counted from 1). What the app thinks of it comes later (``show_look``)."""
        new = self.one is None or (self.one.id, self.other.id) != (one.id, other.id)
        self.one, self.other, self.how = one, other, How(*how)
        if new:
            self.look = self.mix = None
            self.unread = False
            self.picture.go_to(None)
        self.name.say(f'{texts.MIX_INTO.format(number=number)}  {other.name}')
        self._show()

    def show_look(self, look, mix):
        """``look``: ``plan.Look`` (None: a song cannot be read); ``mix``: the ``plan.Mix`` that will be made."""
        self.look, self.mix, self.unread = look, mix, look is None
        self._show()
        if self.hasFocus() and look is not None:
            self.tiles.setFocus()

    def _show(self):
        look, how, mix = self.look, self.how, self.mix
        ready = look is not None and mix is not None
        if not ready and holds_keyboard(self):                  # it goes on to other songs: its presets have the keyboard again in a moment
            self.setFocus(Qt.FocusReason.OtherFocusReason)
        self.tiles.setEnabled(ready)
        self.tiles.show_kinds(how.kind, look.works if look else {}, look.suggested if look else AUTO)
        beats = mix.beats if ready else 0
        beat_s = look.beat_s if ready else 0.5
        if ready and not beats and mix.kind != CUT:             # a fade without a beat: counted in what would be beats
            beats = how.beats or max(1, round(mix.seconds / beat_s))
        self.length.setEnabled(ready and mix.kind != CUT)
        self.length.show_length(beats, not how.beats, look.most if ready else 64, beat_s)
        self.picture.show_mix(mix.kind if ready else 'fade', beats or 4, mix.seconds if ready else 16.0,
                              (self.one.name, self.other.name) if self.one else ('', ''))
        self.auto_key.setEnabled(how != How())
        self.words.setText(self._say())
        self.place()

    def _say(self) -> str:
        look = self.look
        if look is None:
            return texts.MIX_UNREAD if self.unread else texts.MIX_READING
        kind = self.how.kind
        why = look.works.get(kind)
        said = texts.MIX_NOT[why] if why else texts.MIX_AUTO.format(kind=texts.MIX_KINDS[look.suggested], why=texts.MIX_WHY[look.why]) if kind == AUTO else texts.MIX_TIPS[kind]
        if kind not in (AUTO, look.suggested):
            said += '\n' + texts.MIX_SUGGESTED.format(kind=texts.MIX_KINDS[look.suggested], why=texts.MIX_WHY[look.why])
        return said

    def _choose(self, how: How):
        if how != self.how and self.one is not None:
            self.how_chosen.emit(self.one.id, how)

    def _moving(self, beats: int):
        """The handle of the length is being dragged."""
        if self.mix is not None and self.look is not None:
            self.picture.show_mix(self.mix.kind, beats, beats * self.look.beat_s, self.picture.names)

    # ----- where everything is -----
    def height_for(self, width: float, wide: bool) -> int:
        return round(self._places(width, wide)['end'])

    room = 1000.0                   # px the list has for the wide card

    def _picture(self, others: float) -> float:
        """How high the picture is beside everything else of the wide card."""
        return max(PICTURE_LEAST, min(PICTURE, self.room - others))

    def _places(self, width: float, wide: bool) -> dict:
        """The rectangle of each part in one of the two sizes, and where the card ends."""
        inside = width - 2 * PAD
        places = {'close': QRectF(width - PAD - KEY + 4, PAD - 4, KEY, HEAD), 'size': QRectF(width - PAD - 2 * KEY + 2, PAD - 4, KEY, HEAD),
                  'name': QRectF(PAD, PAD - 2, inside - 2 * KEY - 6, HEAD - 4)}
        y = PAD + HEAD + 2
        tiles = mixtiles.height_for(inside, wide)
        places['tiles'] = QRectF(PAD, y, inside, tiles)
        y += tiles + GAP
        words = max((LINES_WIDE if wide else LINES_SMALL) * self.words.fontMetrics().lineSpacing() + 2, self.words.heightForWidth(int(inside)))
        under = LENGTH_HEIGHT + (0 if inside >= NARROW else GAP + KEY)
        picture = self._picture(y + RULER + GAP - 2 + words + GAP - 2 + under + PAD - 2) + RULER if wide else 0
        places['picture'] = QRectF(PAD, y, inside, picture)
        y += picture + GAP - 2 if wide else 0
        places['words'] = QRectF(PAD, y, inside, words)
        y += words + GAP - 2
        keys = [key.sizeHint().width() for key in (self.listen_key, self.auto_key)]
        beside = wide and inside >= NARROW                      # the length and the keys in one row
        if beside:
            room = min(360.0, inside - sum(keys) - 34)
            places['length'] = QRectF(PAD, y, room, LENGTH_HEIGHT)
            places['auto'] = QRectF(width - PAD - keys[1], y + 9, keys[1], KEY)
            places['listen'] = QRectF(width - PAD - keys[1] - 8 - keys[0], y + 9, keys[0], KEY)
            y += LENGTH_HEIGHT
        else:
            places['length'] = QRectF(PAD, y, inside, LENGTH_HEIGHT)
            y += LENGTH_HEIGHT + GAP
            places['listen'] = QRectF(PAD, y, keys[0], KEY)
            places['auto'] = QRectF(width - PAD - keys[1], y, keys[1], KEY)
            y += KEY
        places['end'] = y + PAD - 2
        return places

    def set_spread(self, spread: float, widths: tuple[float, float]):
        """``widths``: of the small and of the wide card."""
        self.spread, self.widths = spread, widths
        wide = spread > 0.5
        words = texts.MIX_SHRINK if wide else texts.MIX_GROW
        if self.size_key.accessibleName() != words:
            set_icon(self.size_key, 'shrink' if wide else 'grow')
            self.size_key.setAccessibleName(words)
            self.size_key.setToolTip(words)
        self.place()

    widths = (float(SMALL_WIDTH), 800.0)

    def place(self):
        small, wide = (self._places(width, big) for width, big in zip(self.widths, (False, True)))
        self.tiles.sizes = self.widths[0] - 2 * PAD, self.widths[1] - 2 * PAD
        self.tiles.spread = self.spread
        for name, part in (('close', self.close_key), ('size', self.size_key), ('name', self.name), ('tiles', self.tiles), ('picture', self.picture),
                           ('words', self.words), ('length', self.length), ('listen', self.listen_key), ('auto', self.auto_key)):
            now = QRectF(*(a + (b - a) * self.spread for a, b in zip(small[name].getRect(), wide[name].getRect()))).toRect()
            if part.geometry() != now:
                part.setGeometry(now)
        self.picture.settled = None if self.spread in (0, 1) else wide['picture'].toRect().size()
        self.picture.setVisible(self.spread > 0.05)
        self.tiles.lay_out()
        self.tiles.update()

    def order_tabs(self, after: QWidget):
        """Tab goes through it from top to bottom, its size and Close at the end; ``after``: what comes before it on the page."""
        order = [after, self.tiles.focusProxy(), self.length, self.listen_key, self.auto_key, self.size_key, self.close_key]
        for before, then in zip(order, order[1:]):
            QWidget.setTabOrder(before, then)

    def resizeEvent(self, event):           # noqa: N802 (Qt's name)
        super().resizeEvent(event)
        self.place()

    def paintEvent(self, event):            # noqa: N802 (Qt's name)
        super().paintEvent(event)
        painter = QPainter(self)                                # a stronger edge: it lies over other things
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(theme.PALETTE['line_strong']), 1))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), theme.RADIUS_PANEL, theme.RADIUS_PANEL)

    def keyPressEvent(self, event):         # noqa: N802 (Qt's name)
        if event.key() == Qt.Key.Key_Escape:
            self.closed.emit()
            return
        super().keyPressEvent(event)

"""The tour's card: title, one or two sentences, which step it is, Back, Next and Close. It has the keyboard while a tour runs."""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from core.widgets import button, label, panel

from ..activity import tell_reader
from . import texts

WIDTH = 344                     # px, or as wide as its buttons need


class Card(QWidget):
    next_wanted = Signal()
    back_wanted = Signal()
    close_wanted = Signal()
    offer_wanted = Signal()

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        frame = panel()
        outer.addWidget(frame)
        box = QVBoxLayout(frame)
        box.setContentsMargins(16, 12, 12, 12)
        box.setSpacing(8)
        top = QHBoxLayout()
        self.title = label('', 'section', wrap=True)
        top.addWidget(self.title, 1)
        self.close_button = button('', self.close_wanted.emit, 'icon', texts.CLOSE_TIP, icon='close')
        self.close_button.setAccessibleName(texts.CLOSE)
        top.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignTop)
        box.addLayout(top)
        self.text = label('', wrap=True)
        box.addWidget(self.text)
        self.menu_note = label('', 'dim', wrap=True)
        box.addWidget(self.menu_note)
        self.offer = button('', self.offer_wanted.emit, None, '', icon='question')
        offer = QHBoxLayout()
        offer.addWidget(self.offer)
        offer.addStretch()
        box.addLayout(offer)
        box.addSpacing(4)
        self.note = label('', 'dim', wrap=True)         # e.g. that the songs are an example, when it has no room beside the number
        box.addWidget(self.note)
        foot = QHBoxLayout()
        foot.setSpacing(6)
        self.count = label('', 'dim')
        foot.addWidget(self.count)
        foot.addStretch()
        self.back = button(texts.BACK, self.back_wanted.emit, 'ghost')
        self.next = button(texts.NEXT, self.next_wanted.emit, 'primary')
        foot.addWidget(self.back)
        foot.addWidget(self.next)
        box.addLayout(foot)
        self._count = self._note = ''
        self.buttons: list[QPushButton] = [self.next, self.offer, self.back, self.close_button]      # as Tab goes round
        for each in self.buttons:
            each.installEventFilter(self)

    def say(self, title: str, text: str, number: int, total: int, note: str = '', offer: str = ''):
        """Show a step, give the keyboard to Next and have a screen reader say the words."""
        self.title.setText(title)
        self.text.setText(text)
        self.menu_note.setVisible(False)
        self.offer.setText(offer.replace('&', '&&'))
        self.offer.setVisible(bool(offer))
        self._count, self._note = texts.COUNT.format(number=number, total=total), note
        self.back.setEnabled(number > 1)
        self.next.setText(texts.DONE if number == total else texts.NEXT)
        self.fit()
        self.setAccessibleName(title)
        self.setAccessibleDescription(text)
        self.next.setAccessibleDescription(f'{title}. {text}')
        self.take_keyboard()
        tell_reader(self, ' '.join(filter(None, (f'{title}.', text, note, self._count))))

    def say_menu(self, names: list[str]):
        """The controls that are in the "…" menu now ('' for none)."""
        words = '' if not names else (texts.IN_MENU if len(names) == 1 else texts.IN_MENU_MORE).format(names='”, “'.join(names))
        if words != self.menu_note.text() or bool(words) == self.menu_note.isHidden():
            self.menu_note.setText(words)
            self.menu_note.setVisible(bool(words))
            self.fit()

    def fit(self):
        """As high as the words need at this width (a little wider where the skin's letters make the buttons so); the note stands beside
        the number if there is room for it."""
        self.ensurePolished()
        for each in (self.count, self.back, self.next):
            each.ensurePolished()
        self.count.setText(f'{self._count}  ·  {self._note}' if self._note else self._count)
        row = self.count.parentWidget().layout().contentsMargins()
        others = row.left() + row.right() + self.back.sizeHint().width() + self.next.sizeHint().width() + 4 * 6 + 2
        beside = others + self.count.sizeHint().width() <= WIDTH
        if not beside:
            self.count.setText(self._count)
        width = max(WIDTH, others + self.count.sizeHint().width())
        self.setFixedWidth(width)
        self.note.setText('' if beside else self._note)
        self.note.setVisible(not beside)
        for layout in (self.layout().itemAt(0).widget().layout(), self.layout()):
            layout.invalidate()
            layout.activate()
        self.setFixedHeight(self.layout().totalHeightForWidth(width))

    # ----- the keyboard -----
    def take_keyboard(self):
        self.next.setFocus(Qt.FocusReason.OtherFocusReason)

    def focusNextPrevChild(self, forward: bool) -> bool:    # noqa: N802 (Qt's name)
        """Tab goes round inside the card: what is under the tour is not for now."""
        usable = [each for each in self.buttons if each.isVisible() and each.isEnabled()]
        now = next((n for n, each in enumerate(usable) if each.hasFocus()), 0)
        if usable:
            usable[(now + (1 if forward else -1)) % len(usable)].setFocus(
                Qt.FocusReason.TabFocusReason if forward else Qt.FocusReason.BacktabFocusReason)
        return True

    def eventFilter(self, watched, event):      # noqa: N802 (Qt's name)
        kind = event.type()
        if kind == QEvent.Type.ShortcutOverride:
            if event.matches(QKeySequence.StandardKey.Quit) or event.matches(QKeySequence.StandardKey.Close):
                return False
            event.accept()                      # the window's own shortcuts wait until the tour is over
            return True
        if kind != QEvent.Type.KeyPress:
            return False
        key = event.key()
        if key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab, Qt.Key.Key_Space):
            return False
        if event.isAutoRepeat():                # a key that is held goes one step, not to the end
            return True
        if key == Qt.Key.Key_Escape:
            self.close_wanted.emit()
        elif key == Qt.Key.Key_Left:
            if self.back.isEnabled():
                self.back_wanted.emit()
        elif key == Qt.Key.Key_Right:
            self.next_wanted.emit()
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            watched.click()                     # Next has the keyboard, unless somebody went on with Tab
        return True

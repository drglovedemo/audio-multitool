"""Settings begins with an overview (v.8.29.0): a row for each section, saying how things stand in it, and a search over all of them.

``Overview`` shows one of three things in the page's column:
- the overview: the search box and the sections' rows;
- one section, with "All settings" to go back (Esc does too);
- while something is typed: the real settings that have those words, from every section, ready to be changed right there.

The page (``settings_page.py``) makes the settings themselves and puts them in the groups it gets from ``add_section``. Nothing here
knows what a setting does.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QScrollArea, QVBoxLayout, QWidget

from core import icons, motion, theme
from core.widgets import FoldRow, SettingGroup, SettingRow, add_box_button, add_shortcut, button, label, set_role, shortcut_text, tell_reader

from . import texts
from .parts import StatusLabel, set_problem

SPACING = 24                # px between the groups
ICON = 20                   # px: a section's icon
GLASS = 32                  # px: the place of the magnifying glass in the search box
FIND_KEYS = 'Ctrl+F'
WORD = re.compile(r'\w+')


def plain(text: str) -> str:
    """Small letters without accents, so "musica" finds "Música"."""
    return ''.join(letter for letter in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(letter))


class SectionRow(SettingRow):
    """A section in the overview: click anywhere on it, or Tab to its › and press Space."""
    opened = Signal()

    def __init__(self, title: str, icon: str):
        self.now = StatusLabel()
        super().__init__(title, self.now)
        self.setProperty('fold', True)                      # the hover look of a row that can be clicked
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        for words in (self.title, self.now):
            words.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        picture = QLabel()
        picture.setFixedWidth(ICON + 8)
        picture.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        theme.bind(picture, lambda: picture.setPixmap(icons.line_icon(icon, theme.PALETTE['text'], ICON)))
        self.line.insertWidget(0, picture)
        self.go = button('', self.opened.emit, 'icon', icon='chevron_right')
        self.go.setAccessibleName(title)
        self.add(self.go)

    def say(self, text: str, role: str = 'dim'):
        self.now.setText(text)
        set_role(self.now, role)
        self.go.setAccessibleDescription(text)
        set_problem(self, role == 'error')

    def mousePressEvent(self, event):       # noqa: N802 (Qt's name)
        event.accept()                      # so the release comes here

    def mouseReleaseEvent(self, event):     # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.opened.emit()
        event.accept()


@dataclass
class _Section:
    title: str
    row: SectionRow
    body: QWidget
    now: object                                     # () -> (text, role): how things stand in it
    groups: list[SettingGroup] = field(default_factory=list)


class Overview(QWidget):
    def __init__(self, scroll: QScrollArea):
        super().__init__()
        self.scroll = scroll
        self.sections: dict[str, _Section] = {}
        self.open_key: str | None = None            # the section that is open (None: the overview, or a search)
        self._offered: list[SettingRow] | None = None       # the rows this computer has; the others stay hidden
        self._words: dict[int, str] = {}            # id(row) -> more words it is found by
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING)
        self.back = button(texts.ALL_SETTINGS, self.home, 'ghost', icon='back')
        self.back_line = QWidget()
        line = QHBoxLayout(self.back_line)
        line.setContentsMargins(0, 0, 0, 0)
        line.addWidget(self.back)
        line.addStretch()
        layout.addWidget(self.back_line)
        self.back_line.setVisible(False)
        self.box = QLineEdit()
        self.box.setPlaceholderText(texts.FIND_SETTING)
        self.box.setAccessibleName(texts.FIND_SETTING)
        self.box.setToolTip(texts.FIND_SETTING_TIP.format(keys=shortcut_text(FIND_KEYS)))
        self.box.textChanged.connect(self._typed)
        self.clear_button = add_box_button(self.box, QIcon(), texts.FIND_SETTING_CLEAR, texts.FIND_SETTING_CLEAR, self.box.clear)
        glass = QLabel()                        # (a picture: Qt's own icon in a text box is a button without a name)
        glass.setFixedWidth(GLASS)
        glass.setAlignment(Qt.AlignmentFlag.AlignCenter)
        glass.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.box.layout().insertWidget(0, glass)
        self.box.setTextMargins(GLASS - 4, 0, 0, 0)

        def draw():
            glass.setPixmap(icons.line_icon('search', theme.PALETTE['muted'], 16))
            self.clear_button.setIcon(QIcon(icons.line_icon('close', theme.PALETTE['muted'], 14)))
        theme.bind(self.box, draw)
        layout.addWidget(self.box)
        self.nothing = label('', 'dim', True)
        self.nothing.setTextFormat(Qt.TextFormat.PlainText)         # it repeats what was typed
        layout.addWidget(self.nothing)
        self.nothing.setVisible(False)
        self.list = SettingGroup('')
        self.list.heading.setVisible(False)
        layout.addWidget(self.list)
        layout.addStretch(1)

    # ----- filling it (the page does, once) -----
    def add_section(self, key: str, title: str, icon: str, now, *headings: str) -> list[SettingGroup]:
        """A section and its groups, one per heading."""
        row = SectionRow(title, icon)
        row.opened.connect(lambda: self.open(key))
        self.list.add(row)
        body = QWidget()
        inside = QVBoxLayout(body)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.setSpacing(SPACING)
        section = self.sections[key] = _Section(title, row, body, now)
        for heading in headings:
            group = SettingGroup(heading)
            inside.addWidget(group)
            section.groups.append(group)
        self.layout().insertWidget(self.layout().count() - 1, body)
        body.setVisible(False)
        return section.groups

    def also_found_by(self, row: SettingRow, words: str):
        self._words[id(row)] = words

    def finish(self):
        """Every setting is in its place."""
        self._offered = [row for group in self._groups() for row in group.rows if not row.isHidden()]
        for group in (*self._groups(), self.list):
            group.line_up()
        add_shortcut(self, FIND_KEYS, self.find, what=texts.FIND_SETTING)
        for part in (self, self.box):
            part.installEventFilter(self)

    def _groups(self) -> list[SettingGroup]:
        return [group for section in self.sections.values() for group in section.groups]

    # ----- what is shown -----
    def refresh(self):
        """How things stand, in every section's row."""
        for section in self.sections.values():
            section.row.say(*section.now())

    def home(self):
        """The overview, without a search."""
        if self.box.text():
            self.box.clear()
        self._show(None)

    def open(self, key: str):
        if self.box.text():
            self.box.clear()
        self._show(key)

    def go_to(self, widget: QWidget):
        """Open the section this widget is in and scroll to it."""
        key = next(key for key, section in self.sections.items() if section.body.isAncestorOf(widget))
        self.open(key)
        motion.settle(widget)
        self.scroll.ensureWidgetVisible(widget)

    def find(self):
        self.home()
        self.box.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.box.selectAll()

    def _show(self, key: str | None):
        if key == self.open_key:
            return
        before, self.open_key = self.open_key, key
        with motion.blend(self.scroll):
            self._arrange()
            if key is None:
                self.refresh()
            motion.settle(self)
            self.scroll.verticalScrollBar().setValue(0)
        # the keyboard goes on from where it was
        if key is not None:
            self.back.setFocus(Qt.FocusReason.OtherFocusReason)
        elif before is not None:
            self.sections[before].row.go.setFocus(Qt.FocusReason.OtherFocusReason)

    def _arrange(self):
        """Show and hide the parts for the open section, the search or the overview."""
        words = WORD.findall(plain(self.box.text()))
        self.back_line.setVisible(self.open_key is not None)
        self.box.setVisible(self.open_key is None)
        self.clear_button.setVisible(bool(self.box.text()))
        self.list.setVisible(self.open_key is None and not words)
        found = False
        for key, section in self.sections.items():
            inside = False
            for group in section.groups:
                shown = [row for row in group.rows if row in self._offered
                         and (not words or self._has(row, words, section, group))]
                for row in group.rows:
                    row.setVisible(row in shown)
                    if isinstance(row, FoldRow):
                        row.body.setVisible(row in shown and row.is_open())
                group.setVisible(bool(shown))
                group.line_up()
                inside = inside or bool(shown)
            section.body.setVisible(inside if words else key == self.open_key)
            found = found or inside
        self.nothing.setText(texts.FIND_SETTING_NONE.format(text=self.box.text().strip()[:60]) if words and not found else '')
        if words and not found and self.nothing.isHidden():
            tell_reader(self.nothing, self.nothing.text())
        self.nothing.setVisible(bool(words) and not found)

    # ----- the search -----
    def _typed(self, _text: str):
        if self.box.text() and self.open_key is not None:
            self.open_key = None
        self._arrange()
        self.scroll.verticalScrollBar().setValue(0)

    def _has(self, row: SettingRow, words: list[str], section: _Section, group: SettingGroup) -> bool:
        """Does this setting have every word (or a word that begins with it) in its name, its notes, the names of what folds
        out of it, or the headings over it?"""
        inside = row.body.findChildren(SettingRow) if isinstance(row, FoldRow) else []
        parts = [section.title, group.heading.text(), row.title.text(), self._words.get(id(row), ''),
                 *(note.text() for note in row.note_labels), *(one.title.text() for one in inside)]
        text = WORD.findall(plain(' '.join(parts)))
        return all(any(own.startswith(word) for own in text) for word in words)

    def eventFilter(self, part, event):     # noqa: N802 (Qt's name)
        if part is self.box and event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape and self.box.text():
            self.box.clear()
            return True
        return False

    def keyPressEvent(self, event):         # noqa: N802
        if event.key() == Qt.Key.Key_Escape and self.open_key is not None:
            self.home()
            return
        super().keyPressEvent(event)

"""What ``design/shots_qt.py`` takes pictures of. Each scene gets the (hidden) main window and a temp folder, sets the
app up, and returns the widget to photograph (None = the whole window). Development only, never imported by the app.

Add a scene per state worth seeing (a full list, a selection, an error...). Scenes must not open dialogs: nobody can
close one in a hidden window. Each area keeps its own scenes in ``design/scenes_<area>.py`` (a ``SCENES`` dict, same
form): they are picked up here, so work on different pages never edits the same file.
"""
from __future__ import annotations

from PySide6.QtWidgets import (QComboBox, QGridLayout, QLineEdit, QProgressBar, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget, QCheckBox, QHBoxLayout)


def _page(tool_id: str):
    def scene(window, temp):
        window.show_tool(tool_id)
    return scene


def gallery(window, temp):
    """Every shared control in its resting, on and disabled looks (hover and focus need a real mouse and keyboard)."""
    from PySide6.QtGui import QBrush, QColor
    from core import theme, widgets
    from core.widgets import (FoldButton, MenuButton, SettingGroup, SettingRow, SplitButton, Switch, button, label,
                              style_table)
    root = QWidget()
    root.setObjectName('Page')
    root.resize(1100, 820)
    outer = QVBoxLayout(root)
    outer.setContentsMargins(24, 20, 24, 20)
    outer.setSpacing(14)
    outer.addWidget(label('Controls', 'title'))
    grid = QGridLayout()
    grid.setHorizontalSpacing(10)
    grid.setVerticalSpacing(10)
    outer.addLayout(grid)
    kinds = [('Main', 'primary', 'Save all changes'), ('Normal', None, 'Add files…'), ('Quiet', 'ghost', 'Reorder'),
             ('Danger', 'danger', 'Clear all metadata…')]
    for row, (name, role, text) in enumerate(kinds):
        grid.addWidget(label(name, 'dim'), row, 0)
        grid.addWidget(button(text, None, role), row, 1)
        off = button(text, None, role)
        off.setEnabled(False)
        grid.addWidget(off, row, 2)
        checked = button(text, None, role)
        checked.setCheckable(True)
        checked.setChecked(True)
        grid.addWidget(checked, row, 3)
    grid.addWidget(label('Split, menu, fold', 'dim'), 4, 0)
    grid.addWidget(SplitButton('Download', None, 'More ways to download'), 4, 1)
    grid.addWidget(MenuButton('Export for'), 4, 2)
    grid.addWidget(FoldButton('Adjust bands'), 4, 3)
    grid.addWidget(label('Segments', 'dim'), 5, 0)
    grid.addWidget(widgets.Segmented([('audio', 'Audio'), ('video', 'Video')], 'audio'), 5, 1)

    fields = QGridLayout()
    fields.setHorizontalSpacing(10)
    fields.setVerticalSpacing(8)
    outer.addLayout(fields)
    album = QLineEdit('Con Todo El Mundo')
    several = QLineEdit()
    several.setPlaceholderText('Several values')
    wrong = QLineEdit('2O18')
    wrong.setProperty('error', True)
    dead = QLineEdit('Khruangbin')
    dead.setEnabled(False)
    genre = QComboBox()
    genre.addItems(['Psychedelic Soul', 'Electronic', 'Hip Hop'])
    for column, (name, widget) in enumerate([('Album', album), ('Title', several), ('Year', wrong),
                                             ('Disabled', dead), ('Genre', genre)]):
        fields.addWidget(label(name, 'dim'), 0, column)
        fields.addWidget(widget, 1, column)
    fields.addWidget(label('Year must be a number like 2018', 'error'), 2, 2)

    toggles = QHBoxLayout()
    toggles.setSpacing(18)
    outer.addLayout(toggles)
    toggles.addWidget(Switch('Equalizer', True))
    toggles.addWidget(Switch('Normalize loudness', False))
    off_switch = Switch('Start with Windows', True)
    off_switch.setEnabled(False)
    toggles.addWidget(off_switch)
    ticked = QCheckBox('Write cover into file')
    ticked.setChecked(True)
    toggles.addWidget(ticked)
    toggles.addWidget(QCheckBox('Keep originals'))
    bar = QProgressBar()
    bar.setValue(45)
    bar.setFixedWidth(180)
    toggles.addWidget(bar)
    toggles.addStretch()

    table = QTableWidget(5, 5)
    style_table(table)
    table.setHorizontalHeaderLabels(['File', 'Title', 'Artist', 'Album', 'Status'])
    rows = [('01 Como Me Quieres.flac', 'Cómo Me Quieres', 'Khruangbin', 'Con Todo El Mundo', ''),
            ('02 Lady and Man.flac', 'Lady and Man', 'Khruangbin', 'Con Todo El Mundo', 'Unsaved'),
            ('03 Maria Tambien.flac', 'Maria También', 'Khruangbin', 'Con Todo El Mundo', 'Unsaved'),
            ('04 Kerala.flac', 'Kerala', 'Bonobo', 'Migration', 'Saved'),
            ('Unknown - track_0042.m4a', '', '', '', 'Failed')]
    for r, values in enumerate(rows):
        for c, value in enumerate(values):
            item = QTableWidgetItem(value)
            if values[4] == 'Unsaved' and c == 1:
                item.setBackground(QBrush(QColor(theme.CHANGED)))
            if c == 4 and value == 'Failed':
                item.setForeground(QBrush(QColor(theme.ERROR)))
            table.setItem(r, c, item)
    table.setColumnWidth(0, 230)
    table.setColumnWidth(1, 180)
    table.setColumnWidth(2, 140)
    table.setColumnWidth(3, 180)
    table.selectRow(2)
    outer.addWidget(table, 1)

    group = SettingGroup('Downloads')
    group.add(SettingRow('Downloads at once', 'Lower it if a site starts refusing downloads.', button('3')))
    group.add(SettingRow('Open folder when done', '', Switch('', True)))
    group.line_up()
    outer.addWidget(group)
    from PySide6.QtCore import Qt
    root.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    root.show()
    window._gallery = root          # kept alive until the picture is taken
    return root


SCENES = {
    'download': _page('downloader'),
    'library': _page('library'),
    'convert': _page('converter'),
    'bpm-key': _page('analyzer'),
    'player': _page('player'),
    'settings': _page('settings'),
    'gallery': gallery,
}


def _more_scenes():
    """Scenes from ``design/scenes_<area>.py`` files, in name order."""
    import importlib
    from pathlib import Path
    for path in sorted(Path(__file__).parent.glob('scenes_*.py')):
        module = importlib.import_module(f'design.{path.stem}')
        SCENES.update(getattr(module, 'SCENES', {}))


_more_scenes()

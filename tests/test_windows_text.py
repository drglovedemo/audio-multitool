"""Text on Windows (v.8.25.3): laid on the rows of pixels and one step heavier, because usual Windows screens have few pixels.
Everywhere else the app's text stays exactly as it was."""
from __future__ import annotations

import re

import pytest
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QTreeWidget

from core import fonts, skins, system, theme
from core.style import AppStyle
from core.widgets import button, label

pytestmark = pytest.mark.gui
CRISP, PLAIN = QFont.HintingPreference.PreferVerticalHinting, QFont.HintingPreference.PreferDefaultHinting


@pytest.fixture
def look(qapp, monkeypatch):
    """look(skin, windows=True): the app's look as it is there."""
    style, font, sheet = qapp.style().name(), qapp.font(), qapp.styleSheet()

    def put_on(skin, windows=True):
        monkeypatch.setattr(system, 'IS_WINDOWS', windows)
        fonts.load()
        qapp.setStyle(AppStyle())
        theme.apply('light', skin=skin)
        return qapp
    yield put_on
    monkeypatch.undo()
    theme.apply('light', skin='silver')
    theme.plain()
    qapp.setStyle(style)
    qapp.setFont(font)
    qapp.setStyleSheet(sheet)


def weights(sheet: str) -> list[int]:
    return [int(found) for found in re.findall(r'font-weight:\s*(\d+)', sheet)]


@pytest.mark.parametrize('name', skins.NAMES)
def test_the_font_on_windows(look, name):
    look(name)
    font, wanted = theme.app_font(), skins.get(name).windows_weight
    assert font.hintingPreference() == CRISP and font.weight() == wanted
    if not system.IS_MAC:
        have = {QFontDatabase.weight(font.family(), style) for style in QFontDatabase.styles(font.family())}
        assert wanted in {int(weight) for weight in have}, 'the skin does not bring this weight: Windows would make it up'


@pytest.mark.parametrize('name', skins.NAMES)
def test_nothing_changes_anywhere_else(look, name, monkeypatch):
    look(name, windows=False)
    font, sheet = theme.app_font(), theme.build_qss(theme.PALETTE)
    assert font.hintingPreference() == PLAIN and font.weight() == QFont.Weight.Normal
    monkeypatch.setattr(system, 'IS_WINDOWS', True)
    on_windows = theme.build_qss(theme.PALETTE)
    assert re.sub(r'font-weight:\s*\d+', '', on_windows) == re.sub(r'font-weight:\s*\d+', '', sheet)      # only weights differ
    pairs = set(zip(weights(sheet), weights(on_windows)))
    assert all(there == here or (here, there) in ((400, 500), (500, 600)) for here, there in pairs), pairs


@pytest.mark.skipif(not system.IS_WINDOWS, reason='what Windows shows')
@pytest.mark.parametrize('name', skins.NAMES)
def test_fonts_of_the_style_sheet_and_of_lists_are_crisp_too(look, qtbot, name):
    look(name)
    for widget in (label('Title', 'title'), label('dim', 'dim'), button('Save', role='primary'), QTreeWidget()):
        qtbot.addWidget(widget)
        widget.ensurePolished()
        assert widget.font().hintingPreference() == CRISP, type(widget).__name__


@pytest.mark.skipif(not system.IS_WINDOWS, reason='what Windows shows')
@pytest.mark.parametrize('name', skins.NAMES)
def test_what_is_open_or_chosen_still_stands_out(look, qtbot, name):
    """The open page's name is heavier than the others' (Monochrome turns its colours round instead)."""
    look(name)
    here, there = button('Player'), button('Player')
    for item in (here, there):
        qtbot.addWidget(item)
        item.setProperty('nav', True)
        item.setCheckable(True)
    here.setChecked(True)
    for item in (here, there):
        item.ensurePolished()
        item.style().unpolish(item)
        item.style().polish(item)
    nav = [rule for rule in theme.current_qss().split('}') if '[nav="true"]' in rule and 'font-weight' in rule]
    rest = [weights(rule)[0] for rule in nav if ':checked' not in rule][-1]
    opened = [weights(rule)[0] for rule in nav if ':checked' in rule][-1]
    assert opened > rest or name == 'mono' and theme.PALETTE['nav_ink'] != theme.PALETTE['nav_text']

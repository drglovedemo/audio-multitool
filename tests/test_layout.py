"""The smallest window and table columns (UX-11 and UX-12 of the V3.85 UI audit).

Sizes are measured with the style sheet at Windows / real-Mac scale (``scale_points(..., 1.0)``), as docs/lessons.md
(section 16) explains: the offscreen platform would otherwise draw Mac text a third too big.
"""
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QAbstractButton, QFileDialog, QPushButton, QWidget

from app import titlebar
from app.window import MainWindow
from core import motion, settings, theme
from core.columns import Columns
from core.flow import FlowRow

pytestmark = pytest.mark.gui
PAGES = ('downloader', 'library', 'converter', 'analyzer', 'player', 'settings')


@pytest.fixture
def styled(qapp):
    old = qapp.styleSheet()
    qapp.setStyleSheet(theme.scale_points(theme.build_qss(theme.PALETTE), 1.0))
    yield qapp
    qapp.setStyleSheet(old)


@pytest.fixture
def window(qtbot, styled, monkeypatch):
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    win = MainWindow()
    qtbot.addWidget(win)
    win.resize(960, 600)
    win.show()
    qtbot.waitExposed(win)
    return win


def cut_off(page: QWidget) -> list[str]:
    """Visible buttons narrower than their own words need (what "nload as al" looked like)."""
    return [f'{b.text()!r}: {b.width()} < {b.sizeHint().width()}' for b in page.findChildren(QAbstractButton)
            if b.isVisibleTo(page) and b.text().strip() and b.width() < b.sizeHint().width() - 2]


@pytest.mark.skipif(not titlebar.IS_WINDOWS, reason='Windows draws its own window buttons')
def test_window_buttons_fit_and_follow_the_window_state(qtbot, window):
    bar = window.title_bar
    minimize, maximize, close = bar.buttons.values()
    assert [button.accessibleName() for button in (minimize, maximize, close)] == ['Minimize', 'Maximize', 'Close']
    assert all(bar.rect().contains(button.geometry()) and not button.icon().isNull() for button in bar.buttons.values())
    assert close.geometry().right() == bar.rect().right()

    qtbot.mouseClick(maximize, Qt.MouseButton.LeftButton)
    assert window.isMaximized() and maximize.accessibleName() == maximize.toolTip() == 'Restore'
    qtbot.mouseClick(maximize, Qt.MouseButton.LeftButton)
    assert not window.isMaximized() and maximize.accessibleName() == 'Maximize'
    qtbot.mouseClick(minimize, Qt.MouseButton.LeftButton)
    assert window.isMinimized()
    window.showNormal()


@pytest.mark.skipif(not titlebar.IS_WINDOWS, reason='F11 is the Windows fullscreen shortcut')
@pytest.mark.parametrize('maximized', [False, True])
def test_f11_restores_the_previous_window_state(qtbot, window, maximized):
    normal_geometry = window.geometry()
    if maximized:
        window.showMaximized()
    window.activateWindow()
    qtbot.waitUntil(window.isActiveWindow)

    qtbot.keyClick(window, Qt.Key.Key_F11)
    assert window.isFullScreen() and not window.title_bar.isVisible()
    assert window.centralWidget().graphicsEffect() is None

    qtbot.keyClick(window, Qt.Key.Key_F11)
    assert not window.isFullScreen() and window.title_bar.isVisible()
    assert window.isMaximized() == maximized
    window.showNormal()
    assert window.geometry() == normal_geometry


@pytest.mark.skipif(not titlebar.IS_WINDOWS, reason='The fullscreen fade is used on Windows')
def test_fullscreen_fade_finishes_if_turned_off_midway(qtbot, window, monkeypatch):
    central = window.centralWidget()
    monkeypatch.setenv(motion.ENV, 'on')
    window.title_bar.toggle_fullscreen()
    assert window.isFullScreen() and motion.running(central, 'fullscreen') is not None

    monkeypatch.setenv(motion.ENV, 'off')
    window.title_bar.toggle_fullscreen()
    assert not window.isFullScreen()
    assert motion.running(central, 'fullscreen') is None and central.graphicsEffect() is None


@pytest.mark.parametrize('tool', PAGES)
def test_every_button_is_whole_at_960_by_600(qtbot, in_language, window, tool):
    window.show_tool(tool)
    if tool == 'player':
        window.tool_widgets['player'].eq_panel.toggle_button.click()
    qtbot.wait(30)
    page = window.stack.currentWidget()
    assert cut_off(page) == []


def too_wide(win) -> str:
    """Which parts set the window's minimum width (for the message when it is more than 960 px)."""
    parts = [f'window {win.width()}×{win.height()}, needs {win.minimumSizeHint().width()}']
    for index in range(win.stack.count()):
        page = win.stack.widget(index)
        parts.append(f'{type(page).__name__} {page.minimumSizeHint().width()}')
        rows = sorted(((child.minimumSizeHint().width(), type(child).__name__, getattr(child, 'text', lambda: '')())
                       for child in page.findChildren(QWidget) if child.isVisibleTo(page)), reverse=True)[:3]
        parts.append(f'   widest parts: {rows}')
    return '\n'.join(parts)


# Windows text is already the wider kind, so the 30% wider check only means something on a Mac.
@pytest.mark.parametrize('scale', [1.0] + ([1.3] if not hasattr(__import__('os'), 'startfile') else []))
def test_every_page_fits_a_960_wide_window_even_with_wider_text(qtbot, qapp, monkeypatch, in_language, scale):
    """Windows draws the same text wider than a Mac (GitHub's Windows check caught Convert and BPM & Key making the
    window wider than 960 px). With text 30% wider, the window still shrinks to 960 and no button is cut off."""
    old = qapp.styleSheet()
    qapp.setStyleSheet(theme.scale_points(theme.build_qss(theme.PALETTE), scale))
    try:
        monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
        win = MainWindow()
        qtbot.addWidget(win)
        win.resize(960, 600)
        win.show()
        qtbot.waitExposed(win)
        assert win.minimumSizeHint().width() <= 960 and win.width() == 960, too_wide(win)
        for tool in PAGES:
            win.show_tool(tool)
            qtbot.wait(10)
            assert cut_off(win.stack.currentWidget()) == [], tool
    finally:
        qapp.setStyleSheet(old)


def test_download_is_one_row_and_its_bottom_row_wraps_instead_of_squeezing(qtbot, window):
    tab = window.tool_widgets['downloader']
    window.show_tool('downloader')
    qtbot.wait(30)
    arrow = tab.download_arrow                              # (the test font is big: the row may wrap here)
    assert tab.width() - (arrow.mapTo(tab, QPoint()).x() + arrow.width()) <= 30     # Download stays on the right
    tab.set_more_open(True)                                 # More options fits too
    qtbot.wait(30)
    tab.retry_button.setVisible(True)                       # the bottom row wraps instead of squeezing
    tab.force_button.setVisible(True)
    qtbot.wait(30)
    assert cut_off(tab) == []


def test_library_editor_fields_stand_in_two_columns_with_their_names_lined_up(qtbot, window):
    """Redesign step 6: name + box, two to a row, the names of each column starting at the same x; at 960×600 and
    on a large window alike, no box squeezed below its own minimum."""
    tab = window.tool_widgets['library']
    window.show_tool('library')
    for size in ((960, 600), (1600, 1000)):
        window.resize(*size)
        qtbot.wait(30)
        names = [name for name, _field in tab.editor_cells]
        lefts = {name.mapTo(tab.editor, QPoint()).x() for name in names[0::2]}
        rights = {name.mapTo(tab.editor, QPoint()).x() for name in names[1::2]}
        assert len(lefts) == 1 and len(rights) == 1 and min(rights) > min(lefts), size
        assert all(field.width() >= max(field.minimumWidth(), 90) for _name, field in tab.editor_cells), size
        right = [field.width() for _name, field in tab.editor_cells[1::2]]
        assert min(right) >= 90, size                           # Artist, Genre… never squeezed to nothing
        assert cut_off(tab) == [], size


@pytest.fixture
def app_fonts(qapp):
    """The app's own fonts: without them the hidden platform draws every letter much wider. Ask for it before ``window``."""
    from core import fonts
    fonts.load()


@pytest.mark.parametrize('size', [(960, 600), (1100, 700), (1280, 800)])
def test_library_shows_its_fields_in_a_small_window(qtbot, monkeypatch, in_language, app_fonts, window, size):
    """v.8.10.0 (VIS-11): in English and Spanish every row of buttons stays on one line, nothing scrolls sideways and
    the fields are in sight under the list; buttons without room for their words say them in the tooltip."""
    from pathlib import Path
    from tools.library import logic, texts
    tab = window.tool_widgets['library']
    window.show_tool('library')
    window.resize(*size)
    values = {key: '' for key in logic.FIELD_KEYS} | {'title': 'Halo'}
    songs = [logic.Track(path=Path('Music', f'{n}.mp3'), format='MP3', kind='id3', can_explicit=True, original=dict(values),
                         current=dict(values)) for n in range(12)]
    tab.model.add(songs)
    with tab.editing(songs[:3], 'x'):
        songs[0].current['title'] = 'New'
    tab.view.select_nodes(songs[:3])
    monkeypatch.setattr(tab, 'can_close', lambda: True)         # (closing the window would ask about unsaved edits)
    qtbot.wait(60)
    content, viewport = tab.scroll.widget(), tab.scroll.viewport()
    assert content.width() <= viewport.width(), f'{content.width()} in {viewport.width()}'
    for row in (tab.toolbar, tab.editor_head, tab.foot):
        assert row.heightForWidth(row.geometry().width()) < 40
    assert cut_off(tab) == []
    last = tab.boxes['album_artist' if size[1] < 700 else 'bpm']
    assert last.mapTo(viewport, QPoint(0, last.height())).y() <= viewport.height()
    for button in (tab.sort_button, tab.clear_meta_button, tab.play_button, tab.save_all_button):
        words = tab.toolbar_line.words | tab.head_line.words | tab.foot_line.words
        assert button.accessibleName() == words[button]
        assert button.text() == words[button] or button.toolTip().startswith(words[button])
    assert tab.save_original_button.text() in (texts.SAVE_ORIGINAL, texts.SAVE_ORIGINAL_SHORT)      # saves keep words


def test_activity_opens_smaller_on_a_small_window_and_can_be_dragged_taller(qtbot, window):
    window.show_tool('library')
    window.toggle_drawer()
    qtbot.wait(30)
    drawer, split = window.drawer, window.split
    assert drawer.maximumHeight() > 1000 and drawer.MIN_HEIGHT <= drawer.height() < drawer.HEIGHT   # 960×600: smaller
    page = window.tool_widgets['library']
    assert page.height() >= page.minimumSizeHint().height()        # the page is never squeezed below what it needs
    window.toggle_drawer()
    window.resize(1400, 1000)
    window.toggle_drawer()
    qtbot.wait(30)
    sizes = split.sizes()
    split.setSizes([sizes[0] - 100, sizes[1] + 100])                # what dragging the line does
    assert split.sizes()[1] == sizes[1] + 100


# ---------- columns (UX-12) ----------

def test_every_column_can_be_resized_and_hidden_columns_come_back(qtbot, window):
    tab = window.tool_widgets['library']
    window.show_tool('library')
    header = tab.view.header()
    assert all(header.sectionResizeMode(c) == header.ResizeMode.Interactive for c in range(header.count()))
    columns = tab.columns
    year = columns.names.index('Year')
    columns.set_shown(year, False)
    assert tab.view.isColumnHidden(year) and settings.current().section('library')['hidden_columns'] == \
        ['Album Artist', 'Disc', 'Year', 'Comment', 'BPM', 'Key', 'Explicit', 'Cover', 'Format']     # remembered (in column order)
    menu = columns.menu()
    [action] = [a for a in menu.actions() if a.text() == 'Year']
    assert not action.isChecked()
    action.trigger()                                         # shown again from the menu
    assert not tab.view.isColumnHidden(year)
    assert 'File' not in [a.text() for a in menu.actions()]  # the column that names the row is never hidden
    columns.set_shown(year, False)
    columns.reset()
    assert not tab.view.isColumnHidden(year) and tab.view.isColumnHidden(columns.names.index('Comment'))


def test_columns_added_later_stay_hidden_for_someone_who_chose_his_columns_before(qtbot, window):
    """BPM and Key (v.8.10.0): a choice remembered by an older version doesn't name them; they must not turn up."""
    columns = window.tool_widgets['library'].columns
    bpm, key, comment = (columns.keys.index(name) for name in ('BPM', 'Key', 'Comment'))
    settings.current().update_section('library', hidden_columns=['Year'])
    assert {bpm, key} <= columns.hidden() and comment not in columns.hidden()
    columns.set_shown(bpm, True)                             # asked for: remembered from now on
    assert bpm not in columns.hidden() and key in columns.hidden()


def test_identifying_columns_share_the_room_until_the_person_drags_one(qtbot, window):
    tab = window.tool_widgets['library']
    window.show_tool('library')
    title = tab.columns.names.index('Title')
    status = tab.columns.names.index('Status')
    window.resize(1400, 1000)
    qtbot.wait(50)
    narrower = tab.view.columnWidth(title)
    window.resize(1920, 1040)
    qtbot.wait(50)
    wider = tab.view.columnWidth(title)
    assert wider > narrower >= 110                           # the room goes to Title/Artist/…,
    assert tab.view.columnWidth(status) < 150                # not to the last column (Status)
    tab.columns._dragging = True                             # the person drags Title's edge
    tab.view.setColumnWidth(title, 180)
    tab.columns._dragging = False
    window.resize(1600, 1000)
    qtbot.wait(50)
    assert tab.view.columnWidth(title) == 180                # their width is kept
    tab.columns.reset()                                      # Reset columns fits again
    assert tab.view.columnWidth(title) != 180
    selected = tab.view.selectionModel().selectedRows()
    assert selected == []                                    # (no selection was touched)


def test_numbers_line_up_on_the_right(qtbot, window, sources):
    tab = window.tool_widgets['library']
    tab.load([sources / 'tone.flac'])
    qtbot.waitUntil(lambda: not tab.busy(), timeout=20000)
    index = tab.model.index_of(tab.model.tracks[0], tab.columns.names.index('Track'))
    alignment = tab.model.data(index, Qt.ItemDataRole.TextAlignmentRole)
    assert alignment & Qt.AlignmentFlag.AlignRight


def test_a_flow_row_wraps_instead_of_cutting_buttons(qtbot, styled):
    holder = QWidget()
    row = FlowRow(holder)
    buttons = [QPushButton(f'Button number {n}') for n in range(5)]
    for widget in buttons:
        row.addWidget(widget)
    holder.resize(900, 200)
    holder.show()
    qtbot.waitExposed(holder)
    one_line = row.heightForWidth(2000)
    assert row.heightForWidth(300) > one_line * 2            # narrow: several lines
    holder.resize(300, row.heightForWidth(300))
    qtbot.wait(20)
    assert all(b.width() >= b.sizeHint().width() for b in buttons)
    assert len({b.y() for b in buttons}) > 1


def test_a_flow_row_keeps_the_items_after_its_stretch_on_the_right(qtbot, styled):
    holder = QWidget()
    row = FlowRow(holder)
    left, right = QPushButton('Left'), QPushButton('Download')
    row.addWidget(left)
    row.add_stretch()
    row.addWidget(right)
    holder.resize(600, row.heightForWidth(600))
    holder.show()
    qtbot.waitExposed(holder)
    assert left.x() == 0 and right.geometry().right() == 599 and left.y() == right.y()      # one line, both edges
    narrow = max(left.sizeHint().width(), right.sizeHint().width()) + 20        # too narrow for both
    holder.resize(narrow, row.heightForWidth(narrow))
    qtbot.wait(20)
    assert right.y() > left.y() and right.geometry().right() == narrow - 1                 # wrapped, still right


# ---------- the Player's big view (V4.9) ----------

@pytest.mark.parametrize('size', [(960, 600), (1440, 900)])
@pytest.mark.parametrize('scale', [1.0] + ([1.3] if not hasattr(__import__('os'), 'startfile') else []))
def test_the_players_big_view_fits_small_and_large_windows(qtbot, qapp, monkeypatch, size, scale):
    """The big view at the smallest and the usual window, also with 30% wider text: no sideways or up-down scrolling,
    no cut-off button, the cover a square that grows with the window, and a long title on at most two lines."""
    from pathlib import Path
    from tools.player import logic
    from tools.player.nowplaying import COVER_MIN
    old = qapp.styleSheet()
    qapp.setStyleSheet(theme.scale_points(theme.build_qss(theme.PALETTE), scale))
    try:
        monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
        win = MainWindow()
        qtbot.addWidget(win)
        win.resize(*size)
        win.show()
        qtbot.waitExposed(win)
        tab = win.tool_widgets['player']
        win.show_tool('player')
        song = logic.PlayerTrack(Path('/m/a.mp3'), 'A Song Title Long Enough To Need Two Lines In The Big View ' * 2,
                                 'Artist', 'Album', 200.0)
        tab.queue.add([song])
        tab._refill()
        tab._show_now_playing(song)
        tab.set_big_view(True)
        qtbot.wait(50)
        assert win.width() == size[0], too_wide(win)
        assert tab.scroll.horizontalScrollBar().maximum() == 0
        assert tab.scroll.verticalScrollBar().maximum() == 0
        assert cut_off(tab) == []
        side = tab.big_cover.square().width()
        assert side >= COVER_MIN and (size[0] < 1440 or side > 400)
        assert tab.big_title.text().count('\n') <= 1
    finally:
        qapp.setStyleSheet(old)


# ---------- the equalizer with up to 20 bands (V5.0) ----------

@pytest.mark.parametrize('scale', [1.0] + ([1.3] if not hasattr(__import__('os'), 'startfile') else []))
def test_twenty_equalizer_bands_scroll_inside_the_panel_at_960_by_600(qtbot, qapp, monkeypatch, scale):
    """20 bands do not fit 960 px: the band block scrolls sideways inside the panel, the page never does, the header
    wraps and no button is cut off (also with the limiter's note showing and 30% wider text)."""
    old = qapp.styleSheet()
    qapp.setStyleSheet(theme.scale_points(theme.build_qss(theme.PALETTE), scale))
    try:
        monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
        win = MainWindow()
        qtbot.addWidget(win)
        win.resize(960, 600)
        win.show()
        qtbot.waitExposed(win)
        win.show_tool('player')
        panel = win.tool_widgets['player'].eq_panel
        panel.toggle_button.click()
        for _ in range(10):                      # up to twenty (bounded: a broken button must fail, not hang)
            panel.add_button.click()
        panel._show_limiter(False)
        panel._update_limiter()
        qtbot.wait(50)
        tab = win.tool_widgets['player']
        assert len(panel.freqs()) == 20 and win.width() == 960, too_wide(win)
        assert tab.scroll.horizontalScrollBar().maximum() == 0
        assert panel.bands_scroll.horizontalScrollBar().maximum() > 0
        assert panel.limiter_note.isVisible() and cut_off(tab) == []
        assert all(column.width() >= 52 for column in panel.columns[:20])
    finally:
        qapp.setStyleSheet(old)


def test_library_columns_fit_without_a_sideways_scroll_at_the_usual_window_size():
    """Redesign step 6: at the default 1440×900 window the shown columns' starting widths add up to less than the list
    is wide (sidebar 210 px, page margins 56 px, frame), with room to spare for a Mac's wider header text. (Added up
    from the settings: the test font is far wider than real text. Measured on Windows: no sideways scroll.)"""
    from app.window import DEFAULT_SIZE
    from tools.library import ui
    shown = [(key, width) for key, _name, width in ui.COLUMNS if key not in ui.HIDDEN_COLUMNS]
    total = sum(width for key, width in shown if key not in ui.IDENTITY_COLUMNS)
    total += ui.MIN_IDENTITY * len(ui.IDENTITY_COLUMNS)
    assert total + 30 <= DEFAULT_SIZE[0] - 210 - ui.PAGE_MARGINS - 4

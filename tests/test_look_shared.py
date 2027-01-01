"""v.8.10.0, the shared look: headers over their columns, shared and remembered column widths, fonts for other scripts,
the app's own signs on message boxes, room between a button's icon and its words."""
from __future__ import annotations

import itertools

import pytest
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFontDatabase, QImage, QPainter, QRegion, QTextLayout
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (QMessageBox, QPushButton, QStyle, QStyleOptionButton, QStyleOptionViewItem, QTableWidget,
                               QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QWidget)

from app.activity import ActivityPanel
from core import fonts, icons, language, settings, skins, theme, widgets
from core.columns import Columns, share
from core.style import AppStyle

pytestmark = pytest.mark.gui


@pytest.fixture
def look(qapp):
    """The app's own Qt style and style sheet, taken off again after the test."""
    before = qapp.style().name()
    fonts.load()
    qapp.setStyle(AppStyle())
    theme.apply('light', skin='silver')
    yield qapp
    theme.plain()
    qapp.setStyle(before)


def table(qtbot, columns=4, width=900) -> QTableWidget:
    view = QTableWidget(0, columns)
    view.setHorizontalHeaderLabels(['File', 'Title', 'Genre', 'Status'][:columns])
    widgets.style_table(view)
    view.resize(width, 300)
    qtbot.addWidget(view)
    return view


# ---------- share(): who gets how much ----------

def test_the_spare_room_goes_by_weight_and_nobody_gets_less_than_its_least():
    assert share(400, {0: (3, 50), 1: (1, 50)}) == {0: 300, 1: 100}
    assert share(400, {0: (3, 50), 1: (1, 150)}) == {0: 250, 1: 150}         # what 1 takes extra comes off 0
    assert share(100, {0: (3, 80), 1: (1, 80)}) == {0: 80, 1: 80}            # too little room: the least for all
    assert share(-20, {0: (1, 80)}) == {0: 80} and share(100, {}) == {}


# ---------- Columns: weights and the person's own widths ----------

def columns_of(view, **more) -> Columns:
    return Columns(view, ['File', 'Title', 'Genre', 'Status'], widths={2: 90, 3: 100}, identity=(0, 1), **more)


def drag(columns, column, by):
    """Drag a header's right edge with a real mouse press, move and release."""
    header = columns.header
    edge = QPoint(header.sectionViewportPosition(column) + header.sectionSize(column) - 2, header.height() // 2)
    QTest.mousePress(header.viewport(), Qt.MouseButton.LeftButton, pos=edge)
    QTest.mouseMove(header.viewport(), edge + QPoint(by // 2, 0))
    QTest.mouseMove(header.viewport(), edge + QPoint(by, 0))
    QTest.mouseRelease(header.viewport(), Qt.MouseButton.LeftButton, pos=edge + QPoint(by, 0))


def test_weights_share_the_spare_width_and_the_columns_fill_the_list(qtbot):
    view = table(qtbot, width=1200)
    columns = columns_of(view, weights={1: 3, 2: 1})
    view.show()
    columns.fit()
    file, title, genre, status = (view.columnWidth(c) for c in range(4))
    assert abs(title - 3 * file) <= 3 and abs(genre - file) <= 1
    assert abs(file + title + genre + status - view.viewport().width()) <= 2
    view.resize(700, 300)
    columns.fit()
    assert view.columnWidth(2) >= 90 and view.columnWidth(0) >= 140         # never under their start widths


def test_a_dragged_width_stays_the_persons_and_the_others_share_the_rest(qtbot):
    view = table(qtbot, width=1000)
    columns = columns_of(view, key=('some_list', 'hidden_columns'))
    view.show()
    qtbot.waitExposed(view)
    columns.fit()
    before = view.columnWidth(0)
    drag(columns, 0, -120)
    mine = view.columnWidth(0)
    assert mine < before - 60 and columns.own == {0: mine}
    title = view.columnWidth(1)
    view.resize(1300, 300)
    columns.fit()
    assert view.columnWidth(0) == mine and view.columnWidth(1) > title + 250
    assert settings.current().section('some_list')['column_widths'] == {'File': mine}

    again = table(qtbot, width=1000)                        # the next start
    assert columns_of(again, key=('some_list', 'hidden_columns')).own == {0: mine}
    assert again.columnWidth(0) == mine
    columns.reset()
    assert columns.own == {} and settings.current().section('some_list')['column_widths'] == {}
    assert view.columnWidth(0) != mine


@pytest.mark.parametrize('saved', ['wide', {'File': 'x'}, {'File': 3}, {'File': 99999}, {'Gone': 200}, {'File': True}])
def test_damaged_remembered_widths_are_left_out(qtbot, saved):
    settings.current().update_section('some_list', column_widths=saved)
    assert columns_of(table(qtbot), key=('some_list', 'hidden_columns')).own == {}


def test_the_sorted_column_is_remembered_until_reset(qtbot):
    key = ('some_list', 'hidden_columns')
    view = table(qtbot)
    columns = columns_of(view, key=key, sorts=True)
    view.setSortingEnabled(True)
    header = view.horizontalHeader()
    assert header.sortIndicatorSection() == -1                              # the order the files were added in
    header.setSortIndicator(2, Qt.SortOrder.DescendingOrder)                # (what a click on a header does)
    again = table(qtbot)
    columns_of(again, key=key, sorts=True)
    header = again.horizontalHeader()
    assert (header.sortIndicatorSection(), header.sortIndicatorOrder()) == (2, Qt.SortOrder.DescendingOrder)
    columns.reset()
    assert view.horizontalHeader().sortIndicatorSection() == -1
    assert columns_of(table(qtbot), key=key, sorts=True).header.sortIndicatorSection() == -1


@pytest.mark.parametrize('damaged', ['x', 3, ['Genre'], {'column': 7}, {'column': 'Gone'}, {'down': True}])
def test_a_damaged_sorted_column_is_ignored(qtbot, damaged):
    settings.current().update_section('some_list', sorted_by=damaged, kept_columns=damaged)
    columns = columns_of(table(qtbot), key=('some_list', 'hidden_columns'), sorts=True)
    assert columns.header.sortIndicatorSection() == -1


def test_columns_step_aside_in_a_small_list_unless_asked_for(qtbot):
    key = ('some_list', 'hidden_columns')
    view = table(qtbot, width=1000)
    columns = columns_of(view, key=key, aside={2: 800})
    view.show()
    qtbot.waitUntil(lambda: not view.isColumnHidden(2), timeout=2000)
    view.resize(600, 300)
    qtbot.waitUntil(lambda: view.isColumnHidden(2), timeout=2000)
    columns.set_shown(3, False)                                             # another choice...
    assert settings.current().section('some_list')['hidden_columns'] == ['Status']    # ...does not hide it for good
    columns.set_shown(2, True)                                              # asked for: it stays, also next time
    assert not view.isColumnHidden(2) and view.columnWidth(2) >= 90
    small = table(qtbot, width=600)
    columns_of(small, key=key, aside={2: 800})
    small.show()
    qtbot.wait(20)
    assert not small.isColumnHidden(2)
    columns.reset()
    assert view.isColumnHidden(2)
    view.resize(1000, 300)
    qtbot.waitUntil(lambda: not view.isColumnHidden(2), timeout=2000)


def test_a_width_can_follow_the_letters_of_the_skin(qtbot):
    view, need = table(qtbot), [120]
    columns = Columns(view, ['File', 'Title', 'Genre', 'Play'], widths={2: 90, 3: lambda: need[0]}, identity=(0,),
                      fixed=(3,), fill=1)
    assert view.columnWidth(3) == 120
    need[0] = 150
    columns.fit()
    assert view.columnWidth(3) == 150


def test_every_list_remembers_widths_hidden_columns_and_sorting(qtbot):
    """CROSS-5: one helper for every page's list (Download had its own, which remembered nothing)."""
    from app.window import MainWindow
    window = MainWindow()
    qtbot.addWidget(window)
    lists = {name: page.columns for name, page in window.tool_widgets.items()}
    assert set(lists) == {'downloader', 'library', 'converter', 'analyzer', 'player'}
    lists['activity'] = window.findChild(ActivityPanel).columns
    for name, columns in lists.items():
        assert isinstance(columns, Columns) and columns.key == (name, 'hidden_columns'), name
        assert len(set(columns.keys)) == len(columns.names) == columns.header.count(), name
        assert columns.sorts == (name in ('library', 'analyzer')), name


# ---------- headers stand over their columns ----------

def header_side(view, column) -> Qt.AlignmentFlag:
    from PySide6.QtWidgets import QStyleOptionHeaderV2
    header = view.header() if hasattr(view, 'header') else view.horizontalHeader()
    option = QStyleOptionHeaderV2()
    header.initStyleOption(option)
    header.initStyleOptionForIndex(option, column)
    return option.textAlignment & Qt.AlignmentFlag.AlignHorizontal_Mask


def test_a_header_goes_right_over_numbers_also_inside_a_folder(qtbot):
    view = table(qtbot)
    assert header_side(view, 2) == Qt.AlignmentFlag.AlignLeft
    view.setRowCount(1)
    number = QTableWidgetItem('98')
    number.setTextAlignment(widgets.ALIGN_RIGHT)
    view.setItem(0, 2, number)
    view.insertRow(0)                                       # (looked at when a first row arrives)
    view.removeRow(0)
    view.model().rowsInserted.emit(view.rootIndex(), 0, 0)
    assert header_side(view, 2) == Qt.AlignmentFlag.AlignRight and header_side(view, 1) == Qt.AlignmentFlag.AlignLeft

    tree = QTreeWidget()
    qtbot.addWidget(tree)
    tree.setHeaderLabels(['Title', 'Length'])
    widgets.style_table(tree)
    folder, song = QTreeWidgetItem(['Folder']), QTreeWidgetItem(['Kerala', '3:58'])
    song.setTextAlignment(1, widgets.ALIGN_RIGHT)
    folder.addChild(song)
    tree.addTopLevelItem(folder)
    assert header_side(tree, 1) == Qt.AlignmentFlag.AlignRight and header_side(tree, 0) == Qt.AlignmentFlag.AlignLeft


def test_the_sort_arrow_stands_left_of_words_on_the_right(qtbot, look):
    """Qt's own arrow lies on the right, over the last letters."""
    view = table(qtbot, width=600)
    view.setSortingEnabled(True)
    header = view.horizontalHeader()
    header.right = {1}
    view.show()
    box = QRect(header.sectionViewportPosition(1) + 2, 4, 9, header.height() - 8)
    header.setSortIndicator(0, Qt.SortOrder.AscendingOrder)
    plain = header.grab().toImage()
    header.setSortIndicator(1, Qt.SortOrder.AscendingOrder)
    first, last = ink(header.grab().toImage(), box)
    assert last - first >= 4 and plain.copy(box) != header.grab().toImage().copy(box)


def test_a_headers_width_is_the_same_with_and_without_sorting(qtbot, look):
    view = table(qtbot)
    header = view.horizontalHeader()
    before = widgets.header_width(header, 1)
    view.setSortingEnabled(True)
    assert widgets.header_width(header, 1) == before >= header.fontMetrics().horizontalAdvance('Title') + 16
    assert header.isSortIndicatorShown()


def test_a_page_can_name_its_number_columns_before_there_are_rows(qtbot):
    view = table(qtbot)
    columns_of(view, right=(2,))
    assert header_side(view, 2) == Qt.AlignmentFlag.AlignRight


def ink(image: QImage, rect: QRect) -> tuple[int, int]:
    """The first and last x inside ``rect`` where something dark is drawn."""
    found = [x for x in range(rect.left(), rect.right() + 1)
             if any(QColor(image.pixel(x, y)).lightness() < 110 for y in range(rect.top(), rect.bottom() + 1))]
    return found[0], found[-1]


def test_a_cells_words_start_where_its_headers_do_and_end_before_the_next(qtbot, look):
    view = table(qtbot, width=600)
    view.setAlternatingRowColors(False)
    view.horizontalHeaderItem(0).setText('HHHH')
    view.setRowCount(1)
    view.setItem(0, 0, QTableWidgetItem('HHHH'))
    number = QTableWidgetItem('HHHH')
    number.setTextAlignment(widgets.ALIGN_RIGHT)
    view.setItem(0, 1, number)
    view.show()
    header = view.horizontalHeader()
    top = header.grab().toImage()
    scale = top.devicePixelRatio()
    assert scale == 1
    head, _ = ink(top, QRect(2, 4, header.sectionSize(0) - 4, header.height() - 8))
    body = view.viewport().grab().toImage()
    first, _ = ink(body, view.visualItemRect(view.item(0, 0)).adjusted(1, 3, -1, -3))
    assert abs(first - head) <= 1
    cell = view.visualItemRect(view.item(0, 1)).adjusted(1, 3, -1, -3)
    assert cell.right() + 1 - ink(body, cell)[1] >= 7       # 8 px free before the next column


def test_a_selected_cell_is_filled_to_its_edges(look, qtbot):
    view = table(qtbot, width=600)
    option = QStyleOptionViewItem()
    option.rect = QRect(0, 0, 100, 30)
    option.state = QStyle.StateFlag.State_Enabled | QStyle.StateFlag.State_Selected | QStyle.StateFlag.State_Active
    option.showDecorationSelected = True
    option.palette = view.palette()
    image = QImage(100, 30, QImage.Format.Format_RGB32)
    image.fill(QColor('#ff00ff'))
    painter = QPainter(image)
    look.style().drawControl(QStyle.ControlElement.CE_ItemViewItem, option, painter, view)
    painter.end()
    assert QColor(image.pixel(0, 15)).name() != '#ff00ff' and QColor(image.pixel(99, 15)).name() != '#ff00ff'


# ---------- fonts ----------

def drawn_with(font, text: str) -> set[str]:
    layout = QTextLayout(text, font)
    layout.beginLayout()
    layout.createLine()
    layout.endLayout()
    return {run.rawFont().familyName() for run in layout.glyphRuns()}


@pytest.mark.parametrize('name', skins.NAMES)
def test_every_font_of_the_app_has_the_systems_fonts_behind_it(name, monkeypatch):
    monkeypatch.setitem(theme._state, 'skin', name)
    look = skins.get(name)
    assert theme.app_font().families() == [look.ui, *fonts.FALLBACKS]
    sheet = theme.build_qss(theme.PALETTE)
    rules = [line.split('font-family:')[1].split(';')[0] for line in sheet.splitlines() if 'font-family:' in line]
    assert rules and all(repr(family) in rule for rule in rules for family in fonts.FALLBACKS)


@pytest.mark.skipif(not fonts.FALLBACKS, reason='only Windows and macOS have a list')
@pytest.mark.parametrize('family, text', [
    (('Yu Gothic UI', 'Hiragino Sans'), 'カタカナ'), (('Malgun Gothic', 'Apple SD Gothic Neo'), '노래'),
    (('Segoe UI', 'Geeza Pro'), 'أغنية'), (('Segoe UI', 'Arial Hebrew'), 'שיר'),
    (('Leelawadee UI', 'Thonburi'), 'เพลง'), (('Segoe UI', 'Helvetica Neue'), 'Кино')])
def test_other_scripts_are_drawn_with_the_fonts_in_the_list(qapp, family, text):
    fonts.load()
    wanted = family[0] if family[0] in fonts.FALLBACKS else family[1]
    if not QFontDatabase.hasFamily(wanted):
        pytest.skip(f'{wanted} is not on this computer')
    assert drawn_with(theme.app_font(), text) == {wanted}


# ---------- icons, menus, message boxes, sizes ----------

def test_an_icon_stands_clear_of_its_buttons_words(qtbot):
    with_words, alone = widgets.button('Save', icon='save'), widgets.button('', role='icon', icon='save')
    qtbot.addWidget(with_words)
    qtbot.addWidget(alone)
    assert with_words.iconSize().width() == 16 + widgets.ICON_GAP and alone.iconSize().width() == 16
    assert with_words.iconSize().height() == alone.iconSize().height() == 16
    wide = icons.line_icon('save', '#000000', 16, gap=4).toImage()
    plain = icons.line_icon('save', '#000000', 16).toImage()
    assert wide.copy(0, 0, plain.width(), plain.height()) == plain      # the drawing itself is the same size


def test_a_menu_shows_an_ampersand(qtbot):
    menu = widgets.MenuButton('Genre')
    qtbot.addWidget(menu)
    assert menu.add_action('R&B/Soul', lambda: None).text() == 'R&&B/Soul'      # Qt draws && as one &


def test_message_boxes_show_the_apps_signs(look, qtbot):
    for kind, key in ((QMessageBox.Icon.Question, 'question'), (QMessageBox.Icon.Warning, 'warning'),
                      (QMessageBox.Icon.Information, 'info'), (QMessageBox.Icon.Critical, 'error')):
        box = QMessageBox(kind, 'Title', 'Words')
        qtbot.addWidget(box)
        shown, colour = box.iconPixmap(), theme.PALETTE[dict(widgets.BOX_SIGNS.values())[key]]
        assert shown.deviceIndependentSize().toSize() == QSize(widgets.BOX_ICON, widgets.BOX_ICON)
        assert QColor(shown.toImage().pixel(widgets.BOX_ICON // 2, 2)).alpha() > 0      # its outline's top
        middle = [QColor(shown.toImage().pixelColor(x, y)) for x in range(28) for y in range(28)]
        assert max(middle, key=QColor.alpha).name() == QColor(colour).name()            # in the palette's colour


@pytest.mark.parametrize('press, answer', [('Change 2 files', True), ('Keep', False)])
def test_a_question_can_name_its_keys(monkeypatch, press, answer):
    def answered(box):
        texts = {button.text(): button for button in box.buttons()}
        assert set(texts) == {'Change 2 files', 'Keep'} and box.defaultButton() is texts['Keep']
        texts[press].click()
        return 0
    monkeypatch.setattr(QMessageBox, 'exec', answered)
    assert widgets.confirm(None, 'Title', 'Sure?', yes='Change 2 files', no='Keep') is answer


def test_a_switch_lines_up_with_the_other_rows_controls(qtbot, look):
    group = widgets.SettingGroup('Group')
    key, switch = QPushButton('Key'), widgets.Switch('', True)
    group.add(widgets.SettingRow('One', '', key))
    group.add(widgets.SettingRow('Two', '', switch))
    qtbot.addWidget(group)
    group.resize(500, 200)
    group.show()
    track = switch.mapTo(group, switch.track_rect().topRight().toPoint()).x()
    assert abs(track - (key.mapTo(group, QPoint(0, 0)).x() + key.width())) <= 1


def test_a_status_columns_width_fits_its_longest_word(qtbot):
    view = table(qtbot)
    assert widgets.status_width(view, ['Saved', 'Sin guardar']) > widgets.status_width(view, ['Saved']) > 40


def test_the_sidebars_names_fit_in_spanish(qtbot, look):
    """The open page's name is bolder, and Qt gives it no more room for that (VIS-4). v.9.1.2: in Monochrome's typewriter letters
    too, where "Biblioteca y etiquetas" was cut off and "BPM y tonalidad" ran into its arrow."""
    from app.window import MainWindow
    language.use(language.SPANISH)
    try:
        window = MainWindow()
        qtbot.addWidget(window)
        window.resize(1280, 800)
        window.show()
        # the hidden test screen counts 96 dots per inch, a real Mac 72: there the words measure a third too wide
        too_big = theme.FONT_SCALE * window.logicalDpiY() / 96
        usual, cut = window.sidebar.width(), {}
        pages = [(button, 400 - button.width(), next((arrow.width() + 6 for arrow in button.findChildren(widgets.MenuArrow)), 0)) for button in window.tabs.buttons[:-1]]      # (Settings has the version beside it: VersionFit)
        for name, (item, less, arrow) in itertools.product(skins.NAMES, pages):
            item.setChecked(True)
            item.setFixedWidth(400)         # drawn with room to spare: how much does the name need?
            theme.apply('light', skin=name)
            # (measured as drawn: the button's own fontMetrics are the lighter letters of a page that is not open)
            option = QStyleOptionButton()
            item.initStyleOption(option)
            inside = item.style().subElementRect(QStyle.SubElement.SE_PushButtonContents, option, item)
            start = inside.left() + item.iconSize().width() + 4         # (4: Qt's own gap after the icon)
            room = inside.right() + 1 - less - start - arrow
            picture = QImage(item.size(), QImage.Format.Format_RGB32)
            picture.fill(QColor('#ff00ff'))
            item.render(picture, QPoint(), QRegion(), QWidget.RenderFlag.DrawChildren)     # (without a background)
            last = max(x for x in range(start, 394 - arrow) for y in range(8, item.height() - 8)
                       if picture.pixel(x, y) != picture.pixel(390 - arrow, y))
            need = (last - start + 1) / too_big
            room += window.sidebar.minimumWidth() - usual           # (a skin with wide letters gets a wider sidebar)
            if need > room:
                cut[name, item.text().strip()] = f'{need:.0f} px of {room}'
        assert cut == {}
    finally:
        language.use(language.ENGLISH)
        theme.apply('light', skin='silver')


def test_cancel_stands_whole_beside_its_own_job_when_a_newer_one_has_finished(qtbot, look):
    """The rows took the height of the newest job's row, which had no Cancel button any more."""
    from core import jobs
    manager = jobs.JobManager()
    panel = ActivityPanel(manager)
    qtbot.addWidget(panel)
    panel.resize(900, 300)
    running, finished = jobs.Job('Old', 'Convert', None), jobs.Job('New', 'Convert', None)
    running.state, finished.state = jobs.RUNNING, jobs.DONE
    panel.add(running)
    panel.add(finished)
    panel.show()
    for job in (running, finished):
        job.changed.emit()
    qtbot.wait(50)
    row, cancel = panel.tree.visualItemRect(panel.items[running]), panel.cancel_button(running)
    top = cancel.mapTo(panel.tree.viewport(), QPoint(0, 0)).y()
    assert row.top() <= top and top + cancel.height() <= row.bottom() + 1 and cancel.height() >= cancel.sizeHint().height()
    assert not panel.cancel_button(finished).isVisible()


def test_a_button_that_loses_its_words_loses_the_space_before_them_too(qtbot, look):
    """Library's rows drop words in a small window: the icons left over took 4 px each, too much for the line."""
    alone, button = widgets.button('', None, 'ghost', icon='sort'), widgets.button('Sort', None, 'ghost', icon='sort')
    qtbot.addWidget(alone)
    qtbot.addWidget(button)
    with_words = button.iconSize()
    widgets.set_words(button, '')
    assert button.iconSize() == alone.iconSize() == QSize(16, 16) and button.sizeHint() == alone.sizeHint()
    widgets.set_words(button, 'Sort')
    assert button.iconSize() == with_words == QSize(16 + widgets.ICON_GAP, 16)

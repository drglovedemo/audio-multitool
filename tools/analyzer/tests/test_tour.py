"""The tour of DJ sets (tour.py, tour_example.py) leaves everything of the person's alone: their songs, results and set on the page, the
saved files, the Player's queue and the output folder. Also when it is closed halfway, and while the page is working."""
from __future__ import annotations

import threading

import pytest
from PySide6.QtWidgets import QApplication, QFileDialog

from app.window import MainWindow
from conftest import snapshot
from core import programs, settings
from core.settings import BUTTON_LAYOUT
from tools.analyzer import logic, memory, setlist, setorder, setstore, texts, tour_example

pytestmark = pytest.mark.gui
STEPS = 15
KEEP_WAIT = 1000        # ms: longer than the 0.7 s after which a changed set is written


def found(path, bpm, code, energy=5.0):
    return logic.Result(path, bpm=float(bpm), camelot=code, key='A minor', beat_strength=0.9, key_score=0.9, key_margin=0.9, energy=energy)


@pytest.fixture
def window(qtbot, monkeypatch, isolated_settings, tmp_path):
    """The app with four songs of the person's in BPM & Key, a set of three of them, a saved set, remembered results, a song in the
    Player, and choices of their own."""
    monkeypatch.setattr(QFileDialog, 'getOpenFileNames', lambda *a, **k: ([], ''))
    monkeypatch.setattr(programs, 'missing', lambda *names: [])
    isolated_settings.update_section('analyzer', bpm_range='70–140', set_shape='peak', set_made=True)
    songs = [tmp_path / 'Mine' / f'{name}.wav' for name in 'abcd']
    songs[0].parent.mkdir()
    for path in songs:
        path.write_bytes(b'RIFF')
    results = dict(zip(songs, (found(songs[0], 120, '1A'), found(songs[1], 121, '2A'), found(songs[2], 122, '3A'), found(songs[3], 90, '8B'))))
    store = setstore.Store()
    store.keep([setlist.song(path, results[path], title=path.stem.upper()) for path in songs[:3]], [])
    store.add('Friday', tmp_path / 'Output' / 'DJ Sets' / 'Friday', [])
    store.save()
    remembered = memory.Remembered()
    remembered.add(results[songs[0]], memory.stamp(songs[0]))
    remembered.save()
    (tmp_path / 'Output' / 'Reports').mkdir(parents=True)
    (tmp_path / 'Output' / 'Reports' / 'old.csv').write_bytes(b'BPM')
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(1280, 800)
    window.show()
    qtbot.waitExposed(window)
    page = window.tool_widgets['analyzer']
    page.analyze = lambda ids, again=False: None
    page.load(songs)
    qtbot.waitUntil(lambda: not page.busy() and len(page.entries) == 4, timeout=20000)
    for entry in page.entries.values():
        entry.result = results[entry.path]
    page._refresh_rows()
    page._set_enabled()
    del page.analyze
    window.show_tool('analyzer')
    return window


def on_disk(tmp_path) -> dict:
    settings.current().flush()
    return {str(folder): snapshot(tmp_path / folder) for folder in ('settings', 'Output', 'Mine')}


def on_the_page(window) -> dict:
    """Everything a person sees and could lose."""
    page, player = window.tool_widgets['analyzer'], window.tool_widgets['player']
    view = page.set_view
    return {'shown': page.pages.currentWidget(), 'songs': [(e.id, e.path, e.result) for e in page.entries.values()],
            'rows': [[song.text(c) for c in range(5)] for song in page.table.songs()],
            'selected': [entry.id for entry in page.table.selected_payloads()], 'range': page.range_box.currentData(),
            'mix': page.mix_bar.entry, 'status': page.status.text(), 'set': (view.set.songs, view.set.aside), 'undo': list(view.set._undos),
            'chosen': view.table.selected_ids(), 'shape': view.shape_box.currentData(), 'set status': view.status.text(),
            'hint': view.hint.text(), 'swap open': view.panel.isVisibleTo(view), 'saved sets': view.store.saved(),
            'queue': [track.path for track in player.queue.tracks], 'jobs': len(window.jobs.jobs)}


def arrange(window, how):
    """The page in one of the ways somebody may have left it."""
    page = window.tool_widgets['analyzer']
    if how == 'list':
        page.table.songs()[1].setSelected(True)
        page.table.songs()[3].setSelected(True)
    elif how == 'mix':
        page.mix_bar.show_for(page.entries[1])
    else:
        page.pages.setCurrentWidget(page.set_view)
        view = page.set_view
        view.move([view.set.songs[2].id], 0)
        view.pin()
        view.table.go_to([view.set.songs[1].id])
        if how == 'swap':
            view.swap()


def run_tour(window, steps):
    page = window.tool_widgets['analyzer']
    view = page.set_view if page.pages.currentWidget() is page.set_view else page
    button = view.buttons.groups.help[0]
    button.click()
    guide = window.ctx.tours.guide
    assert guide is not None
    for _ in range(steps):
        QApplication.processEvents()
        guide.next()
    return guide


@pytest.mark.parametrize('steps', [STEPS, 7], ids=['to the end', 'closed halfway'])
@pytest.mark.parametrize('how', ['list', 'mix', 'set', 'swap'])
def test_the_persons_page_and_files_are_the_same_before_and_after(qtbot, window, tmp_path, how, steps):
    arrange(window, how)
    qtbot.wait(KEEP_WAIT)                       # the person's own last change is written
    page, disk = on_the_page(window), on_disk(tmp_path)
    assert disk['settings'].keys() >= {'dj-sets.json', 'bpm-key-results.json', 'settings.json'}
    guide = run_tour(window, steps)
    if steps < STEPS:
        qtbot.wait(KEEP_WAIT)                   # the example is on the page: its set is written nowhere
        assert on_disk(tmp_path) == disk
        guide.card.close_button.click()
    assert not window.ctx.tours.running
    qtbot.wait(KEEP_WAIT)
    assert on_the_page(window) == page
    assert on_disk(tmp_path) == disk


def test_a_set_changed_just_before_the_tour_is_still_written(qtbot, window, tmp_path):
    """Its 0.7 s run on while the example is shown."""
    arrange(window, 'set')
    view = window.tool_widgets['analyzer'].set_view
    wanted = [str(song.path) for song in view.set.songs]
    run_tour(window, 7)
    qtbot.wait(KEEP_WAIT)
    songs, _aside = setstore.Store().current()
    assert [str(song.path) for song in songs] == wanted


def test_an_analysis_goes_on_behind_the_example(qtbot, window, monkeypatch, tmp_path):
    page, go_on = window.tool_widgets['analyzer'], threading.Event()
    new = [(entry.path, found(entry.path, 100 + n, '5A')) for n, entry in enumerate(page.entries.values())]

    def slowly(paths, *, on_result, **_more):
        assert go_on.wait(20)
        for index, (_path, result) in enumerate(new):
            on_result(index, result)
        return len(paths), 0
    monkeypatch.setattr(memory, 'analyze_many', slowly)
    page.analyze(list(page.entries), again=True)
    assert page.busy() and page.buttons.groups.help[0].isEnabled()      # no need to wait for it
    guide = run_tour(window, 5)
    example = guide.tour
    go_on.set()
    qtbot.waitUntil(lambda: not page.busy(), timeout=20000)
    assert window.ctx.tours.guide is guide and example.steps[guide.number].title == texts.TOUR_ORDER_TITLE
    for _ in range(STEPS - 5):
        guide.next()
    assert [entry.result.bpm for entry in page.entries.values()] == [100, 101, 102, 103]
    assert [song.text(1) for song in page.table.songs()] == ['100', '101', '102', '103']


def test_ordering_goes_on_behind_the_example(qtbot, window, monkeypatch):
    page, go_on = window.tool_widgets['analyzer'], threading.Event()
    real = setlist.propose
    monkeypatch.setattr(setlist, 'propose', lambda *a, **k: go_on.wait(20) and real(*a, **k))
    page.pages.setCurrentWidget(page.set_view)
    page.set_view.order_again()
    assert page.set_view.busy
    guide = run_tour(window, 8)
    go_on.set()
    qtbot.waitUntil(lambda: not page.set_view.busy, timeout=20000)
    guide.card.close_button.click()
    assert page.pages.currentWidget() is page.set_view and [one.path.stem for one in page.set_view.set.songs] in (list('abc'), list('cba'))


# ---------- the example itself ----------

@pytest.fixture
def example(window):
    made = tour_example.Example(window.tool_widgets['analyzer'])
    made.begin()
    yield made
    made.end()


def test_the_example_is_cut_off_from_everything_that_lasts(example):
    tab = example.tab
    with pytest.raises(RuntimeError):
        tab.ctx.jobs.submit('Analyze', 'BPM & Key', print)
    with pytest.raises(RuntimeError):
        tab.ctx.guard()
    assert tab.set_view.store.path is None and tab.set_view.store.saved() == []
    assert tab.ctx.bus is not example.page.ctx.bus
    tab.set_view.store.keep([setlist.song('x.mp3', found('x.mp3', 100, '1A'))], [])
    tab.set_view._leave()                       # as when the app closes during a tour
    assert setstore.Store().current()[0][0].path.name == 'a.wav'


def test_the_example_has_what_every_step_needs(example):
    """Eight or so songs: one unsure BPM, one hard change, one not placed, one that Swap offers. And the order is the app's own."""
    example.set()
    view = example.view
    assert [song.unsure_bpm for song in view.set.songs].count(True) == 1 and view.set.songs[tour_example.UNSURE].speeds() == (87, 174)
    fits = [change.fit for change in view.set.changes()]
    assert fits.count(setorder.HARD) == 1 and fits[-1] == setorder.HARD and setorder.POSSIBLE in fits and setorder.GOOD in fits
    assert len(view.set.aside) == 1 and view.hint.text() == texts.HINT_BPM.format(count=1)
    assert setlist.propose(view.set.songs) == list(range(len(tour_example.SONGS)))
    example.set(select=tour_example.HARD, swap=True, decided=True)
    better = view.set.better_for(view.panel.song_id, view.others())
    assert [one.song.path.stem for one in better] == ['Mira Volt - Undertow'] and better[0].before.fit == setorder.GOOD
    example.songs(mix=True)
    assert example.tab.mix_bar.isVisibleTo(example.tab) and sum(not song.isHidden() for song in example.tab.table.songs()) == 4
    example.songs()
    assert not example.tab.mix_bar.isVisibleTo(example.tab) and example.tab.set_button.isEnabled()
    assert texts.MAKE_SET_COUNT.format(count=len(tour_example.SONGS) + 2) == example.tab.set_button.text()      # also after a later step was seen


def test_the_persons_choices_do_not_change_the_example(window, isolated_settings):
    """A BPM range, a sorted list, hidden columns: the example still shows its own values, and every step points at something."""
    isolated_settings.update_section('analyzer', bpm_range=list(logic.RANGES)[-1],
                                     sorted_by={'column': 'Key', 'down': True}, hidden_columns=['BPM', 'Notes'], set_hidden_columns=['Energy'])
    isolated_settings.set(BUTTON_LAYOUT, {'analyzer': 'top'})
    guide = run_tour(window, 0)
    for number in range(STEPS):
        QApplication.processEvents()
        guide.look()
        assert guide.shade.holes, number
        if number == 1:
            page = window.tool_widgets['analyzer'].pages.currentWidget()
            assert {page.entries[0].result.bpm, page.shown_result(page.entries[0]).bpm} == {84}
        guide.next()


def test_nothing_of_the_example_is_left_after_many_tours(qtbot, window):
    page = window.tool_widgets['analyzer']
    listeners = len(window.settings._listeners)
    for _ in range(3):
        run_tour(window, STEPS)
        qtbot.wait(20)                          # Qt deletes it at the next turn
    assert page.pages.count() == 2 and len(window.settings._listeners) == listeners
    assert len(page.findChildren(type(page))) == 0


def test_the_words_name_the_buttons_as_they_are(in_language, window):
    """Every name in quotes is a button, a choice or a folder of this page, in both languages."""
    from tools.analyzer import tour
    page = window.tool_widgets['analyzer']
    words = {text for name in dir(texts) if name.isupper() and not name.startswith('TOUR') for value in [getattr(texts, name)]
             for text in (value.values() if isinstance(value, dict) else [value]) if isinstance(text, str)} | {'DJ Sets'}
    for step in [*tour.steps(page), *tour.tour(page).steps]:
        for piece in step.text.split('“')[1:]:
            assert piece.split('”')[0] in words, step.text

"""v.8.6.2: the app builds only the page shown first before the window appears; the others follow one per turn of
the event loop, or at once when they are needed."""
from app import registry
from app.window import MainWindow, ToolError
from core import startlog

ALL = ['analyzer', 'converter', 'downloader', 'library', 'player']


def _window(qtbot, **kw):
    window = MainWindow(lazy=True, **kw)
    qtbot.addWidget(window)
    return window


def test_only_the_first_page_is_built_and_the_rest_follow(qtbot):
    window = _window(qtbot)
    assert sorted(window.tool_widgets) == ['downloader']
    assert window.tabs.currentWidget() is window.tool_widgets['downloader']
    assert window.tabs.count() == len(ALL) + 1             # every sidebar button is there already
    window.build_rest()
    qtbot.waitUntil(lambda: sorted(window.tool_widgets) == ALL, timeout=5000)
    assert window.player_panel is not None                 # the Player's sidebar panel arrived with it
    assert window.tabs.menu_buttons                        # and its ▾ menu
    assert window.stack.count() == len(ALL) + 1            # the empty pages are gone


def test_songs_opened_build_the_player_first(qtbot):
    window = _window(qtbot, first='player')
    assert sorted(window.tool_widgets) == ['player']
    assert window.tabs.currentWidget() is window.tool_widgets['player']
    assert window.player_panel is not None


def test_a_waiting_page_is_built_when_clicked_or_sent_files(qtbot):
    window = _window(qtbot)
    titles = [window.tabs.tabText(i) for i in range(window.tabs.count())]
    index = titles.index('Convert')
    window.tabs.buttons[index].click()
    assert window.tabs.currentWidget() is window.tool_widgets['converter']
    assert window.tabs.currentIndex() == index
    assert window.tool_widget('library') is window.tool_widgets['library']
    window.build_all()
    assert sorted(window.tool_widgets) == ALL


def test_after_the_first_sound_the_rest_is_built(qtbot, monkeypatch, tmp_path):
    monkeypatch.setattr(startlog, '_started', 1.0)
    monkeypatch.setattr(startlog, '_done', False)
    monkeypatch.setattr(startlog, '_when_finished', [])
    monkeypatch.setattr(startlog, 'line', lambda: '')
    monkeypatch.setattr('core.settings.config_path', lambda: tmp_path / 'settings.json')
    window = _window(qtbot, first='player')
    window.build_rest(after_sound=True)
    qtbot.wait(50)
    assert sorted(window.tool_widgets) == ['player']        # waits for the sound
    startlog.finish('first sound')
    qtbot.waitUntil(lambda: sorted(window.tool_widgets) == ALL, timeout=5000)


def test_a_tool_failing_later_still_shows_its_error_page(qtbot, monkeypatch):
    real = registry.widget_class

    def failing(spec):
        if spec.id == 'library':
            raise RuntimeError('boom')
        return real(spec)

    monkeypatch.setattr(registry, 'widget_class', failing)
    window = _window(qtbot)
    window.build_all()
    assert isinstance(window.tool_widgets['library'], ToolError)
    assert sorted(window.tool_widgets) == ALL

"""The Explicit box is only for M4A files: Apple Music does not read the mark from others (v.8.21.1)."""
import pytest

from core.bus import Bus
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.library import logic, texts, ui


pytestmark = pytest.mark.gui


@pytest.fixture
def tab(qtbot, isolated_settings, sources):
    tab = ui.LibraryTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(tab)
    tab.load([sources / 'tone.mp3', sources / 'tone.flac', sources / 'tone.wma', sources / 'tone.m4a'])
    qtbot.waitUntil(lambda: not tab.busy() and len(tab.model.tracks) == 4, timeout=30000)
    return tab


def choose(tab, *names):
    tracks = {t.path.suffix[1:]: t for t in tab.model.tracks}
    tab.view.select_nodes([tracks[name] for name in names])
    tab.update_editor()
    return [tracks[name] for name in names]


@pytest.mark.parametrize('names, formats', [(['mp3'], 'MP3'), (['wma'], 'WMA'), (['mp3', 'flac'], 'FLAC, MP3')])
def test_it_is_greyed_out_and_says_why(tab, names, formats):
    choose(tab, *names)
    assert not tab.explicit_box.isEnabled()
    note = texts.EXPLICIT_GREYED.format(formats=formats)
    assert tab.explicit_note.text() == tab.explicit_box.toolTip() == tab.explicit_box.accessibleDescription() == note


def test_an_m4a_can_be_marked(tab):
    [m4a] = choose(tab, 'm4a')
    assert tab.explicit_box.isEnabled() and tab.explicit_note.text() == ''
    tab.explicit_box.setCurrentIndex(tab.explicit_box.findData('Explicit'))
    tab.explicit_chosen(0)
    assert m4a.changes() == {'explicit': 'Explicit'}


def test_in_a_mixed_selection_only_the_m4a_changes(tab):
    m4a, mp3 = choose(tab, 'm4a', 'mp3')
    assert tab.explicit_box.isEnabled()
    assert tab.explicit_note.text() == texts.EXPLICIT_ONLY_M4A.format(formats='MP3')
    tab.explicit_box.setCurrentIndex(tab.explicit_box.findData('Clean'))
    tab.explicit_chosen(0)
    assert m4a.current['explicit'] == 'Clean' and not mp3.changed


def test_a_mark_another_file_already_has_is_shown_and_kept(tab):
    [mp3] = choose(tab, 'mp3')
    mp3.current['explicit'] = mp3.original['explicit'] = 'Explicit'
    tab.update_editor()
    assert not tab.explicit_box.isEnabled() and tab.explicit_box.currentData() == 'Explicit'
    logic.apply_edit([mp3], 'explicit', '', {})
    assert mp3.current['explicit'] == 'Explicit' and not mp3.changed

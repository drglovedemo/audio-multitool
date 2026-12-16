"""A "paste a link first" note on the Download page is an error: it takes the theme's error style (red), and the
next ordinary message turns it back to the quiet style (old audit finding #11)."""
import pytest

from core import theme
from tools.downloader import texts
from tools.downloader.tests.test_page_layout import make_tab, tab  # noqa: F401  (the tab fixture)

pytestmark = pytest.mark.gui


def red(widget) -> bool:
    return widget.property('role') == 'error'


def test_paste_a_link_first_is_shown_as_an_error(tab):                      # noqa: F811
    tab.urls.setPlainText('')
    tab.start()
    assert tab.summary.text() == texts.PASTE_FIRST and red(tab.summary)
    assert "QLabel[role=\"error\"]" in theme.build_qss(theme.P)


def test_paste_the_albums_links_first_is_shown_as_an_error(tab):            # noqa: F811
    tab.urls.setPlainText('')
    tab.album_action.trigger()
    assert tab.summary.text() == texts.PASTE_ALBUM_FIRST and red(tab.summary)


def test_the_artwork_notes_are_errors_too(tab):                             # noqa: F811
    tab.art_urls.setText('')
    assert tab.start_artwork() is False
    assert tab.summary.text() == texts.PASTE_SOUNDCLOUD_FIRST and red(tab.summary)
    tab.art_urls.setText('https://example.com/not-soundcloud')
    assert tab.start_artwork() is False
    assert tab.summary.text() == texts.ARTWORK_ONLY_SOUNDCLOUD and red(tab.summary)


def test_a_normal_note_afterwards_is_quiet_again(tab):                      # noqa: F811
    tab.start()
    assert red(tab.summary)
    tab._say(texts.CLIPBOARD_EMPTY)
    assert tab.summary.property('role') == 'dim'


def test_typing_in_the_link_box_makes_the_paste_note_quiet_again(tab):      # noqa: F811
    tab.urls.setPlainText('')
    tab.start()
    assert red(tab.summary)
    tab.urls.setPlainText('https://example.com/watch?v=1')
    assert tab.summary.property('role') == 'dim'
    tab._say('1 failed', error=True)                                        # a failed run's red note is left alone
    tab.urls.setPlainText('https://example.com/watch?v=2')
    assert red(tab.summary)

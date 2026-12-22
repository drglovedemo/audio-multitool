"""A limit for the size of videos (DOWNLOAD-19)."""
from pathlib import Path

import pytest

from core.bus import Bus
from core.errors import MultitoolError
from core.jobs import JobManager
from core.safety import current_guard
from core.toolkit import Context
from tools.downloader import logic, texts, ui, unfinished


def command(**more):
    return logic.build_command(logic.Request('https://a/b', **more), Path('h'), Path('t'), ytdlp='yt-dlp', ffmpeg='ffmpeg')


def test_the_limit_is_only_in_a_videos_command():
    small = command(mode='video', quality='720')
    assert small[small.index('-S') + 1] == 'lang,res:720'
    assert '-S' not in command(mode='video') and '-S' not in command(mode='audio', quality='720')
    with pytest.raises(MultitoolError):
        command(mode='video', quality='144')


def test_continue_and_retry_keep_it():
    request = logic.Request('https://a/b', 'video', quality='1080')
    assert logic.proceed(request, logic.Result('u')).quality == logic.retry(request, logic.Result('u')).quality == '1080'
    assert unfinished.request_of(unfinished.entry_of(request)) == request


def test_every_limit_has_its_words(in_language):
    assert set(texts.VIDEO_QUALITIES) == set(logic.VIDEO_QUALITY)


@pytest.mark.gui
def test_the_choice_shows_for_videos_and_is_remembered(qtbot, isolated_settings, monkeypatch):
    asked = []
    monkeypatch.setattr(logic, 'download', lambda request, guard, **kw: asked.append(request) or logic.Result(request.url))

    def page():
        tab = ui.DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
        qtbot.addWidget(tab)
        return tab
    tab = page()
    assert tab.quality.isHidden() and not tab.rule.isHidden()
    tab.mode_switch.buttons['video'].click()
    assert tab.rule.isHidden() and not tab.quality.isHidden() and tab.quality.currentData() == 'best'
    tab.quality.setCurrentIndex(tab.quality.findData('720'))
    tab.urls.setPlainText('https://a/b')
    tab.start()
    qtbot.waitUntil(lambda: not tab.running, timeout=5000)
    assert (asked[0].mode, asked[0].quality) == ('video', '720')
    assert page().quality.currentData() == '720'

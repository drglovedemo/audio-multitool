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
    assert small[small.index('-S') + 1] == 'lang,res:720,fps,vcodec:h264'
    assert '-S' not in command(mode='video') and '-S' not in command(mode='audio', quality='720')
    with pytest.raises(MultitoolError):
        command(mode='video', quality='144')


def test_what_every_device_plays_up_to_1080_and_the_best_there_is_above_and_in_mkv():
    def order(**more):
        found = command(mode='video', **more)
        return found[found.index('-S') + 1]
    assert order(quality='1080').endswith('vcodec:h264') and order(quality='2160') == 'lang,res:2160'
    assert order(quality='1080', video_format='mkv') == 'lang,res:1080'
    assert 'mkv' in command(mode='video', video_format='mkv')
    for wrong in ({'video_format': 'avi'}, {'audio_quality': '999'}):
        with pytest.raises(MultitoolError):
            command(mode='video', **wrong)


def test_only_mp3_has_a_quality():
    def quality(**more):
        found = command(**more)
        return found[found.index('--audio-quality') + 1] if '--audio-quality' in found else None
    assert quality(audio_rule='mp3') == '0' and quality(audio_rule='mp3', audio_quality='320') == '320K'
    assert quality(audio_rule='flac', audio_quality='320') is None and quality(audio_rule='wav') is None
    assert quality(audio_quality='128') == '0'                          # Automatic: as before


def test_a_wav_never_asks_ytdlp_for_its_cover():
    wav = command(audio_rule='wav')
    assert '--embed-thumbnail' not in wav and '--write-thumbnail' in wav
    assert '--write-thumbnail' not in command(audio_rule='wav', thumbnail=False)
    assert all('--embed-thumbnail' in command(audio_rule=rule) for rule in logic.AUDIO_RULES if rule != 'wav')


def test_continue_and_retry_keep_it():
    request = logic.Request('https://a/b', 'video', quality='1080', video_format='mkv', audio_quality='192')
    assert logic.proceed(request, logic.Result('u')).quality == logic.retry(request, logic.Result('u')).quality == '1080'
    assert unfinished.request_of(unfinished.entry_of(request)) == request


def test_every_limit_has_its_words(in_language):
    assert list(texts.VIDEO_QUALITIES) == list(logic.VIDEO_QUALITY) and list(texts.AUDIO_QUALITIES) == list(logic.MP3_QUALITY)
    assert list(texts.AUDIO_RULES) == list(logic.AUDIO_RULES) == list(texts.AUDIO_TIPS)
    assert list(texts.VIDEO_FORMATS) == list(logic.VIDEO_FORMATS) == list(texts.VIDEO_TIPS)
    assert set(logic.AUDIO_SUFFIXES) == set(logic.AUDIO_RULES) - {'original'}
    assert '320' in logic.rule_name('mp3', '320') and '320' not in logic.rule_name('flac', '320')


def test_links_left_over_from_an_older_version_still_go_on():
    entry = unfinished.entry_of(logic.Request('https://a/b'))
    del entry['audio_quality'], entry['video_format']
    assert unfinished.request_of(entry) == logic.Request('https://a/b')
    album = unfinished.entry_of(logic.Album('Mix', [logic.AlbumTrack('https://a/b', 'b')]))
    del album['audio_quality']
    assert unfinished.request_of(album).audio_quality == 'best'
    assert unfinished.request_of(entry | {'video_format': 'avi'}) is None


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


@pytest.mark.gui
def test_each_choice_shows_only_where_it_counts_and_goes_along(qtbot, isolated_settings, monkeypatch):
    asked = []
    monkeypatch.setattr(logic, 'download', lambda request, guard, **kw: asked.append(request) or logic.Result(request.url))
    tab = ui.DownloaderTab(Context(isolated_settings, JobManager(), Bus(), lambda line: None, current_guard))
    qtbot.addWidget(tab)
    boxes = tab.rule, tab.audio_quality, tab.video_format, tab.quality

    def shown():
        return [not box.isHidden() for box in boxes]
    assert tab.rule.currentData() == 'm4a_else_mp3' and shown() == [True, False, False, False]
    tab.rule.setCurrentIndex(tab.rule.findData('mp3'))
    assert shown() == [True, True, False, False] and tab.rule.toolTip() == texts.AUDIO_TIPS['mp3']
    tab.audio_quality.setCurrentIndex(tab.audio_quality.findData('192'))
    tab.rule.setCurrentIndex(tab.rule.findData('flac'))
    assert shown() == [True, False, False, False]
    tab.rule.setCurrentIndex(tab.rule.findData('mp3'))
    tab.mode_switch.buttons['video'].click()
    tab.video_format.setCurrentIndex(tab.video_format.findData('mkv'))
    assert shown() == [False, False, True, True]
    tab.urls.setPlainText('https://a/b')
    tab.start()
    qtbot.waitUntil(lambda: not tab.running, timeout=5000)
    assert (asked[0].audio_rule, asked[0].audio_quality, asked[0].video_format) == ('mp3', '192', 'mkv')
    assert (logic.options()['format'], logic.options()['audio_quality'], logic.options()['video_format']) == ('mp3', '192', 'mkv')

"""settings.json of older versions of the app (as V7.45, V8.23.0 and V9.0.1 wrote it), of a newer one, and with single values nobody can use."""
import json

import pytest

from core import parallel, settings
from core.settings import DEFAULTS, Settings

# before there were skins, the status bar switch and button layouts
V7_45 = {'output_root': 'C:/Music out', 'tool_paths': {'ffmpeg': '', 'ffprobe': '', 'yt-dlp': 'C:/yt-dlp.exe'}, 'parallel_files': 4,
         'parallel_downloads': 3, 'cookies_browser': '', 'animations': True, 'update_checked': 0, 'update_found': None,
         'player': {'volume': 35, 'shuffle': True, 'repeat': 'all', 'eq_gains': [1, 0, 0, 0, 0, 0, 0, 0, 0, -2]},
         'downloader': {'mode': 'video', 'format': 'm4a_else_mp3', 'playlist': 'ask', 'archives_imported': True},
         'converter': {'preset': 'MP3', 'encoder': 'libmp3lame', 'muxer': 'mp3', 'extension': 'mp3', 'rate': 'Preserve', 'channels': 'Preserve',
                       'bits': '16', 'mode': 'Bitrate (kbps)', 'amount': '256'},
         'analyzer': {'bpm_range': 'Automatic'}}
V8_23 = {**V7_45, 'appearance': 'dark', 'skin': 'silver', 'status_bar': False, 'player_reopen_list': True, 'player_media_keys': True,
         'save_to_originals': False, 'ask_before_originals': True,
         'button_layout': {'downloader': 'top', 'library': 'classic', 'converter': 'classic', 'analyzer': 'classic', 'player': 'side'},
         'player': {**V7_45['player'], 'folder_rows': 'roomy', 'cover_size': 200, 'mini_pos': [10, 20]}}
V9_0 = {**V8_23, 'skin': 'mono', 'side_menu_narrow': True, 'side_menu_open': ['analyzer'], 'update_every': 'week', 'update_then': 'tell',
        'update_under_way': '', 'analyzer': {'bpm_range': 'Automatic', 'key_style': 'name', 'set_made': True, 'set_shape': 'tempo'}}


@pytest.fixture
def opened():
    """The app's settings, read from a file with this in it."""
    def start(saved: dict) -> Settings:
        settings.config_path().write_text(json.dumps(saved), 'utf-8')
        settings.reset()
        return settings.current()
    return start


@pytest.mark.parametrize('saved, skin', [(V7_45, 'silver'), (V8_23, 'silver'), (V9_0, 'mono')])
def test_what_an_older_version_saved_still_counts(opened, saved, skin):
    from tools.analyzer import logic as analyzer
    from tools.converter import logic as converter
    from tools.downloader import logic as downloader
    from tools.player import logic as player
    store = opened(saved)
    assert store.problem is None and store.get('skin') == skin
    assert {key: store.get(key) for key in saved if key != 'skin'} == {key: value for key, value in saved.items() if key != 'skin'}
    assert all(store.get(key) == DEFAULTS[key] for key in DEFAULTS if key not in saved and key != 'skin')
    plays = player.options()
    assert (plays['volume'], plays['shuffle'], plays['repeat'], player.eq_options()['gains'][-1]) == (35, True, 'all', -2)
    assert plays['folder_rows'] == saved['player'].get('folder_rows', 'compact')
    assert (downloader.options()['mode'], analyzer.options()['bpm_range']) == ('video', 'Automatic')
    assert converter.options()['rates'] == {converter.rate_key('MP3', 'libmp3lame'): {'mode': 'Bitrate (kbps)', 'Bitrate (kbps)': '256'}}


def test_what_a_newer_version_saved_is_still_there_after_this_one_saved(opened):
    newer = {**V9_0, 'from_later': {'a': [1, None]}, 'nothing_yet': None, 'player': {**V9_0['player'], 'from_later': 'x'},
             'tool_paths': {**V9_0['tool_paths'], 'another': {'path': 'x'}}}
    store = opened(newer)
    store.update_section('player', volume=50)
    store.set('status_bar', True)
    after = json.loads(store.path.read_text('utf-8'))
    assert store.problem is None and after == {**newer, 'status_bar': True, 'player': {**newer['player'], 'volume': 50}}


def test_a_wrong_value_inside_a_setting_leaves_the_others_alone(opened):
    """A program's place that is no text kept Settings, and so the window, from opening."""
    store = opened({'tool_paths': {'ffmpeg': ['x'], 'ffprobe': None, 'yt-dlp': 'C:/yt-dlp.exe'}, 'button_layout': {'player': 5, 'library': 'side'}})
    assert store.get('tool_paths') == {'ffmpeg': '', 'ffprobe': '', 'yt-dlp': 'C:/yt-dlp.exe'}
    assert store.get('button_layout') == {**DEFAULTS['button_layout'], 'library': 'side'}
    assert store.problem == ('values', None, 'tool_paths.ffmpeg, button_layout.player')


@pytest.mark.parametrize('number', ['Infinity', '-Infinity', 'NaN', '1e999'])
def test_a_number_without_an_end_gives_the_standard_one(opened, number):
    settings.config_path().write_text('{"parallel_downloads": %s}' % number, 'utf-8')
    settings.reset()
    assert settings.current().problem == ('values', None, 'parallel_downloads') and parallel.download_workers() == 3

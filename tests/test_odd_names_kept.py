"""Half a character in a name (Windows allows it in a folder name, UTF-8 has no form for it): what the app remembers is still
written, and comes back the same."""
import json
import threading

import pytest

from core.settings import Settings
from tools.downloader import logic as download
from tools.downloader.unfinished import UnfinishedFile, entry_of

ODD = 'C:/Music/half \ud83d'


def test_a_folder_with_an_odd_name_does_not_stop_the_settings_from_being_saved(tmp_path):
    store = Settings(tmp_path / 'settings.json')
    store.set('volume', 33)
    store.set('last_folder', ODD)           # raised UnicodeEncodeError, and so did every later save
    store.set('volume', 44)
    store.update_section('player', recent_folders=[ODD, 'C:/Música'])
    assert store.flush(0)
    again = Settings(store.path)
    assert again.problem is None
    assert (again.get('volume'), again.get('last_folder'), again.section('player')) == (44, ODD, {'recent_folders': [ODD, 'C:/Música']})
    again.set('player', {})
    again.set('last_folder', 'C:/Música')   # back to readable text as soon as it can be
    assert 'C:/Música' in again.path.read_text('utf-8')


@pytest.mark.parametrize('later', [False, True])
def test_unfinished_links_with_an_odd_name_are_kept(tmp_path, later):
    kept, failures = UnfinishedFile(tmp_path), []
    entry = entry_of(download.Album('Mix \ud83d', [download.AlbumTrack('https://site/a', 'One \udc00')]))
    if later:
        kept.write_later([entry], failures.append)
        for thread in threading.enumerate():
            if thread.name.startswith('save-settings'):
                thread.join(5)
    else:
        kept.write([entry])
    assert kept.read() == json.loads(json.dumps([entry])) and not failures

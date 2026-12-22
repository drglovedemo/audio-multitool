"""Tidy names… (v.8.10.0): what is proposed, and above all what is left alone (tools/library/tidy.py)."""
import pytest

from tools.library import tidy
from tools.library.tidy import Options, propose


def after(title='', artist='', stem='x', options=Options(), **fields):
    now = {'title': title, 'artist': artist, 'track': '', **fields}
    proposal = propose(now, stem, options)
    new = {**now, **proposal.changes}
    return (new['artist'], new['title']) + (() if proposal.sure else ('unsure',))


@pytest.mark.parametrize('artist, title, wanted', [
    # advertising goes, the artist comes out of the title
    ('DaftPunkVEVO', 'Daft Punk - One More Time (Official Video)', ('Daft Punk', 'One More Time')),
    ('Daft Punk', 'Daft Punk - One More Time', ('Daft Punk', 'One More Time')),
    ('Daft Punk - Topic', 'One More Time [HD]', ('Daft Punk', 'One More Time')),
    ('AdeleVEVO', 'Adele - Hello', ('Adele', 'Hello')),
    ('Beyoncé', 'BEYONCE - Halo [Official Audio]', ('Beyoncé', 'Halo')),
    ('Zoé', 'Zoé – Soñé (Video Oficial)', ('Zoé', 'Soñé')),
    ('', 'Oasis - Live Forever', ('Oasis', 'Live Forever')),
    ('Oasis', 'Oasis - Live at Wembley', ('Oasis', 'Live at Wembley')),
    ('Daft Punk', 'Daft Punk feat. Pharrell - Get Lucky', ('Daft Punk feat. Pharrell', 'Get Lucky')),
    ('Daft Punk, Pharrell', 'Daft Punk - Get Lucky', ('Daft Punk, Pharrell', 'Get Lucky')),
    ('  Zoé ', 'Labios   Rotos ', ('Zoé', 'Labios Rotos')),
    ('Artist', 'Artist - Song - Live', ('Artist', 'Song - Live')),              # split only once
    # a guess: the Artist tag says somebody else
    ('Some Label', 'Bonobo - Kerala', ('Bonobo', 'Kerala', 'unsure')),
    # everything that says something about the recording stays
    ('Zoé', 'Labios Rotos (Live)', ('Zoé', 'Labios Rotos (Live)')),
    ('Bonobo', 'Kerala (Four Tet Remix)', ('Bonobo', 'Kerala (Four Tet Remix)')),
    ('Queen', 'Bohemian Rhapsody - Remastered 2011', ('Queen', 'Bohemian Rhapsody - Remastered 2011')),
    ('Queen', 'Bohemian Rhapsody - 2011 Remaster', ('Queen', 'Bohemian Rhapsody - 2011 Remaster')),
    ('', 'Song - Radio Edit', ('', 'Song - Radio Edit')),
    ('', 'Song - Live', ('', 'Song - Live')),
    ('Zoé', 'Luna - En vivo', ('Zoé', 'Luna - En vivo')),
    ('Some Radio', 'Part 1 - Intro', ('Some Radio', 'Part 1 - Intro')),
    ('', '1999 - Prince', ('', '1999 - Prince')),
    ('Jay-Z', '99 Problems', ('Jay-Z', '99 Problems')),
    ('Artist', 'Song (feat. X)', ('Artist', 'Song (feat. X)')),
    ('VEVO', 'Song', ('VEVO', 'Song')),
    ('Artist', '(Official Video)', ('Artist', '(Official Video)')),             # a title is never left empty
    ('Кино', 'Группа крови', ('Кино', 'Группа крови')),
    ('宇多田ヒカル', 'First Love', ('宇多田ヒカル', 'First Love')),
    ('فيروز', 'نسم علينا الهوى', ('فيروز', 'نسم علينا الهوى')),
])
def test_titles_and_artists(artist, title, wanted):
    assert after(title, artist) == wanted


@pytest.mark.parametrize('stem, wanted', [
    ('Daft Punk - One More Time', {'artist': 'Daft Punk', 'title': 'One More Time'}),
    ('01 - Daft Punk - One More Time', {'track': '1', 'artist': 'Daft Punk', 'title': 'One More Time'}),
    ('01 Como Me Quieres', {'track': '1', 'title': 'Como Me Quieres'}),
    ('07. Rules', {'track': '7', 'title': 'Rules'}),
    ('12 - Kerala', {'track': '12', 'title': 'Kerala'}),
    ('3) Kerala', {'track': '3', 'title': 'Kerala'}),
    ('001 - Kerala', {'track': '1', 'title': 'Kerala'}),
    ('1-05 Kerala', {'disc': '1', 'track': '5', 'title': 'Kerala'}),
    ('02-kerala', {'track': '2', 'title': 'kerala'}),
    ('01_bonobo_-_kerala', {'track': '1', 'artist': 'bonobo', 'title': 'kerala'}),
    ('Bonobo - 02 Break Apart', {'track': '2', 'artist': 'Bonobo', 'title': 'Break Apart'}),
    ('Jay-Z - 99 Problems', {'artist': 'Jay-Z', 'title': '99 Problems'}),
    ('Unknown - track_0042', {'title': 'track_0042'}),
    ('A⧸B - What？ ＂x＂', {'artist': 'A/B', 'title': 'What? "x"'}),              # yt-dlp's stand-ins for forbidden characters
    ('宇多田ヒカル - 誰？', {'artist': '宇多田ヒカル', 'title': '誰？'}),            # here they are ordinary writing
    ('Rick Astley - Never Gonna Give You Up [dQw4w9WgXcQ]', {'artist': 'Rick Astley', 'title': 'Never Gonna Give You Up'}),
    # a number that belongs to the name
    ('99 Problems', {'title': '99 Problems'}),
    ('7 rings', {'title': '7 rings'}),
    ('2-Step', {'title': '2-Step'}),
    ('24-7 Love', {'title': '24-7 Love'}),
    ('3.14', {'title': '3.14'}),
    ('007 Theme', {'title': '007 Theme'}),
    ('1979', {'title': '1979'}),
    ('311 - Down', {'title': '311 - Down'}),                                    # (a band; a mere number is no artist here)
    ('Song - Live', {'title': 'Song - Live'}),
    ('Song [Remasterizada]', {'title': 'Song [Remasterizada]'}),
])
def test_a_file_name_says(stem, wanted):
    assert tidy.from_file_name(stem) == wanted


def test_only_empty_tags_are_filled():
    fill = Options(extras=False, split=False)
    assert propose({}, '03 - Bonobo - Kerala', fill).changes == {'artist': 'Bonobo', 'title': 'Kerala', 'track': '3'}
    assert propose({'title': 'Kerala', 'artist': 'B', 'track': '9'}, '03 - Bonobo - Kerala', fill).changes == {}
    assert propose({'title': 'Kerala'}, 'Bonobo - Kerala (Official Video)', fill).changes == {'artist': 'Bonobo'}
    assert propose({'title': 'Another'}, 'Bonobo - Kerala', fill).changes == {}         # the file's name is about another song
    assert propose({'artist': 'Bonobo'}, 'Bonobo - Kerala', fill).changes == {'title': 'Kerala'}
    assert propose({'artist': 'Label'}, 'Bonobo - Kerala', fill).changes == {'title': 'Bonobo - Kerala'}
    assert not propose({'artist': 'Label'}, 'Bonobo - Kerala', Options()).sure
    assert propose({}, 'Bonobo - Kerala', Options(fill=False)).changes == {}


def test_each_switch_alone():
    song = {'title': 'Daft Punk - One More Time (Official Video)', 'artist': 'DaftPunkVEVO'}
    assert propose(song, 'x', Options(split=False, fill=False)).changes == \
        {'title': 'Daft Punk - One More Time', 'artist': 'DaftPunk'}
    assert propose(song, 'x', Options(extras=False, fill=False)).changes == \
        {'title': 'One More Time (Official Video)', 'artist': 'Daft Punk'}
    assert propose(song, 'x', Options(False, False, False)).changes == {}


@pytest.mark.parametrize('text, wanted', [
    ('DAFT PUNK', 'Daft Punk'), ('one more time', 'One More Time'), ("DON'T STOP (LIVE)", "Don't Stop (Live)"),
    ('DJ SHADOW', 'DJ Shadow'), ('ROCKY IV', 'Rocky IV'), ('CORAZÓN ESPINADO', 'Corazón Espinado'),
    ('FEATHER (FEAT. CISE STARR)', 'Feather (feat. Cise Starr)'), ('ABBA', 'ABBA'), ('MGMT', 'MGMT'),
    ('One more Time', 'One more Time'), ('deadmau5', 'Deadmau5'),
    ('誰', '誰'), ('', ''), ('1979', '1979'),
])
def test_capitals(text, wanted):
    assert tidy.capitals(text) == wanted


def test_find_and_replace_takes_the_words_as_they_are():
    def change(find, replace, where=('title',), **fields):
        return propose(fields, 'x', Options(False, False, False, find=find, replace=replace, where=where)).changes
    assert change('ft.', 'feat.', title='Song FT. X') == {'title': 'Song feat. X'}      # small or capital letters alike
    assert change('.', r'\1', title='a.b') == {'title': r'a\1b'}                        # not a pattern
    assert change('Song', '', title='Song') == {}                                       # never without a title
    assert change('X', '', where=('artist', 'album'), title='X', artist='X', album='XY') == {'artist': '', 'album': 'Y'}
    assert change('', 'y', title='Song') == {}

"""The rules for names from the internet that Download and Library & Tags share (core/tidynames.py): only what is certain."""
import pytest

from core import tidynames


@pytest.mark.parametrize('title, clean', [
    ('One More Time (Official Video)', 'One More Time'),
    ('Song [Official Music Video] [HD]', 'Song'),
    ('Song (Official Video) (4K Remaster)', 'Song (4K Remaster)'),
    ('Canción (Video Oficial)', 'Canción'),
    ('Song (Lyrics)', 'Song'),
    ('Song (M/V)', 'Song'),
    ('Song (feat. X) [Official Audio]', 'Song (feat. X)'),
    # everything that says something about the recording stays
    ('Song (Official Remix)', 'Song (Official Remix)'),
    ('Song (Live)', 'Song (Live)'),
    ('Song (Official Live Video)', 'Song (Official Live Video)'),
    ('Song (2011 Remaster)', 'Song (2011 Remaster)'),
    ('Song [Extended Mix]', 'Song [Extended Mix]'),
    ('Song (Radio Edit)', 'Song (Radio Edit)'),
    ('Song (Official)', 'Song (Official)'),
    ('Song (Music)', 'Song (Music)'),
    ('Song ()', 'Song ()'),
    ('(Official Video)', '(Official Video)'),           # nothing would be left
])
def test_only_advertising_leaves_a_title(title, clean):
    assert tidynames.clean_title(title) == clean


@pytest.mark.parametrize('title, channel, found', [
    ('Daft Punk - One More Time', 'DaftPunkVEVO', ('Daft Punk', 'One More Time')),
    ('Daft Punk – Around the World - Live', 'Daft Punk', ('Daft Punk', 'Around the World - Live')),
    ('Daft Punk feat. Pharrell - Get Lucky', 'Daft Punk', ('Daft Punk feat. Pharrell', 'Get Lucky')),
    ('Beyoncé - Halo', 'beyonceVEVO', ('Beyoncé', 'Halo')),
    ('Café Tacvba y Zoé - Eres', 'Café Tacvba Oficial', ('Café Tacvba y Zoé', 'Eres')),
    # not certain: nothing is taken for an artist
    ('Interview with Daft Punk - Part 1', 'Daft Punk', ('', 'Interview with Daft Punk - Part 1')),
    ('Part 1 - Intro', 'Some Radio', ('', 'Part 1 - Intro')),
    ('One More Time - Daft Punk', 'Daft Punk', ('', 'One More Time - Daft Punk')),
    ('Artist - Song', 'A Label', ('', 'Artist - Song')),
    ('Jay-Z', 'Jay', ('', 'Jay-Z')),
    ('- Song', '', ('', '- Song')),
])
def test_the_artist_comes_out_of_the_title_only_when_the_channel_has_that_name(title, channel, found):
    assert tidynames.split_title(title, (channel,)) == found


def test_the_pieces_both_tools_use():
    assert tidynames.main_artist('Daft Punk feat. Pharrell') == 'Daft Punk' == tidynames.main_artist('Daft Punk')
    assert tidynames.without_topic('Zoé - Topic') == 'Zoé' and tidynames.without_topic('Topic') == 'Topic'
    assert tidynames.plain('DaftPunkVEVO') == tidynames.plain('Daft Punk') and tidynames.plain('Café Tacvba') == 'cafetacvba'

"""The DJ set's own player (v.8.44.0): what it plays, how it goes on when the set changes, and its panel. A pretend sound card, no FFmpeg."""
from __future__ import annotations

import threading
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel

from core.bus import Bus
from tools.analyzer import logic, setlist, texts
from tools.analyzer.live import column, deck, heard, panel, plan, wave
from tools.analyzer.live.knobs import How
from tools.analyzer.live.tone import Knobs
from tools.analyzer.tests import live_sounds as sounds
from tools.analyzer.tests.test_setview import fill, found, names, pick, ready, tab, view    # noqa: F401  (fixtures)

pytestmark = pytest.mark.gui


@pytest.fixture
def songs(monkeypatch):
    monkeypatch.setattr(heard, 'listen', lambda path, cancel=None: sounds.hear(path) if str(path) in sounds.SONGS else broken(path))
    made = []
    for number, bpm in enumerate((120.0, 122.0, 125.0, 124.0)):
        path = sounds.song(f'song{number}', bpm, bars=10, lead=0.2, seed=number + 1)
        made.append(setlist.song(path, logic.Result(path, bpm=bpm, key='A minor', camelot='8A', beat_strength=0.9), title=f'Song {number}', seconds=20.0))
    return made


def broken(path):
    from core.errors import MediaError
    raise MediaError(f'{path} is broken')


@pytest.fixture
def player(qtbot, isolated_settings, songs, monkeypatch):
    from tools.analyzer.live import mixer
    real = mixer.MixStream
    monkeypatch.setattr(mixer, 'MixStream', lambda *a, **k: real(*a, decoder=sounds.Ready, **k))
    ctx = SimpleNamespace(bus=Bus(), logged=[])
    ctx.log = ctx.logged.append
    made = deck.SetPlayer(ctx, output=sounds.silent_output)
    made.told, made.gone = [], []
    made.said.connect(lambda words, _error: made.told.append(words))
    made.lost.connect(made.gone.append)
    yield made
    made.close()
    assert not [line for line in ctx.logged if 'Error' in line or 'error' in line], ctx.logged


def until(qtbot, what):
    qtbot.waitUntil(what, timeout=40000)


def going(qtbot, player, songs, begin=0):
    player.play(songs, begin)
    until(qtbot, lambda: player.state == deck.PLAYING and player.mix is not None and player.at() > 0.3)


def test_the_set_plays_from_song_to_song_to_its_end(qtbot, player, songs):
    heard_songs = []
    player.changed.connect(lambda: player.current is not None and (not heard_songs or heard_songs[-1] != player.current) and heard_songs.append(player.current))
    going(qtbot, player, songs)
    assert player.song is songs[0] and player.following is songs[1] and player.mix.kind == plan.BLEND and player.mix.on_beat
    player.seek(14)
    until(qtbot, lambda: player.current == songs[1].id)
    assert player.following is songs[2]
    for following in songs[2:]:
        until(qtbot, lambda: player.mix is not None and player.state == deck.PLAYING)
        player.seek(14)
        until(qtbot, lambda: player.current == following.id)
    until(qtbot, lambda: player.at() > 1)
    player.seek(18)
    until(qtbot, lambda: not player.active)
    assert heard_songs == [one.id for one in songs] and player.song is None and not player.told


def test_play_from_the_middle_next_and_previous(qtbot, player, songs):
    going(qtbot, player, songs, 2)
    assert player.song is songs[2]
    player.next()
    until(qtbot, lambda: player.current == songs[3].id)
    assert player.following is None and player.mix is None
    until(qtbot, lambda: player.at() > deck.AGAIN_S + 0.5)
    player.previous()                                                           # late in a song: it begins again
    until(qtbot, lambda: 0 <= player.at() < 2)
    assert player.current == songs[3].id
    player.previous()
    until(qtbot, lambda: player.current == songs[2].id and player.state == deck.PLAYING)


def test_a_song_whose_file_was_replaced_is_listened_to_again(qtbot, player, songs, monkeypatch):
    stamps, listened, real = {}, [], heard.listen
    monkeypatch.setattr(deck, 'memory', SimpleNamespace(stamp=lambda path: stamps.get(str(path), (1, 1))))
    monkeypatch.setattr(heard, 'listen', lambda path, cancel=None: listened.append(str(path)) or real(path, cancel))
    going(qtbot, player, songs)
    first = str(songs[0].path)
    player.play(songs, 0)
    until(qtbot, lambda: player.state == deck.PLAYING and player.mix is not None)
    assert listened.count(first) == 1               # the same file: once is enough
    stamps[first] = (2, 2)
    player.play(songs, 0)
    until(qtbot, lambda: player.state == deck.PLAYING and player.mix is not None)
    until(qtbot, lambda: listened.count(first) == 2)


def test_a_drive_that_is_asleep_does_not_hold_the_window(qtbot, player, songs, monkeypatch):
    """Whether a file is still the same is asked in the background, never on the window's thread."""
    going(qtbot, player, songs)
    asked = []
    monkeypatch.setattr(deck, 'memory', SimpleNamespace(stamp=lambda path: asked.append(threading.current_thread() is threading.main_thread())))
    player.play(songs, 0)
    until(qtbot, lambda: player.state == deck.PLAYING and player.mix is not None and bool(asked))
    assert not any(asked)


def test_pause_seek_and_going_on_while_paused(qtbot, player, songs):
    going(qtbot, player, songs)
    player.toggle()
    until(qtbot, lambda: player.state == deck.PAUSED)
    at = player.at()
    qtbot.wait(150)
    assert player.at() == at
    player.seek(9)
    until(qtbot, lambda: player.at() == pytest.approx(9, abs=0.1))
    assert player.state == deck.PAUSED
    player.next()
    until(qtbot, lambda: player.current == songs[1].id)
    qtbot.wait(150)
    assert player.state == deck.PAUSED and player.at() < 0.5
    player.toggle()
    until(qtbot, lambda: player.at() > 1)


def test_mix_now(qtbot, player, songs):
    going(qtbot, player, songs)
    before = player.at()
    player.mix_now()
    until(qtbot, lambda: player.current == songs[1].id)
    assert player.at() < 15 and before < 8


def test_a_change_of_the_set_while_it_plays(qtbot, player, songs):
    going(qtbot, player, songs)
    player.show_set([songs[0], songs[2], songs[1], songs[3]])
    assert player.following is songs[2]
    until(qtbot, lambda: player._mix_for == (songs[0].id, songs[2].id))
    player.show_set([songs[2], songs[3]])                                       # the song that plays is taken out: it goes on
    assert player.current == songs[0].id and player.following is songs[2] and player.state == deck.PLAYING
    player.seek(14)
    until(qtbot, lambda: player.current == songs[2].id)


def test_how_a_change_is_made_can_be_chosen(qtbot, player, songs):
    chosen = {}
    player.how = lambda one, other: chosen.get(one.id, How())
    going(qtbot, player, songs)
    chosen[songs[0].id] = How(plan.CUT)
    player.plan_again()
    until(qtbot, lambda: player.mix is not None and player.mix.kind == plan.CUT)


def test_undo_of_a_choice_reaches_the_player(qtbot, player, songs):
    player.how = lambda one, other: How(*one.into[::2]) if one.into[1] == str(other.path) else How()
    going(qtbot, player, songs)
    chosen = [setlist.replace(songs[0], into=(plan.CUT, str(songs[1].path), 0)), *songs[1:]]
    for now, kind in ((chosen, plan.CUT), (songs, plan.BLEND), (chosen, plan.CUT)):
        player.show_set(now)
        until(qtbot, lambda: player.mix is not None and player.mix.kind == kind)
        until(qtbot, lambda: player.stream._next[1] is player.mix)


def test_another_sound_output_goes_on_at_the_same_place(qtbot, player, songs):
    going(qtbot, player, songs)
    player.seek(14)
    until(qtbot, lambda: player.current == songs[1].id and player.at() > 3 and player.mix is not None)
    before, stream = player.at(), player.stream
    player.audio._feeder.post('seek', 0.0)                                      # as the engine does it by itself for another output
    until(qtbot, lambda: player.stream is not stream and player.at() > before)
    assert player.current == songs[1].id and player.at() < before + 6
    until(qtbot, lambda: player.stream._next is not None and player.stream._next[1] is player.mix)
    until(qtbot, lambda: player.current == songs[2].id)


def test_the_song_that_comes_in_is_taken_out(qtbot, player, songs):
    going(qtbot, player, songs)
    player.seek(player.mix.out_at + 0.2 - 0.5)
    until(qtbot, lambda: player.stream is not None and player.stream.mixing)
    player.show_set([songs[0], *songs[2:]])
    until(qtbot, lambda: player.current == songs[1].id)
    assert player.song.id == songs[1].id and player.following.id == songs[2].id


def test_many_seeks_in_a_row_keep_what_follows(qtbot, player, songs):
    going(qtbot, player, songs)
    for burst in range(12):
        for step in range(3):
            player.seek(3 + burst % 4 + step)
            qtbot.wait((0, 30, 90)[step])
        until(qtbot, lambda: player.stream is not None and player.stream._next is not None and player.stream._next[1] is not None)


def test_a_song_that_cannot_be_played_is_left_out(qtbot, player, songs):
    bad = setlist.song('gone', logic.Result(sounds.Path('gone'), bpm=120.0, key='A minor', camelot='8A'))
    player.play([songs[0], bad, songs[2]])
    until(qtbot, lambda: player.mix is not None)
    assert player.gone == [bad.id] and player.told == ['gone is broken'] and player.following is songs[2]
    player.play([bad, songs[1]])
    until(qtbot, lambda: player.current == songs[1].id and player.state == deck.PLAYING)
    player.play([bad])
    until(qtbot, lambda: not player.active)


def test_any_keys_in_any_order(qtbot, player, songs, capsys):
    import random
    dice = random.Random(5)
    does = (player.next, player.previous, player.toggle, player.mix_now, player.stop, player.plan_again, lambda: player.seek(dice.uniform(0, 22)),
            lambda: player.play(songs, dice.randrange(4)), lambda: player.show_set(dice.sample(songs, 3)),
            lambda: setattr(player, 'knobs', Knobs(*(dice.uniform(-1, 1) for _ in range(4)))))
    player.play(songs)
    for _ in range(80):
        dice.choice(does)()
        qtbot.wait(dice.choice((0, 0, 5, 40, 120)))
    player.play(songs, 1)
    until(qtbot, lambda: player.state == deck.PLAYING and player.current == songs[1].id and player.at() > 1)
    until(qtbot, lambda: player.mix is not None)
    assert 'Traceback' not in capsys.readouterr().err


def test_only_one_thing_makes_sound(qtbot, player, songs):
    hushed = []
    player.ctx.bus.hush.connect(lambda: hushed.append(1))
    going(qtbot, player, songs)
    assert hushed and player.ctx.bus.deck is player                             # the Player was asked to be quiet; the media keys are the set's
    player.ctx.bus.say_playing('x.mp3', True)                                   # the Player starts
    until(qtbot, lambda: player.state == deck.PAUSED)
    assert player.ctx.bus.deck is None
    player.toggle()
    until(qtbot, lambda: player.state == deck.PLAYING)
    assert player.ctx.bus.deck is player
    player.ctx.bus.hush.emit()                                                  # a change is listened to
    until(qtbot, lambda: player.state == deck.PAUSED)
    player.stop()
    assert player.ctx.bus.deck is None and not player.active


def test_knobs_and_volume(qtbot, player, songs):
    assert player.volume == 80
    player.set_volume(35)
    player.knobs = Knobs(low=-1)
    going(qtbot, player, songs)
    assert player.stream.knobs == Knobs(low=-1) and player.audio.volume == pytest.approx(0.35) and logic.options()['set_volume'] == 35
    player.knobs = Knobs(filter=0.5)
    assert player.stream.knobs == Knobs(filter=0.5)


# ----- the panel -----

@pytest.fixture
def shown(qtbot, player, songs):
    made = panel.SetPlayerPanel(player)
    qtbot.addWidget(made)
    going(qtbot, player, songs)
    made.show()
    return made


def test_the_panel_shows_the_song_and_what_comes(qtbot, player, songs, shown):
    assert shown.name.words == 'Song 0' and '120 BPM' in shown.facts.text() and shown.count.text() == '1 / 4'
    assert shown.next_name.words == 'Song 1' and texts.DECK_IN.split('{')[0] in shown.soon.text()
    before = shown.wave.at
    until(qtbot, lambda: shown.wave.at > before)
    assert shown.wave.mix[0] == player.mix.out_at and len(shown.wave.bars()) == shown.wave.width() // wave.STEP
    shown.play_button.click()
    until(qtbot, lambda: player.state == deck.PAUSED)
    assert shown.play_button.accessibleName() == texts.DECK_PLAY and not shown._timer.isActive()
    QTest.mouseClick(shown.wave, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(shown.wave.width() // 2, 10))
    until(qtbot, lambda: player.at() == pytest.approx(shown.wave.length / 2, abs=0.2))
    player.toggle()
    player.next()
    player.next()
    player.next()
    until(qtbot, lambda: player.current == songs[3].id)
    until(qtbot, lambda: shown.soon.text() == texts.DECK_LAST)
    assert not shown.next_button.isEnabled() and not shown.mix_key.isVisibleTo(shown)
    shown.close_button.click()
    assert not player.active


def test_the_knobs_turn_with_mouse_and_keys(qtbot, player, shown):
    knob = shown.low
    QTest.mousePress(knob, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(20, 60))
    QTest.mouseMove(knob, QPoint(20, 5))
    QTest.mouseRelease(knob, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(20, 5))
    assert knob.turn == pytest.approx(0.5, abs=0.02) and player.knobs.low == knob.turn and knob.accessibleDescription() == '+3'
    QTest.mouseDClick(knob, Qt.MouseButton.LeftButton)
    assert knob.value() == 0 and player.knobs == Knobs()
    knob.setValue(-100)
    assert knob.accessibleDescription() == texts.DECK_OFF
    QTest.keyClick(knob, Qt.Key.Key_Up)
    assert knob.value() == -95
    QTest.keyClick(knob, Qt.Key.Key_Home)
    assert knob.value() == 0
    shown.filter.setValue(-50)
    assert player.knobs.filter == -0.5 and shown.filter.accessibleDescription().endswith(('k', '0'))
    shown.volume.setValue(20)
    assert player.volume == 20


# ----- on the page -----

def test_the_player_opens_on_the_page_with_the_set(qtbot, view, monkeypatch):    # noqa: F811
    view.player._output = sounds.silent_output
    monkeypatch.setattr(heard, 'listen', lambda path, cancel=None: sounds.hear(sounds.song(str(path), 120.0, bars=12)))
    from tools.analyzer.live import mixer
    real = mixer.MixStream
    monkeypatch.setattr(mixer, 'MixStream', lambda *a, **k: real(*a, decoder=sounds.Ready, **k))
    assert not view.deck.isVisibleTo(view)
    view.play_button.click()
    until(qtbot, lambda: view.player.state == deck.PLAYING)
    assert view.deck.isVisibleTo(view) and not view.play_button.isEnabled()
    assert view.table.is_playing(view.set.songs[0]) and view.line.playing == view.set.songs[0].id
    whole, short, room = view.deck.tall(True), view.deck.tall(False), view.beside.height() - column.GAP - column.SONG_LEAST
    view.beside.fit()
    assert short < whole and view.beside.upper.isVisibleTo(view) == (short <= room)
    view.player.next()
    until(qtbot, lambda: view.line.playing == view.set.songs[1].id)
    assert view.table.is_playing(view.set.songs[1])
    view.move([view.set.songs[4].id], 2)
    assert view.player.following is view.set.songs[2]
    view.player.stop()
    assert not view.deck.isVisibleTo(view) and view.play_button.isEnabled() and not view.table.playing
    view.play_button.click()
    until(qtbot, lambda: view.player.state == deck.PLAYING)
    view.clear_list()                                                           # the music never goes on where its keys are out of sight
    assert not view.player.active


def test_what_was_chosen_for_a_transition(qtbot, view, tab, isolated_settings):    # noqa: F811
    view.resize(1000, 600)
    asked = []
    view.table.how_wanted.disconnect()
    view.table.how_wanted.connect(asked.append)
    QTest.mouseClick(view.table.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, view.table.how_place(1).center())
    assert asked == [1] and view.table.kinds == [How()] * 4
    one, other = view.set.songs[1:3]
    view.set_how(one.id, How(plan.FILTER, 64))
    assert view.table.kinds == [How(), How(plan.FILTER, 64), How(), How()] and view.set.last_change == 'mix'
    view._leave()
    from tools.analyzer import setstore
    again = setstore.Store().current()[0]
    assert again[1].into == (plan.FILTER, str(other.path), 64) and again[0].into == setlist.NOT_CHOSEN
    view.move([other.id], 0)                                                    # another song follows now: what was chosen does not count for it
    assert view.table.kinds == [How()] * 4
    view.undo()
    assert view.table.kinds[1] == How(plan.FILTER, 64)
    view.undo()
    assert view.table.kinds == [How()] * 4
    view.set_how(view.set.songs[-1].id, How(plan.CUT))                          # nothing follows the last one
    assert view.set.songs[-1].into == setlist.NOT_CHOSEN


def test_a_choice_from_version_8_44_is_understood():
    from tools.analyzer import setstore
    record = {'path': 'a.mp3', 'found': {}, 'into': ['blend', 'b.mp3']}
    assert setstore._song(record).into == ('blend', 'b.mp3', 0)
    for broken in (['nonsense', 'b.mp3', 0], ['blend', 'b.mp3', 5], ['blend', 3, 8], 'blend', ['blend']):
        assert setstore._song({**record, 'into': broken}).into == setlist.NOT_CHOSEN


def test_who_has_room_in_the_column(qtbot, shown):
    beside = column.Column(QLabel('the song'), QLabel('better songs'), shown)
    qtbot.addWidget(beside)
    beside.better.setVisible(False)
    beside.show()
    beside.open(True)
    tall, short, song = shown.tall(True), shown.tall(False), column.GAP + column.SONG_LEAST
    for high, upper, all_of_it in ((tall + song, True, True), (short + song, True, False), (short + song - 1, False, tall < short + song), (short + 10, False, False)):
        beside.resize(300, high)
        beside.fit()
        assert (beside.upper.isVisibleTo(beside), shown.coming.isVisibleTo(shown), shown.isVisibleTo(beside)) == (upper, all_of_it, True), high
    beside.better.setVisible(True)                                              # better songs were asked for: they come first
    beside.fit()
    assert beside.upper.isVisibleTo(beside) and not shown.isVisibleTo(beside)
    beside.better.setVisible(False)
    beside.open(False)
    assert beside.upper.isVisibleTo(beside) and not shown.isVisibleTo(beside)
    shown.setParent(None)                                                       # (each is closed by itself)


def test_the_set_can_still_go_to_the_player(view, tab):                         # noqa: F811
    got = []
    tab.ctx.bus.play_set.connect(got.append)
    view.play_in_player()
    assert [sounds.Path(path).stem for path in got[0]] == list('abcde')


def test_whole_songs_counts_for_the_song_that_plays(qtbot, player, songs):
    going(qtbot, player, songs)
    asked = []
    player._prepare, prepare = lambda: asked.append(player.whole) or prepare(), player._prepare
    player.show_set(songs, True)
    assert asked == [True] and player.whole
    player.show_set(songs, True)
    assert asked == [True]                                                      # nothing new

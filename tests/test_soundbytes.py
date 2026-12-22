"""A tag that claims more bytes than it has never takes sound with it (v.8.10.0): ``core/soundbytes.py``."""
import io
import shutil

import conftest
import pytest
from mutagen import apev2, flac, id3

from core import media, soundbytes, tags
from core.errors import MultitoolError, TagError

TOO_MUCH = 5000


@pytest.fixture
def noise(tmp_path):
    """Makes a file with sound that is nowhere silent, so every lost byte shows."""
    def make(name, *options):
        path = tmp_path / name
        conftest.ffmpeg('-f', 'lavfi', '-i', 'anoisesrc=d=2:seed=1', '-metadata', 'title=Old', *options, path)
        return path
    return make


def in_output(guard, source):
    target = guard.folder('Tagged') / source.name
    shutil.copyfile(source, target)
    return target


def refused(guard, path, **how):
    """The write is refused with the plain reason, and not one byte of the file changed."""
    before = path.read_bytes()
    with pytest.raises(TagError, match='part of the song'):
        tags.write_tags(path, guard, **how)
    assert path.read_bytes() == before


def grow(data: bytearray, at: int, step: int, mask: int = 7):
    """Make the 4-byte ID3 size at ``at`` claim ``step`` bytes more."""
    size = sum((data[at + n] & 0x7F) << 7 * (3 - n) for n in range(4)) + step
    data[at:at + 4] = bytes(size >> 7 * (3 - n) & 0x7F for n in range(4))


def ape_that_claims(path, step):
    tag = apev2.APEv2()
    tag['Artist'] = 'Someone'
    tag.save(path)
    data = bytearray(path.read_bytes())
    footer = data.rindex(b'APETAGEX')
    size = int.from_bytes(data[footer + 12:footer + 16], 'little') + step
    data[footer + 12:footer + 16] = size.to_bytes(4, 'little')
    path.write_bytes(data)
    return path


def test_clear_all_never_cuts_an_mp3_at_a_damaged_ape_tag(noise, guard):
    path = in_output(guard, ape_that_claims(noise('ape.mp3'), TOO_MUCH))
    assert media.ape_region(path) is None and soundbytes.layout(path).doubts == {soundbytes.APE}
    refused(guard, path, clear_all=True)
    sound = path.read_bytes()[-TOO_MUCH:]
    assert tags.write_tags(path, guard, {'title': 'New'}).fields['title'] == 'New'      # it is only left alone
    assert path.read_bytes()[-TOO_MUCH:] == sound


def test_the_fingerprint_sees_sound_inside_a_damaged_ape_tag(noise):
    path = ape_that_claims(noise('ape.mp3'), TOO_MUCH)
    before, data = media.audio_fingerprint(path), bytearray(path.read_bytes())
    data[-TOO_MUCH // 2] ^= 1
    path.write_bytes(data)
    assert media.audio_fingerprint(path) != before


@pytest.mark.parametrize('name, options', [('id3.mp3', ()), ('id3.aac', ('-f', 'adts', '-write_id3v2', '1'))])
def test_an_id3_tag_that_claims_too_much_is_never_written_over(noise, guard, name, options):
    path = in_output(guard, noise(name, '-b:a', '128k', *options))
    data = bytearray(path.read_bytes())
    if data[:3] != b'ID3':
        data = bytearray(b'ID3\3\0\0\0\0\0\0') + data
    grow(data, 6, TOO_MUCH)
    path.write_bytes(data)
    assert soundbytes.layout(path).doubts == {soundbytes.ID3}
    before = media.audio_fingerprint(path)
    refused(guard, path, changes={'title': 'New'})
    refused(guard, path, clear_all=True)
    data[TOO_MUCH // 2] ^= 1
    path.write_bytes(data)
    assert media.audio_fingerprint(path) != before


def test_a_frame_that_swallows_sound_is_noticed(noise, guard):
    """The tag's and its last frame's sizes agree, so the tag looks whole: the sound in it gives it away."""
    path = in_output(guard, noise('frame.mp3', '-b:a', '128k'))
    tag = id3.ID3(path)
    tag.clear()
    tag.add(id3.PRIV(owner='x', data=b'y'))
    tag.save(path, v2_version=3, padding=lambda info: 0)
    data = bytearray(path.read_bytes())
    grow(data, 6, TOO_MUCH)
    data[14:18] = (int.from_bytes(data[14:18]) + TOO_MUCH).to_bytes(4)
    path.write_bytes(data)
    refused(guard, path, clear_all=True)


@pytest.mark.parametrize('rest, fine', [(b'\0' * 20 + b'TPE1\0\0\0\5\0\0\0Band', False), (b'\0' * 20 + b'bits of an old tag', True)])
def test_what_comes_after_the_last_frame(noise, guard, rest, fine):
    """The rest of an older tag is only litter; frames behind a damaged place are the owner's."""
    path = in_output(guard, noise('tail.mp3', '-b:a', '128k'))
    data = bytearray(path.read_bytes())
    end = 10 + sum(data[6 + n] << 7 * (3 - n) for n in range(4))
    grow(data, 6, len(rest))
    data[end:end] = rest
    path.write_bytes(data)
    if not fine:
        return refused(guard, path, changes={'title': 'New'})
    before = media.audio_fingerprint(path)
    assert tags.write_tags(path, guard, {'title': 'New'}).fields['title'] == 'New'
    assert media.audio_fingerprint(path) == before


@pytest.mark.parametrize('frames', [1, 2, 3])
def test_even_one_whole_swallowed_frame_is_noticed(noise, guard, frames):
    path = in_output(guard, noise('few.mp3', '-b:a', '128k'))
    data = bytearray(path.read_bytes())
    end = 10 + sum(data[6 + n] << 7 * (3 - n) for n in range(4))
    for _ in range(frames):
        end += soundbytes._frame(data, end)[0]
    grow(data, 6, end - 10 - sum(data[6 + n] << 7 * (3 - n) for n in range(4)))
    path.write_bytes(data)
    refused(guard, path, changes={'title': 'New'})


def test_sound_that_only_begins_like_an_id3v1_tag_stays(noise, guard):
    path = in_output(guard, noise('v1.mp3'))
    path.write_bytes(path.read_bytes() + b'TAG' + bytes(range(1, 126)))
    refused(guard, path, clear_all=True)


def ape_of(length) -> bytes:
    for size in range(1, length):
        tag, made = apev2.APEv2(), io.BytesIO()
        tag['Title'] = 'x' * size
        tag.save(made)
        if len(made.getvalue()) == length:
            return made.getvalue()
    raise AssertionError('no such tag')


V1 = b'TAG' + b'Old\1\2 title'.ljust(30, b'\0') + b'Band'.ljust(30, b'\0') + b'\0' * 34 + b'\x0b\0'.ljust(28, b'\0') + b'\0\5\x11'


def saved_and_the_sound_is_whole(guard, path, sound):
    found = soundbytes.layout(path)
    assert not found.doubts and found.sound[0][1] - found.sound[0][0] == len(sound)
    fingerprint = media.packet_fingerprint(path)
    tags.write_tags(path, guard, {'title': 'New'})
    assert tags.read_tags(path).fields['title'] == 'New' and sound in path.read_bytes()
    assert media.packet_fingerprint(path) == fingerprint
    tags.write_tags(path, guard, clear_all=True)
    assert sound in path.read_bytes() and media.packet_fingerprint(path) == fingerprint


def bare(noise, name='bare.mp3') -> bytes:
    return noise(name, '-write_id3v1', '0', '-id3v2_version', '0').read_bytes()


@pytest.mark.parametrize('length', [130, 131, 132])
def test_an_ape_tag_of_131_bytes_is_no_id3v1_tag(noise, guard, length):
    """Its last 128 bytes begin with TAG: the end of the word APETAGEX."""
    sound = bare(noise)
    path = guard.folder('Tagged') / 'song.mp3'
    path.write_bytes(sound + ape_of(length))
    saved_and_the_sound_is_whole(guard, path, sound)


@pytest.mark.parametrize('between', [b'', ape_of(140)])
def test_an_id3v1_tag_with_control_characters_right_behind_the_sound(noise, guard, between):
    sound = bare(noise)
    path = guard.folder('Tagged') / 'song.mp3'
    path.write_bytes(sound + between + V1)
    saved_and_the_sound_is_whole(guard, path, sound)


def test_such_a_tag_without_proof_is_still_refused(noise, guard):
    """The sound's last frame is cut or damaged, a wrong APEv2 tag is before it, or it holds hardly any text."""
    sound = bare(noise)
    path = guard.folder('Tagged') / 'song.mp3'
    wrong = bytearray(ape_of(140))
    wrong[-20] += 40                                                # the footer claims 40 bytes more
    for before in (sound[:-5], sound + b'\0' * 3, sound[-300:], sound + bytes(wrong)):
        path.write_bytes(before + V1)
        assert soundbytes.ID3V1 in soundbytes.layout(path).doubts
        refused(guard, path, clear_all=True)


@pytest.mark.parametrize('how', [{'changes': {'title': 'New'}}, {'clear_all': True}])
def test_empty_space_in_a_flac_that_covers_sound_is_never_dropped(noise, guard, how):
    path = in_output(guard, noise('pad.flac'))
    file = flac.FLAC(path)
    file.save(padding=lambda info: 100)
    data = bytearray(path.read_bytes())
    at = data.index(b'\x81\0\0\x64')                         # the last block: 100 empty bytes
    data[at + 1:at + 4] = (100 + TOO_MUCH).to_bytes(3)
    path.write_bytes(data)
    assert soundbytes.layout(path).doubts == {soundbytes.BLOCKS}
    refused(guard, path, **how)


def test_a_wavpack_file_is_not_cut_at_a_damaged_tag(noise, guard):
    path = in_output(guard, ape_that_claims(noise('ape.wv', '-c:a', 'wavpack'), TOO_MUCH))
    refused(guard, path, changes={'title': 'New'})
    refused(guard, path, clear_all=True)


def test_a_wav_text_chunk_that_covers_the_sound_is_refused(noise, guard):
    path = in_output(guard, noise('list.wav'))
    data = bytearray(path.read_bytes())
    at = data.index(b'LIST')
    assert at < data.index(b'data')
    size = int.from_bytes(data[at + 4:at + 8], 'little') + TOO_MUCH
    data[at + 4:at + 8] = size.to_bytes(4, 'little')
    path.write_bytes(data)
    for how in ({'changes': {'title': 'New'}}, {'clear_all': True}):
        with pytest.raises(MultitoolError):
            tags.write_tags(path, guard, **how)
        assert path.read_bytes() == data


@pytest.mark.parametrize('fmt', ['mp3', 'aac', 'flac', 'wav', 'aiff'])
def test_a_healthy_file_has_no_doubts_and_its_tags_are_not_sound(sources, guard, fmt):
    path = in_output(guard, sources / f'tone.{fmt}')
    for _ in range(2):
        before = media.audio_fingerprint(path)
        tags.write_tags(path, guard, {'title': 'Ein Lied', 'comment': 'x' * 3000}, cover=(sources / 'red.jpg').read_bytes())
        found = soundbytes.layout(path)
        assert not found.doubts and media.audio_fingerprint(path) == before
        data = path.read_bytes()
        assert not any(b'x' * 3000 in data[first:last] for first, last in found.sound)
    assert soundbytes.digest(path, found) == before.rsplit(':', 1)[1]


def test_whole_tags_of_every_kind_are_recognised(sources, tmp_path):
    path = tmp_path / 'song.mp3'
    sound = (sources / 'tone.mp3').read_bytes()
    sound = sound[10 + sum(sound[6 + n] << 7 * (3 - n) for n in range(4)):]

    def tag(version, body, flags=0):
        size = len(body)
        return b'ID3' + bytes([version, 0, flags]) + bytes(size >> 7 * (3 - n) & 0x7F for n in range(4)) + body
    title = b'TIT2\0\0\0\4\0\0\0Old'
    footer = tag(4, title, 0x10)
    big = b'APIC' + (300).to_bytes(4) + b'\0\0' + b'\0image/png\0\3\0' + bytes(287)     # iTunes: a plain size in v2.4
    for whole in (tag(3, title + b'\0' * 50), tag(4, title), tag(2, b'TT2\0\0\4\0Old'), tag(3, b''), tag(3, b'\0' * 7),
                  tag(3, b'\0\0\0\6' + b'\0' * 6 + title, 0x40), tag(3, title.replace(b'TIT2', b'TT2\0')),
                  footer + b'3DI' + footer[3:10], tag(4, title + big), tag(3, title) + tag(4, title)):
        path.write_bytes(whole + sound)
        found = soundbytes.layout(path)
        assert not found.doubts and found.sound == ((len(whole), len(whole + sound)),), whole


def test_a_second_sound_track_is_part_of_the_proof(sources, tmp_path):
    prints = []
    for number, pitch in enumerate((500, 600)):
        path = tmp_path / f'{number}.m4a'
        conftest.ffmpeg('-f', 'lavfi', '-i', 'sine=d=1', '-f', 'lavfi', '-i', f'sine=f={pitch}:d=1',
                        '-map', '0', '-map', '1', '-c:a', 'aac', path)
        prints.append(media.audio_fingerprint(path))
    assert prints[0] != prints[1]

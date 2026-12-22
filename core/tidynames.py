"""The names of songs that came from the internet (v.8.10.0): rules without files or windows, shared by Download (it tidies
a song before saving it, ``tools/downloader/tidy.py``) and Library & Tags (Tidy names…, ``tools/library/tidy.py``).

Only what is certain is corrected here: the artist comes out of a title only when somebody named says so, and only
brackets that hold nothing but words such as "Official Video", "Lyrics" or "HD" go; remix, live, feat. and remaster
always stay.
"""
from __future__ import annotations

import re
import unicodedata

_NOISE = {'official', 'oficial', 'officiel', 'music', 'musical', 'video', 'videoclip', 'clip', 'audio', 'lyric', 'lyrics',
          'letra', 'visualizer', 'visualiser', 'hd', 'hq', 'uhd', '4k', '1080p', '720p', 'mv', 'm/v', 'with', 'con', 'in'}
_NOISE_SURE = _NOISE - {'official', 'oficial', 'officiel', 'music', 'musical', 'clip', 'with', 'con', 'in'}   # one must be there
_BRACKETS = re.compile(r'\s*(?:\(([^()\[\]]*)\)|\[([^()\[\]]*)\])')
_DASH = re.compile(r'\s+[-–—]\s+')
_SEVERAL = re.compile(r'\s*(?:,|&|\+|\b(?:x|feat|ft|featuring|and|y)\b\.?)\s*', re.I)
_CHANNEL_WORDS = re.compile(r'(?:vevo|official|oficial|topic|music|tv|channel)+$')
# What yt-dlp writes for characters Windows does not allow in a name; the same here, so names look alike.
WIDE = str.maketrans({'"': '＂', '*': '＊', ':': '：', '<': '＜', '>': '＞', '?': '？', '|': '｜', '/': '⧸', '\\': '⧹'})


def plain(name: str) -> str:
    """A name reduced to its letters and digits, for comparing: "DaftPunkVEVO", "Daft Punk - Topic" -> "daftpunk"."""
    letters = unicodedata.normalize('NFKD', name).casefold()
    letters = ''.join(c for c in letters if c.isalnum())
    return _CHANNEL_WORDS.sub('', letters) or letters


def clean_title(title: str) -> str:
    """The title without brackets that only advertise: "(Official Video)", "[HD]", "(Lyrics)". A bracket with any other
    word in it stays whole: "(4K Remaster)", "(Official Remix)", "(Live)"."""
    def keep(match):
        words = [w.casefold() for w in re.split(r'[\s\-]+', match[1] or match[2] or '') if w]
        noise = words and all(w in _NOISE for w in words) and any(w in _NOISE_SURE for w in words)
        return '' if noise else match[0]
    return re.sub(r'\s{2,}', ' ', _BRACKETS.sub(keep, title)).strip() or title


def split_title(title: str, names) -> tuple[str, str]:
    """("Daft Punk", "One More Time") from "Daft Punk - One More Time" when one of ``names`` (the site's artist, the
    channel) is that artist, or the first of several ("Daft Punk feat. X"); else ('', title): a "Part 1 - Intro" stays whole."""
    parts = _DASH.split(title, maxsplit=1)
    if len(parts) != 2 or not all(part.strip() for part in parts):
        return '', title
    known = {plain(part) for name in names if name for part in (name, *name.split(', '))} - {''}
    artist = parts[0].strip()
    if plain(artist) in known or plain(main_artist(artist)) in known:     # the first of several is enough
        return artist, parts[1].strip()
    return '', title


def main_artist(artist: str) -> str:
    """The first of several artists: "Daft Punk" from "Daft Punk feat. Pharrell"."""
    return _SEVERAL.split(artist)[0]


def without_topic(channel: str) -> str:
    """"Zoé" from "Zoé - Topic", as YouTube calls the channels it makes for artists by itself."""
    return re.sub(r'\s+-\s+Topic$', '', channel)

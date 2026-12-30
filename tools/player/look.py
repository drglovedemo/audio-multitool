"""The Player's own style rules ("Hi-fi silver", v.8.5.0; DESIGN.md and design/style-tile.html).

Every colour, font, text size and pixel size comes from ``core.theme`` (``tools/player/tests/test_look.py`` fails on a
raw ``px`` or ``pt`` size or a font name typed here); nothing here is a new value. The app's one style sheet (``core.theme``) gives the shared controls their look;
these few rules add what only the Player has, set on the Player's page, its sidebar panel and the mini player:

- ``page_sheet``: the transport keys (32 px squares, the 44 px black play key), shuffle and repeat when on (teal on the
  pale phosphor tint, as in the tile), the times in Red Hat Mono and the equalizer's dB numbers.
- ``display_sheet``: the dark display look (vacuum-fluorescent display: dark glass, phosphor words, Doto for the time)
  of the sidebar panel and the mini player, its twin.

A rule set on a widget beats the app's rules whatever their specificity (Qt's cascade), so each state a rule touches
(hover, focus, disabled) is written out here again. Heights come from padding (the app's 18 px minimum content height
+ padding + border), never from ``min-height: 0``: a style sheet's minimum replaces the one set in code.
"""
from __future__ import annotations

from core import system, theme
from core.theme import (DISPLAY_CONTENT_HEIGHT, DISPLAY_PAD, DISPLAY_SMALL_HEIGHT, DISPLAY_SONG_HEIGHT,
                        HANDLE_OVERHANG, LINE, PALETTE as P, RING,
                        SEARCH_CLEAR, SEARCH_HEIGHT, SEEK_HANDLE, SEEK_TRACK, SEEK_TRACK_HOVER, SIZE_BODY, SIZE_DISPLAY, SIZE_NUMBER, SIZE_SECTION,
                        SIZE_SMALL, TIP_PAD_H, TIP_PAD_V, TRANSPORT_PAD, VOLUME_HANDLE, mix, scale_points)

KEY = 32                    # px: a transport key's square (tile: .tk)
PLAY_WIDTH = 44             # px: the black play key (tile: .tk.play)
KEY_GAP = 6                 # px between the transport keys
ROW_GAP = 12                # px between the page's rows
COVER_GAP = 16              # px between the cover and what is beside it
ICON = 18                   # px: the transport icons
INLINE_HEIGHT = 20          # px: a small button in the status line (Undo): its words' 18 px and the outline


def __getattr__(name: str):
    if name.lower() == 'teal':          # "playing" and "on": never amber (read live: it follows the theme)
        return P['teal']
    raise AttributeError(name)


def page_sheet() -> str:
    on = P['selection']
    return scale_points(f"""
QPushButton[transport="true"] {{ padding: {TRANSPORT_PAD}px 0px; }}
QPushButton[transport="true"]:focus {{ border: {RING}px solid {P['teal']};
    padding: {TRANSPORT_PAD - (RING - LINE)}px 0px; }}
QPushButton[transport="true"][on="true"] {{ background: {on}; border: {LINE}px solid {on}; }}
QPushButton[transport="true"][on="true"]:hover {{ background: {mix(on, P['teal'], 0.12)}; }}
QPushButton[transport="true"][on="true"]:focus {{ border: {RING}px solid {P['teal']}; }}
QPushButton[inline="true"] {{ padding: 0px {TIP_PAD_H}px; color: {P['text']}; font-weight: 600; }}
QPushButton[inline="true"]:focus {{ border: {RING}px solid {P['teal']}; padding: 0px {TIP_PAD_H - (RING - LINE)}px;
    min-height: {INLINE_HEIGHT - 2 * RING}px; }}
QFrame#SearchBar {{ background: {P['panel']}; border: {LINE}px solid {P['border']}; padding: {RING - LINE}px;
    border-radius: {SEARCH_HEIGHT // 2}px; }}
QFrame#SearchBar:hover {{ border-color: {P['line_strong']}; }}
QFrame#SearchBar[typing="true"] {{ border: {RING}px solid {P['teal']}; padding: 0px; }}
QLineEdit[role="search"], QLineEdit[role="search"]:hover, QLineEdit[role="search"]:focus {{ background: transparent;
    border: none; padding: 0px; color: {P['text']}; placeholder-text-color: {P['muted']}; }}
QPushButton#SearchClear {{ background: transparent; border: {LINE}px solid transparent; padding: 0px; min-height: 0px;
    border-radius: {SEARCH_CLEAR // 2}px; }}
QPushButton#SearchClear:hover {{ background: {P['hover']}; }}
QPushButton#SearchClear:pressed {{ background: {P['pressed']}; }}
QPushButton#SearchClear:focus {{ border: {RING}px solid {P['teal']}; }}
QFrame#RowButtons {{ background: {P['panel']}; border: {LINE}px solid {P['border']}; border-radius: {theme.RADIUS}px; }}
QFrame#RowButtons QPushButton {{ background: transparent; border: none; padding: 0px; min-height: 0px;
    border-radius: {theme.RADIUS_SMALL}px; }}
QFrame#RowButtons QPushButton:hover {{ background: {P['hover']}; }}
QFrame#RowButtons QPushButton:pressed {{ background: {P['pressed']}; }}
QLabel[role="clock"] {{ font-family: {theme.MONO}; font-weight: 500; font-size: {SIZE_SMALL}; color: {P['muted']}; }}
QLabel[role="gain"] {{ font-family: {theme.MONO}; font-weight: 500; font-size: {SIZE_NUMBER}; color: {P['text']}; }}
QLabel[role="gain_zero"] {{ font-family: {theme.MONO}; font-weight: 500; font-size: {SIZE_NUMBER}; color: {P['muted']}; }}
""")


def display_sheet() -> str:
    glass, text, dim, track, hover = P['vfd_glass'], P['vfd_text'], P['vfd_dim'], P['vfd_track'], P['vfd_hover']
    return scale_points(f"""
QLabel {{ color: {text}; }}
QLabel[role="strong"] {{ font-weight: 600; font-size: {SIZE_BODY}; }}
QLabel[role="dim"] {{ color: {dim}; font-size: {SIZE_SMALL}; }}
QLabel[role="time"] {{ font-family: {theme.DISPLAY}; font-weight: {theme.DISPLAY_WEIGHT}; font-size: {SIZE_DISPLAY}; color: {text}; }}
QLabel[role="time_small"] {{ font-family: {theme.DISPLAY}; font-weight: {theme.DISPLAY_WEIGHT}; font-size: {SIZE_SECTION}; color: {text}; }}
QPushButton, QPushButton[role="icon"], QPushButton[role="ghost"] {{ background: transparent;
    border: {LINE}px solid transparent; border-radius: {theme.RADIUS}px; padding: {DISPLAY_PAD}px 0px;
    min-height: {DISPLAY_CONTENT_HEIGHT}px; color: {text}; }}
QPushButton#OpenPlayingSong {{ padding: 0px; min-height: {DISPLAY_SONG_HEIGHT}px; text-align: left; }}
QPushButton[small="true"] {{ padding: 0px; min-height: {DISPLAY_SMALL_HEIGHT}px; }}
QPushButton:hover, QPushButton[role="icon"]:hover, QPushButton[role="ghost"]:hover {{ background: {hover};
    border: {LINE}px solid {hover}; }}
QPushButton:pressed, QPushButton[role="icon"]:pressed {{ background: {glass};
    border: {LINE}px solid {dim}; }}
QPushButton:focus, QPushButton[role="icon"]:focus, QPushButton[role="ghost"]:focus {{
    border: {LINE}px solid {text}; }}
QPushButton:disabled, QPushButton[role="icon"]:disabled {{ background: transparent;
    border: {LINE}px solid transparent; }}
QPushButton[role="primary"] {{ background: transparent; border: {LINE}px solid {dim}; }}
QPushButton[role="primary"]:hover {{ background: {hover}; border: {LINE}px solid {dim}; }}
QPushButton[role="primary"]:focus {{ border: {LINE}px solid {text}; }}
QPushButton[role="primary"]:disabled {{ background: transparent; border: {LINE}px solid {track}; }}
QSlider {{ background: transparent; border: none; }}
QSlider::groove:horizontal {{ background: {track}; height: {SEEK_TRACK}px; border: none; border-radius: 0px; }}
QSlider::sub-page:horizontal {{ background: {text}; height: {SEEK_TRACK}px; border: none; border-radius: 0px; }}
QSlider::handle:horizontal {{ background: transparent; border: none; width: {SEEK_HANDLE}px;
    margin: -{HANDLE_OVERHANG}px 0; }}
QSlider::groove:horizontal:hover, QSlider::sub-page:horizontal:hover {{ height: {SEEK_TRACK_HOVER}px; }}
QSlider::handle:horizontal:hover, QSlider::handle:horizontal:focus {{ background: {text};
    border-radius: {theme.RADIUS_SMALL}px; }}
QSlider:focus {{ border: {LINE}px solid {dim}; border-radius: {theme.RADIUS_SMALL}px; }}
QSlider::groove:horizontal:disabled, QSlider::sub-page:horizontal:disabled {{ background: {track}; }}
QSlider[role="volume"]::sub-page:horizontal {{ background: {dim}; }}
QSlider[role="volume"]::handle:horizontal {{ background: {text}; width: {VOLUME_HANDLE}px;
    margin: -{HANDLE_OVERHANG}px 0; border-radius: {LINE}px; }}
QToolTip {{ background: {P['text']}; color: {P['on_primary']}; border: {LINE}px solid {P['text']};
    padding: {TIP_PAD_V}px {TIP_PAD_H}px; border-radius: {theme.RADIUS}px;
    font-family: {theme.FONT_FAMILY}; font-weight: {theme.skin().windows_weight if system.IS_WINDOWS else 400}; font-size: {SIZE_BODY}; }}
""")


def display_colours() -> dict:
    """The cover's quiet square on the dark glass (no cover yet)."""
    return {'fill': P['vfd_track'], 'line': None, 'mark': P['vfd_dim']}


def page_colours() -> dict:
    """The cover's quiet square on the page."""
    return {'fill': P['surface'], 'line': P['line'], 'mark': P['muted']}


def ink(display: bool) -> str:
    """The transport icons' colour: phosphor on the dark glass, the quiet buttons' grey on the page."""
    return P['vfd_text'] if display else theme.DIM


def ink_off(display: bool) -> str:
    """A disabled transport icon."""
    return P['vfd_track'] if display else P['faint']

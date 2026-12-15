"""The Player's own style rules ("Hi-fi silver", v.8.5.0; DESIGN.md and design/style-tile.html).

Every colour comes from ``core.theme.PALETTE`` and every font from ``core.theme``; nothing here is a new value. The
app's one style sheet (``core.theme``) gives the shared controls their look; these few rules add what only the Player
has, set on the Player's page, its sidebar panel and the mini player:

- ``page_sheet``: the transport keys (32 px squares, the 44 px black play key), shuffle and repeat when on (teal on the
  pale phosphor tint, as in the tile), the times in Red Hat Mono and the equalizer's dB numbers.
- ``display_sheet``: the dark display look (vacuum-fluorescent display: dark glass, phosphor words, Doto for the time)
  of the sidebar panel and the mini player, its twin.

A rule set on a widget beats the app's rules whatever their specificity (Qt's cascade), so each state a rule touches
(hover, focus, disabled) is written out here again. Heights come from padding (the app's 18 px minimum content height
+ padding + border), never from ``min-height: 0``: a style sheet's minimum replaces the one set in code.
"""
from __future__ import annotations

from core import theme
from core.theme import DISPLAY, MONO, PALETTE as P, mix, scale_points

KEY = 32                    # px: a transport key's square (tile: .tk)
PLAY_WIDTH = 44             # px: the black play key (tile: .tk.play)
ICON = 18                   # px: the transport icons
TEAL = P['teal']            # "playing" and "on": never amber


def page_sheet() -> str:
    on = P['selection']
    return scale_points(f"""
QPushButton[transport="true"] {{ padding: 6px 0px; }}
QPushButton[transport="true"]:focus {{ border: 2px solid {P['teal']}; padding: 5px 0px; }}
QPushButton[transport="true"][on="true"] {{ background: {on}; border: 1px solid {on}; }}
QPushButton[transport="true"][on="true"]:hover {{ background: {mix(on, P['teal'], 0.12)}; }}
QPushButton[transport="true"][on="true"]:focus {{ border: 2px solid {P['teal']}; }}
QLabel[role="clock"] {{ font-family: {MONO}; font-weight: 500; font-size: 9pt; color: {P['muted']}; }}
QLabel[role="gain"] {{ font-family: {MONO}; font-weight: 500; font-size: 8.5pt; color: {P['text']}; }}
QLabel[role="gain_zero"] {{ font-family: {MONO}; font-weight: 500; font-size: 8.5pt; color: {P['muted']}; }}
""")


def display_sheet() -> str:
    glass, text, dim, track, hover = P['vfd_glass'], P['vfd_text'], P['vfd_dim'], P['vfd_track'], P['vfd_hover']
    return scale_points(f"""
QLabel {{ color: {text}; }}
QLabel[role="strong"] {{ font-weight: 600; font-size: 10pt; }}
QLabel[role="dim"] {{ color: {dim}; font-size: 9pt; }}
QLabel[role="time"] {{ font-family: {DISPLAY}; font-weight: 900; font-size: 14pt; color: {text}; }}
QLabel[role="time_small"] {{ font-family: {DISPLAY}; font-weight: 900; font-size: 11pt; color: {text}; }}
QPushButton, QPushButton[role="icon"], QPushButton[role="ghost"] {{ background: transparent;
    border: 1px solid transparent; border-radius: 4px; padding: 4px 0px; min-height: 18px; color: {text}; }}
QPushButton#OpenPlayingSong {{ padding: 0px; min-height: 42px; text-align: left; }}
QPushButton[small="true"] {{ padding: 0px; min-height: 22px; }}
QPushButton:hover, QPushButton[role="icon"]:hover, QPushButton[role="ghost"]:hover {{ background: {hover};
    border: 1px solid {hover}; }}
QPushButton:pressed, QPushButton[role="icon"]:pressed {{ background: {glass}; border: 1px solid {dim}; }}
QPushButton:focus, QPushButton[role="icon"]:focus, QPushButton[role="ghost"]:focus {{ border: 1px solid {text}; }}
QPushButton:disabled, QPushButton[role="icon"]:disabled {{ background: transparent; border: 1px solid transparent; }}
QPushButton[role="primary"] {{ background: transparent; border: 1px solid {dim}; }}
QPushButton[role="primary"]:hover {{ background: {hover}; border: 1px solid {dim}; }}
QPushButton[role="primary"]:focus {{ border: 1px solid {text}; }}
QPushButton[role="primary"]:disabled {{ background: transparent; border: 1px solid {track}; }}
QSlider {{ background: transparent; border: none; }}
QSlider::groove:horizontal {{ background: {track}; height: 2px; border: none; border-radius: 0px; }}
QSlider::sub-page:horizontal {{ background: {text}; height: 2px; border: none; border-radius: 0px; }}
QSlider::handle:horizontal {{ background: transparent; border: none; width: 8px; margin: -4px 0; }}
QSlider::groove:horizontal:hover, QSlider::sub-page:horizontal:hover {{ height: 4px; }}
QSlider::handle:horizontal:hover, QSlider::handle:horizontal:focus {{ background: {text}; border-radius: 2px; }}
QSlider:focus {{ border: 1px solid {dim}; border-radius: 2px; }}
QSlider::groove:horizontal:disabled, QSlider::sub-page:horizontal:disabled {{ background: {track}; }}
QSlider[role="volume"]::sub-page:horizontal {{ background: {dim}; }}
QSlider[role="volume"]::handle:horizontal {{ background: {text}; width: 4px; margin: -4px 0; border-radius: 1px; }}
QToolTip {{ background: {P['text']}; color: {P['on_primary']}; border: 1px solid {P['text']}; padding: 5px 8px;
    border-radius: 4px; font-family: 'Schibsted Grotesk'; font-weight: 400; font-size: 10pt; }}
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

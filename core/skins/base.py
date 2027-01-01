"""What a skin is made of (``Skin``). No Qt here; the palette roles are explained in ``core/theme.py`` (``LIGHT``)."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from core import system

# Roles that few skins set apart -> the role whose colour they take otherwise
FOLLOWS = {'list_text': 'text', 'list_dim': 'muted', 'playing': 'teal', 'nav_arrow': 'muted', 'key_arrow': 'muted',
           'list_ground': 'panel', 'key_face': 'panel',
           'mark': 'primary', 'track': 'line_strong',
           'nav_ground': 'surface', 'nav_text': 'text', 'nav_quiet': 'muted', 'nav_hover': 'hover',
           'nav_spot': 'pressed'}

# The brand logo's ground, bars and dot; the icon files (program, shortcuts) always have these
LOGO = ('#000000', '#f2f2f2', '#8c8c8c')


def weight(plain: int) -> int:
    """The weight of words that are plain (400) or a little stronger (500), one step more on Windows (v.8.25.3): its usual
    screens have so few pixels that thin letters look frayed there. The body font does the same (``theme.app_font``)."""
    return plain + 100 if system.IS_WINDOWS else plain


@dataclass(frozen=True)
class Skin:
    key: str                            # saved in the settings
    light: dict                         # palette role -> colour; the same roles as core.theme.LIGHT
    dark: dict
    ui: str                             # font families (files in assets/fonts or assets/fonts/skins)
    display: str                        # the status bar and the Player's display
    mono: str                           # times and numbers that line up
    font_files: tuple[str, ...] = ()    # in assets/fonts/skins, loaded when the skin is first used
    display_weight: int = 900
    windows_weight: int = 500           # the body font's weight on Windows, where 400 looks thin (elsewhere it is 400)
    text_scale: float = 1.0             # all text sizes, for a font that looks bigger or smaller than Schibsted Grotesk
    text_step: float = 0                # pt: every size becomes a multiple of this (pixel letters are only sharp on their grid)
    radius: int = 4                     # px: buttons, boxes
    radius_panel: int = 4               # px: lists, groups, menus, pop-ups
    radius_small: int = 2               # px: chips, check boxes, menu items
    radius_switch: int = 3              # px: an on/off switch (9 = a pill)
    row_trim: int = 0                   # px taken off the height of list rows
    sidebar_grows: bool = False         # wide letters: the sidebar takes the width its longest page name needs
    stroke: float = 1.75                # icon line width
    own_keys: bool = False              # the skin draws its keys itself (bevels, glass): no fading hover colours
    finish: bool = True                 # small repairs Hi-fi silver goes without (theme.finish)
    row_lines: bool = False             # a thin line under every list row
    header_ink: str = 'text'            # the palette's colour of a list header's words (the grip in the Player's list has it too)
    plain_queue: bool = False           # the Player's list: one ground and thin faint lines, no stripes
    icons_light: dict = field(default_factory=dict)     # icon key -> its own colour (the others take the words' colour)
    icons_dark: dict = field(default_factory=dict)
    icon_fill: float = 0.0              # 0-1: how strongly those icons are also filled
    logo: tuple[str, str, str] = LOGO   # the app's logo while the skin is in use: ground, bars, dot (light and dark)
    name_font: str = ''                 # the skin's name in the picker (default: ``ui``)
    # draws the window's ground in the picker's small picture: (painter, the page beside the sidebar, palette, 'light' or 'dark')
    decorate: Callable | None = None
    sheet: Callable[[dict, bool], str] | None = None    # (palette, dark) -> rules after the app's own style sheet

    def palette(self, mode: str) -> dict:
        """The skin's colours; the roles it does not set apart take the colour of the role they came from."""
        given = self.dark if mode == 'dark' else self.light
        return {**{role: given[source] for role, source in FOLLOWS.items()}, **given}

    def icon_colours(self, mode: str) -> dict:
        return self.icons_dark if mode == 'dark' else self.icons_light

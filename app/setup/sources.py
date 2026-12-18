"""Where each program is downloaded from (V7.3): the one place to change when a publisher moves a file. No Qt.

Official publishers only, over https, and every file is checked against the SHA-256 checksum its publisher publishes
for that exact version. A "latest" address is first followed one step to the exact version it leads to (the installer's
``pin``), and the checksum is read for that version, so a release published mid-install cannot mix versions.

- yt-dlp and deno: their own GitHub releases (yt-dlp's ``SHA2-256SUMS``; Deno's ``.sha256sum`` per file).
- ffmpeg/ffprobe on Windows: Gyan's "essentials" build (linked from ffmpeg.org) from Gyan's own GitHub releases,
  checked against the SHA-256 GitHub lists for that file (the same value gyan.dev publishes). GitHub is much faster
  than gyan.dev, which also turns some networks away. If GitHub cannot be reached, the same file comes from gyan.dev
  (``mirror``, its ``.sha256``).
- ffmpeg/ffprobe on a Mac with Apple silicon: Martin Riedl's build server. ffmpeg.org's Mac link (evermeet.cx) has
  Intel builds only, and its author does not plan Apple silicon ones. Riedl's programs are signed with his Apple
  Developer ID, and the installer also checks that signature (team ``RIEDL_TEAM``), so a changed file on his server
  would be refused even with a matching checksum. Research and reasons: docs/packaging.md section 3.

Other systems (an Intel Mac, Linux) get no downloads: the setup window says how to install the program by hand.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from core import system

from . import texts

# Install groups: ffmpeg and ffprobe always come together from one publisher.
UNITS = {'ffmpeg': ('ffmpeg', 'ffprobe'), 'yt-dlp': ('yt-dlp',), 'deno': ('deno',)}

# How each program is started to prove it runs: its version option, and how the first line of the answer starts.
VERSION_CHECK = {'ffmpeg': ('-version', r'ffmpeg version '), 'ffprobe': ('-version', r'ffprobe version '),
                 'yt-dlp': ('--version', r'\d{4}\.\d{1,2}\.\d{1,2}'), 'deno': ('--version', r'deno \d')}

# Homebrew's package names, for the by-hand instructions on a Mac without Apple silicon.
HOMEBREW = {'ffmpeg': 'ffmpeg', 'yt-dlp': 'yt-dlp', 'deno': 'deno'}

GITHUB = 'https://github.com/{repo}/releases/latest/download/{file}'
GYAN = 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip'
GYAN_GITHUB = 'https://api.github.com/repos/GyanD/codexffmpeg/releases/latest'      # Gyan's own copies on GitHub
GITHUB_DIGEST = 'github-digest'
RIEDL = 'https://ffmpeg.martin-riedl.de/redirect/latest/macos/arm64/release/{file}'
RIEDL_TEAM = 'KU3N25YGLU'           # Martin Riedl's Apple Developer team (in his programs' signatures)


@dataclass(frozen=True)
class Download:
    url: str                        # https; a "latest" address is pinned to the exact version first
    checksum: str                   # '.sha256' = the pinned address + this ending; else a file in the same folder;
                                    # GITHUB_DIGEST = the SHA-256 GitHub lists for the release file (with ``asset``)
    files: tuple                    # (program, file name inside the zip); '' = the download is the program itself
    team: str = ''                  # Mac: the Apple Developer team that must have signed each program ('' = none)
    asset: str = ''                 # with a GitHub API release address: the release file whose name matches this
    whole: bool = False             # the zip is a program folder: all of it goes into programs/<program>/, and the
                                    # program is the file named in ``files`` at its top (v.8.6.2, yt-dlp on Windows)

    def checksum_url(self, pinned: str) -> str:
        if self.checksum.startswith('.'):
            return pinned + self.checksum
        return pinned.rsplit('/', 1)[0] + '/' + self.checksum


@dataclass(frozen=True)
class Recipe:
    unit: str
    publisher: str                  # shown in the setup window and in messages
    downloads: tuple
    mirror: tuple = ()              # the same build from another official place, used only when the first cannot be
    mirror_publisher: str = ''      # reached (never after a wrong checksum)


def _github(repo: str, file: str) -> str:
    return GITHUB.format(repo=repo, file=file)


WINDOWS = {
    'ffmpeg': Recipe('ffmpeg', "Gyan's GitHub releases", (
        Download(GYAN_GITHUB, GITHUB_DIGEST, (('ffmpeg', 'ffmpeg.exe'), ('ffprobe', 'ffprobe.exe')),
                 asset=r'ffmpeg-[0-9.]+-essentials_build\.zip'),),
        mirror=(Download(GYAN, '.sha256', (('ffmpeg', 'ffmpeg.exe'), ('ffprobe', 'ffprobe.exe'))),),
        mirror_publisher='gyan.dev'),
    'yt-dlp': Recipe('yt-dlp', 'yt-dlp on GitHub', (
        # The folder build, not the one-file yt-dlp.exe: that one unpacks itself on every start (~2.2 s against
        # ~0.65 s measured, v.8.6.2). ``yt-dlp -U`` updates the whole folder.
        Download(_github('yt-dlp/yt-dlp', 'yt-dlp_win.zip'), 'SHA2-256SUMS', (('yt-dlp', 'yt-dlp.exe'),),
                 whole=True),)),
    'deno': Recipe('deno', 'Deno on GitHub', (
        Download(_github('denoland/deno', 'deno-x86_64-pc-windows-msvc.zip'), '.sha256sum', (('deno', 'deno.exe'),)),)),
}

MAC_APPLE_SILICON = {
    'ffmpeg': Recipe('ffmpeg', 'ffmpeg.martin-riedl.de', (
        Download(RIEDL.format(file='ffmpeg.zip'), '.sha256', (('ffmpeg', 'ffmpeg'),), RIEDL_TEAM),
        Download(RIEDL.format(file='ffprobe.zip'), '.sha256', (('ffprobe', 'ffprobe'),), RIEDL_TEAM))),
    'yt-dlp': Recipe('yt-dlp', 'yt-dlp on GitHub', (
        Download(_github('yt-dlp/yt-dlp', 'yt-dlp_macos'), 'SHA2-256SUMS', (('yt-dlp', ''),)),)),
    'deno': Recipe('deno', 'Deno on GitHub', (
        Download(_github('denoland/deno', 'deno-aarch64-apple-darwin.zip'), '.sha256sum', (('deno', 'deno'),)),)),
}


def _recipes() -> dict:
    if system.IS_WINDOWS:
        return WINDOWS          # also on Windows for ARM, which runs these x64 programs
    if system.IS_MAC and os.uname().machine == 'arm64':
        return MAC_APPLE_SILICON
    return {}


def recipe(unit: str) -> Recipe | None:
    """How to install a group on this computer, or None when the app has no download for it here."""
    return _recipes().get(unit)


def shown(publisher: str) -> str:
    """A publisher as the owner reads it, in the language in use (v.8.4.0); a web address stays as it is."""
    return texts.PUBLISHERS.get(publisher, publisher)


def unit_of(program: str) -> str:
    """The install group a program belongs to ('ffprobe' → 'ffmpeg')."""
    return next(unit for unit, names in UNITS.items() if program in names)


def manual(unit: str) -> str:
    """How to install a group by hand, where the app has no download for it."""
    if system.IS_MAC:
        return texts.MANUAL_MAC.format(package=HOMEBREW[unit])
    return texts.MANUAL_OTHER

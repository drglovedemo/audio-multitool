"""Which published version is newer than this one (V7.45). No Qt and no internet here: ``newest`` reads the release
list GitHub's API gives (``RELEASES_API``), the rest is version arithmetic and the rule for how often to look.

Releases are tagged ``V<version>`` (``V7.35``) and carry ``Audio-Multitool-<version>-windows.zip`` and
``Audio-Multitool-<version>-mac.zip`` with the SHA-256 GitHub computed for each (its ``digest``). Releases up to
v.8.8.0 were pre-releases, later ones are stable: both count, drafts never do. (GitHub's ``/releases/latest`` skips
pre-releases, so the list is read instead.)
"""
from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass

REPOSITORY = 'drglovedemo/audio-multitool'
RELEASES_API = f'https://api.github.com/repos/{REPOSITORY}/releases?per_page=30'
RELEASES_PAGE = f'https://github.com/{REPOSITORY}/releases'
DOWNLOADS = f'https://github.com/{REPOSITORY}/releases/download/'      # every real download address starts so
DAY_S = 24 * 3600
AT_START, NEVER = 'start', 'never'      # how often the app looks by itself ('update_every', v.8.34.0)
EVERY = {AT_START: 0, 'day': DAY_S, 'week': 7 * DAY_S, 'month': 30 * DAY_S, NEVER: None}     # -> seconds (None: not at all)
USUAL_EVERY = 'day'
GET_READY, TELL = THEN = ('ready', 'tell')      # what it does when there is one ('update_then')
_VERSION = re.compile(r'[Vv]?(\d{1,4})(?:\.(\d{1,2}))?')            # the old scheme: 7.05, 7.1, 7.75
_SEMVER = re.compile(r'[Vv]?(\d{1,4})\.(\d{1,3})\.(\d{1,3})')        # from 8.0.0 on: MAJOR.MINOR.PATCH
_DIGEST = re.compile(r'sha256:([0-9a-fA-F]{64})')


def version_key(text: str) -> tuple[int, int, int] | None:
    """Versions up to 7.75 counted in hundredths: 7.05 → (7, 5, 0), 7.1 → (7, 10, 0), 7.4 → (7, 40, 0), so 7.4 is newer
    than 7.35. From 8.0.0 on they are semver, always three numbers: 8.0.0 → (8, 0, 0), 8.10.2 → (8, 10, 2). The two
    never share a first number, so they compare correctly across the switch. ``V`` in front is allowed (tags).
    Anything else → None. (V7.75 was the bridge: older copies can't read three numbers and update to it first.)"""
    text = str(text).strip()
    found = _SEMVER.fullmatch(text)
    if found:
        return int(found.group(1)), int(found.group(2)), int(found.group(3))
    found = _VERSION.fullmatch(text)
    if not found:
        return None
    hundredths = found.group(2) or '0'
    return int(found.group(1)), int((hundredths + '0')[:2]), 0


def newer(candidate: str, current: str) -> bool:
    new, old = version_key(candidate), version_key(current)
    return new is not None and old is not None and new > old


def this_system() -> str | None:
    """Which download fits this computer: 'windows' (the build is 64-bit Intel/AMD; Windows on Arm runs it too),
    'mac' (Apple silicon only), or None (an Intel Mac, Linux: no ready-made app)."""
    if sys.platform == 'win32':
        return 'windows'
    if sys.platform == 'darwin' and os.uname().machine == 'arm64':
        return 'mac'
    return None


def asset_name(version: str, system: str) -> str:
    return f'Audio-Multitool-{version}-{system}.zip'


@dataclass(frozen=True)
class Release:
    version: str            # as in the tag, without the V: '7.45'
    tag: str
    notes: str              # the release's text (Markdown: the CHANGELOG entry)
    file: str               # the download's name
    url: str                # where to download it
    size: int
    sha256: str             # what GitHub lists for the file ('' when it lists nothing: then it is never offered)
    page: str               # the release's page on GitHub


def _sha256(asset: dict) -> str:
    found = _DIGEST.fullmatch(str(asset.get('digest') or ''))
    return found.group(1).lower() if found else ''


def parse(listing: str, system: str) -> list[Release]:
    """Every usable release in the list (drafts, tags that are not a version, releases without this computer's
    download or without its checksum left out), newest first. Raises ValueError when the text is not a release list."""
    data = json.loads(listing)
    if not isinstance(data, list):
        raise ValueError('not a list of releases')
    found = []
    for release in data:
        if not isinstance(release, dict) or release.get('draft'):
            continue
        tag = str(release.get('tag_name') or '')
        if version_key(tag) is None:
            continue
        version = tag.lstrip('Vv')
        wanted = asset_name(version, system)
        assets = [a for a in release.get('assets') or [] if isinstance(a, dict) and a.get('name') == wanted]
        if len(assets) != 1 or not _sha256(assets[0]):
            continue
        asset = assets[0]
        size = asset.get('size')
        found.append(Release(version=version, tag=tag, notes=str(release.get('body') or ''), file=wanted,
                             url=str(asset.get('browser_download_url') or ''),
                             size=size if isinstance(size, int) else 0, sha256=_sha256(asset),
                             page=str(release.get('html_url') or RELEASES_PAGE)))
    found.sort(key=lambda r: version_key(r.version), reverse=True)
    return found


def newest(listing: str, current: str, system: str | None) -> Release | None:
    """The newest release with a download for this computer, if it is newer than ``current``; else None."""
    if system is None:
        return None
    usable = parse(listing, system)
    return usable[0] if usable and newer(usable[0].version, current) else None


def due(last_check, now: float, every: float = DAY_S) -> bool:
    """Whether the quiet check should run: never checked, ``every`` seconds have passed, or the clock was turned back
    (a last check "in the future" would otherwise stop the checks until that day)."""
    if not isinstance(last_check, (int, float)) or isinstance(last_check, bool) or last_check <= 0:
        return True
    return now - last_check >= every or last_check > now + 300

"""Shared base for every Audio Multitool tool.

Tools import only from ``core`` (never from each other). Modules here that have
no Qt imports (errors, settings, proc, safety, media, encode, tags) can also be
used from the command line and from tests without a window.
"""

__version__ = "8.10.0"   # semver from 8.0.0 (MAJOR.MINOR.PATCH); see CHANGELOG.md for how the number goes up


def shown_version(version: str = __version__) -> str:
    """How a version is shown to the owner: semver as ``v.8.0.0``; the old style (7.75 and earlier) as it was."""
    return f'v.{version}' if version.count('.') == 2 else version

"""Shared base for every Audio Multitool tool.

Tools import only from ``core`` (never from each other). Modules here that have
no Qt imports (errors, settings, proc, safety, media, encode, tags) can also be
used from the command line and from tests without a window.
"""

__version__ = "7.35"   # see CHANGELOG.md for how the number goes up

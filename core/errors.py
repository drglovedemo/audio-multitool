"""Exception types shared by all tools. Messages are written for the user to read."""


class MultitoolError(Exception):
    """Base class: anything the app can explain to the user."""


class Cancelled(MultitoolError):
    """The user cancelled the job."""

    def __init__(self, message='Cancelled'):
        super().__init__(message)


class ToolMissing(MultitoolError):
    """ffmpeg, ffprobe or yt-dlp could not be found."""


class ProcessFailed(MultitoolError):
    """An external program exited with an error."""


class UnsafePath(MultitoolError):
    """A write was attempted outside the output folder, or on a file the tool does not own."""


class MediaError(MultitoolError):
    """A file could not be read as audio."""


class TagError(MultitoolError):
    """Tags could not be read or written."""


class ConversionError(MultitoolError):
    """FFmpeg could not produce the requested output."""

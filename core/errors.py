"""Exception types shared by all tools. Messages are written for the user to read."""
from __future__ import annotations

import errno
import os
from pathlib import PurePath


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


class FileProblem(MultitoolError):
    """An expected problem with a file or drive (disk full, access denied, file in use…)."""


# Plain-language text per kind of problem; {name} is the file it happened to.
_DISK_FULL = 'The drive is full, so “{name}” could not be written. Free up some space and try again.'
_ACCESS = ('The app was not allowed to open “{name}”. Check that the file or folder is not protected, '
           'or choose another output folder in Settings.')
_IN_USE = '“{name}” is open in another program. Close it there and try again.'
_TOO_LONG = ('The name or folder path of “{name}” is too long. Use a shorter file name or an output folder '
             'closer to the top of the drive.')
_READ_ONLY = 'The drive is read-only, so “{name}” could not be written. Choose another output folder in Settings.'

# Windows error codes (OSError.winerror). Checked first: Windows also sets an errno, but a less exact one
# (a file in use shows up as "permission denied").
_WINDOWS = {112: _DISK_FULL, 39: _DISK_FULL, 5: _ACCESS, 32: _IN_USE, 33: _IN_USE, 206: _TOO_LONG,
            19: _READ_ONLY}
# errno values (macOS, Linux; Windows sets them too). Some names don't exist everywhere.
_ERRNO = {code: text for name, text in (('ENOSPC', _DISK_FULL), ('EDQUOT', _DISK_FULL), ('EACCES', _ACCESS),
                                         ('EPERM', _ACCESS), ('EBUSY', _IN_USE), ('ETXTBSY', _IN_USE),
                                         ('ENAMETOOLONG', _TOO_LONG), ('EROFS', _READ_ONLY))
          if (code := getattr(errno, name, None)) is not None}


def _file_name(error: OSError) -> str:
    raw = error.filename if error.filename is not None else error.filename2
    if raw is None or isinstance(raw, int):
        return 'a file'
    path = PurePath(os.fsdecode(raw))
    # A file inside the app's own temporary folder has a meaningless name: name the folder it is in.
    for parent in path.parents:
        if parent.name.startswith('.multitool-'):
            return f'a temporary file in {parent.parent.name or parent.parent}'
    return path.name or str(path)


def file_problem(error: OSError) -> FileProblem | None:
    """The plain-language FileProblem for an expected disk or permission error, else None (a bug)."""
    text = _WINDOWS.get(getattr(error, 'winerror', None)) or _ERRNO.get(error.errno)
    if text is None:
        return None
    problem = FileProblem(text.format(name=_file_name(error)))
    problem.__cause__ = error
    return problem


def explain(error: BaseException) -> MultitoolError | None:
    """``error`` itself if it is a MultitoolError, its FileProblem if it is an expected OSError, else None."""
    if isinstance(error, MultitoolError):
        return error
    if isinstance(error, OSError):
        return file_problem(error)
    return None

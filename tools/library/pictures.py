"""A picture that was copied or dragged, as the bytes of a cover (v.8.10.0): from a web page, a picture program or a file."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QMimeData
from PySide6.QtGui import QImage, QPixmap

SUFFIXES = ('.jpg', '.jpeg', '.png', '.webp', '.bmp', '.gif')       # as in the file window (core.texts.IMAGES_FILTER)
PHOTO_SIDE = 1400           # px: a copied picture larger than this becomes a JPEG (as a PNG it would be many MB)


def file_in(mime: QMimeData) -> Path | None:
    """The one picture file copied or dragged, if that is what it is."""
    files = [Path(url.toLocalFile()) for url in mime.urls() if url.isLocalFile()]
    return files[0] if len(files) == 1 and files[0].suffix.lower() in SUFFIXES else None


def has_picture(mime: QMimeData) -> bool:
    return file_in(mime) is not None or not any(url.isLocalFile() for url in mime.urls()) and mime.hasImage()


def picture_in(mime: QMimeData) -> bytes | None:
    """The picture's bytes, None without one. A file is read as it is (``OSError`` if it cannot be); a copied JPEG or PNG
    is kept as it was, any other picture is written as a PNG, or as a JPEG when it is large."""
    if not has_picture(mime):
        return None
    if (path := file_in(mime)) is not None:
        return path.read_bytes()
    for kind, start in (('image/jpeg', b'\xff\xd8\xff'), ('image/png', b'\x89PNG\r\n')):
        data = mime.data(kind).data() if mime.hasFormat(kind) else b''
        if data.startswith(start) and not QImage.fromData(data).isNull():
            return bytes(data)
    image = mime.imageData()
    if isinstance(image, QPixmap):
        image = image.toImage()
    if not isinstance(image, QImage) or image.isNull():
        return None
    photo = max(image.width(), image.height()) > PHOTO_SIDE and not image.hasAlphaChannel()
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    written = image.save(buffer, 'JPEG', 95) if photo else image.save(buffer, 'PNG')
    return bytes(buffer.data().data()) if written else None

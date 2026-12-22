"""What a page with a list says around adding files (v.8.10.0): why nothing came, and which files were left out. The line
after a normal adding is ``core.bus.intake_note``. Used by Library & Tags, Convert and BPM & Key."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox

from . import jobs, texts

MOST_LISTED = 40            # more would make the window taller than the screen


def not_added(job) -> str:
    """Why the adding ``job`` brought nothing: cancelled, or failed with its reason."""
    if job is None or job.state == jobs.CANCELLED:
        return texts.INTAKE_CANCELLED
    return texts.INTAKE_FAILED.format(reason=job.error or texts.INTAKE_UNKNOWN)


def skipped_text(skipped: list[str]) -> str:
    more = len(skipped) - MOST_LISTED
    listing = '\n'.join(skipped[:MOST_LISTED]) + (texts.INTAKE_MORE.format(count=more) if more > 0 else '')
    return texts.INTAKE_SKIPPED.format(count=len(skipped), listing=listing)


def show_skipped(page, skipped: list[str]) -> QMessageBox | None:
    """A box naming the files that were left out. It does not wait: the page's work goes on behind it."""
    if not skipped:
        return None
    box = QMessageBox(QMessageBox.Icon.Information, texts.INTAKE_SKIPPED_TITLE, skipped_text(skipped),
                      QMessageBox.StandardButton.Ok, page)
    box.setTextFormat(Qt.TextFormat.PlainText)          # a file name is shown as it is, never as markup
    box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    box.open()
    return box

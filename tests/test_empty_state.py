"""The words of an empty list stay readable in a low one (Activity open in a small window; VIS-22)."""
import pytest
from PySide6.QtWidgets import QTableWidget

from core.widgets import EmptyState


@pytest.mark.gui
def test_a_low_list_leaves_the_icon_out_and_keeps_the_words(qtbot):
    table = QTableWidget(0, 1)
    qtbot.addWidget(table)
    hint = EmptyState(table, 'Paste a link', 'downloader')
    table.resize(400, 300)
    table.show()
    qtbot.waitUntil(lambda: hint.height() > 100, timeout=2000)
    assert hint.with_icon and hint.contentsRect().height() < hint.height()
    table.resize(400, table.height() - table.viewport().height() + 40)
    qtbot.waitUntil(lambda: hint.height() <= 40, timeout=2000)
    assert not hint.with_icon and hint.contentsRect().height() == hint.height()

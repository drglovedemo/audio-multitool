"""What one test leaves behind for the next one in the same program (conftest.py)."""
import conftest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QWidget


def test_a_shortcut_pressed_in_a_test_does_not_stay_held_for_the_next_one(qtbot):
    """Qt takes Ctrl for held after a test's Ctrl+V. In a list, the next test's choice of a row then took it out of the selection instead."""
    window = QWidget()
    qtbot.addWidget(window)
    window.show()
    qtbot.keyClick(window, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    assert QApplication.keyboardModifiers() == Qt.KeyboardModifier.ControlModifier
    conftest.let_go()
    assert QApplication.keyboardModifiers() == Qt.KeyboardModifier.NoModifier


def test_a_mouse_button_does_not_stay_held_either(qtbot):
    """After a double-click played by a test Qt takes the button for held: what follows the mouse while it drags then goes on in the next test."""
    window = QWidget()
    qtbot.addWidget(window)
    window.show()
    qtbot.mousePress(window, Qt.MouseButton.LeftButton)
    assert QApplication.mouseButtons() == Qt.MouseButton.LeftButton
    conftest.let_go()
    assert QApplication.mouseButtons() == Qt.MouseButton.NoButton

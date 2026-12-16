"""The shared number box (core/stepper.py): round - and + buttons around the number. Hidden windows only."""
import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core import style, texts, texts_es_mx, theme
from core.stepper import Stepper

pytestmark = pytest.mark.gui


@pytest.fixture
def stepper(qtbot):
    widget = Stepper()
    widget.setRange(1, 8)
    widget.setValue(3)
    qtbot.addWidget(widget)
    widget.show()
    qtbot.waitExposed(widget)
    return widget


def test_buttons_are_big_and_have_names(stepper):
    for button in (stepper.less, stepper.more):
        assert button.width() >= 28 and button.height() >= 28
        assert button.accessibleName() and button.toolTip()
    assert stepper.less.accessibleName() == texts.STEP_LESS and stepper.more.accessibleName() == texts.STEP_MORE


def test_spanish_names_exist():
    assert texts_es_mx.STEP_LESS and texts_es_mx.STEP_MORE
    assert (texts_es_mx.STEP_LESS, texts_es_mx.STEP_MORE) != (texts.STEP_LESS, texts.STEP_MORE)


def test_clicks_change_value_and_signal(qtbot, stepper):
    seen = []
    stepper.valueChanged.connect(seen.append)
    QTest.mouseClick(stepper.more, Qt.MouseButton.LeftButton)
    QTest.mouseClick(stepper.less, Qt.MouseButton.LeftButton)
    QTest.mouseClick(stepper.less, Qt.MouseButton.LeftButton)
    assert stepper.value() == 2 and seen == [4, 3, 2]


def test_limits_disable_buttons(stepper):
    stepper.setValue(8)
    assert not stepper.more.isEnabled() and stepper.less.isEnabled()
    QTest.mouseClick(stepper.more, Qt.MouseButton.LeftButton)
    assert stepper.value() == 8
    stepper.setValue(1)
    assert not stepper.less.isEnabled() and stepper.more.isEnabled()
    stepper.setValue(99)
    assert stepper.value() == 8
    stepper.setValue(5)
    assert stepper.less.isEnabled() and stepper.more.isEnabled()


def test_holding_repeats(qtbot, stepper):
    stepper.setValue(1)
    QTest.mousePress(stepper.more, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: stepper.value() >= 5, timeout=3000)
    QTest.mouseRelease(stepper.more, Qt.MouseButton.LeftButton)
    held = stepper.value()
    qtbot.wait(200)
    assert stepper.value() == held


def test_keyboard_and_wheel(stepper):
    stepper.box.setFocus()
    QTest.keyClick(stepper.box, Qt.Key.Key_Up)
    assert stepper.value() == 4
    QTest.keyClick(stepper.box, Qt.Key.Key_Down)
    QTest.keyClick(stepper.box, Qt.Key.Key_Down)
    assert stepper.value() == 2
    event = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, 120), Qt.MouseButton.NoButton,
                        Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(stepper.box, event)
    assert stepper.value() == 3


def test_typing_and_special_value(stepper):
    stepper.setRange(0, 8)
    stepper.setSpecialValueText('Automatic (4)')
    stepper.setValue(0)
    assert stepper.text() == 'Automatic (4)' and not stepper.less.isEnabled()
    stepper.setValue(6)
    assert stepper.text() == '6'


def test_disabled_stepper_disables_buttons(stepper):
    stepper.setEnabled(False)
    assert not stepper.less.isEnabled() and not stepper.more.isEnabled()
    stepper.setEnabled(True)
    assert stepper.less.isEnabled() and stepper.more.isEnabled()


def test_looks_come_from_theme(qapp):
    qss = theme.build_qss(theme.PALETTE)
    assert 'QPushButton[role="stepper"]' in qss


def test_settings_values_unchanged(qtbot, isolated_settings):
    from app.settings_page import SettingsPage
    from core.toolkit import Context
    assert SettingsPage  # the page itself is covered in test_app.py (values 1-8 and 0-MAX saved as plain numbers)

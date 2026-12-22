def test_die(qtbot):
    from PySide6.QtCore import qFatal
    qFatal("deliberate")

"""Deterministic widget events, independent of a CI machine's physical mouse."""
from PySide6.QtCore import QEvent,QPointF,Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication


def move_mouse(widget,point):
    event=QMouseEvent(QEvent.Type.MouseMove,QPointF(point),QPointF(widget.mapToGlobal(point)),Qt.MouseButton.NoButton,Qt.MouseButton.NoButton,Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(widget,event)

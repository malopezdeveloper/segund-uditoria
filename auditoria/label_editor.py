"""Selector temporal sobre una fila: elección de catálogo o texto libre."""
from PySide6.QtCore import QEvent, Signal, Qt
from PySide6.QtWidgets import QFrame, QComboBox, QLabel, QVBoxLayout
from .license_labels import LABEL_GROUPS, MAX_LABEL_LENGTH, normalize_label

RESET_TEXT = 'REGISTRO (restablecer)'


class LicenseLabelEditor(QFrame):
    applied = Signal(str)
    cancelled = Signal()
    pointer_left = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName('licenseLabelEditor')
        self.setStyleSheet('''
            QFrame#licenseLabelEditor {background:#192b40;border:1px solid #56dfd5;border-radius:8px;}
            QLabel {color:#b9d1e4;font-size:12px;border:0;}
            QComboBox {background:#0b1524;color:#ffffff;border:1px solid #4f7899;
                       padding:6px;font-size:16px;min-height:26px;}
            QComboBox QAbstractItemView {background:#14263a;color:white;
                       selection-background-color:#315b78;font-size:15px;}
            QLineEdit {background:#0b1524;color:white;border:0;}
        ''')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 7, 10, 9)
        layout.setSpacing(4)
        layout.addWidget(QLabel('Etiqueta manual del auditor · Enter aplica · Esc cancela', self))
        self.combo = QComboBox(self)
        self.combo.setEditable(True)
        self.combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.combo.setCompleter(None)
        self.combo.setMaxVisibleItems(12)
        self.combo.setAccessibleName('Tipo de licencia: etiqueta manual')
        self.combo.lineEdit().setMaxLength(MAX_LABEL_LENGTH)
        self.combo.lineEdit().setPlaceholderText('Elige una opción o escribe un texto libre')
        self.combo.addItem(RESET_TEXT)
        for group, labels in LABEL_GROUPS:
            index = self.combo.count()
            self.combo.addItem('— ' + group + ' —')
            self.combo.model().item(index).setEnabled(False)
            for label in labels:
                self.combo.addItem(label)
        self.combo.activated.connect(self.commit_text)
        self.combo.lineEdit().returnPressed.connect(self.commit_text)
        self.combo.view().installEventFilter(self)
        self.combo.view().viewport().installEventFilter(self)
        self.combo.installEventFilter(self)
        self.combo.lineEdit().installEventFilter(self)
        layout.addWidget(self.combo)
        self.hide()

    def open_for(self, rect, current):
        width = min(560, self.parentWidget().width() - 24)
        height = 88
        x = max(12, min(round(rect.x()), self.parentWidget().width() - width - 12))
        y = max(12, min(round(rect.y()), self.parentWidget().height() - height - 12))
        self.setGeometry(x, y, width, height)
        self.combo.setEditText(current or 'REGISTRO')
        # Don't steal keyboard focus solely because the mouse crossed the key.
        self.show()
        self.raise_()

    def commit_text(self, *args):
        if not self.isVisible():
            return
        value = normalize_label(self.combo.currentText())
        if value == RESET_TEXT or value.casefold() == 'registro':
            value = ''
        self.combo.hidePopup()
        self.hide()
        self.applied.emit(value)

    def cancel(self):
        if not self.isVisible():
            return
        self.combo.hidePopup()
        self.hide()
        self.cancelled.emit()

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape:
            self.cancel()
            return True
        return super().eventFilter(watched, event)

    def leaveEvent(self, event):
        self.pointer_left.emit()
        super().leaveEvent(event)

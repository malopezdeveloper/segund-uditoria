"""Configuración manual de cantidades; Cancelar no altera las pruebas existentes."""
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QGridLayout, QLabel, QSpinBox,
                               QDialogButtonBox, QPushButton)
from .ports import PORT_TYPES, MAX_PER_TYPE


class PortsDialog(QDialog):
    def __init__(self, checklist, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Puertos del equipo')
        self.setMinimumWidth(520)
        self.reset_requested = False
        self.setStyleSheet('''
            QDialog {background:#111e30;color:#f6f9fc;}
            QLabel {color:#f6f9fc;font-size:15px;}
            QSpinBox {font-size:16px;min-height:28px;min-width:65px;}
            QPushButton {font-size:15px;padding:7px;}
        ''')
        layout = QVBoxLayout(self)
        note = QLabel('Indica la cantidad física de cada conector. 0 = no incluir.\n'
                      'Después prueba cada puerto y marca su casilla.\n'
                      'USB-C y USB-C/Thunderbolt son alternativas: no cuentes dos veces el mismo conector.', self)
        note.setWordWrap(True)
        layout.addWidget(note)
        grid = QGridLayout()
        self.inputs = {}
        split = (len(PORT_TYPES) + 1) // 2
        for i, kind in enumerate(PORT_TYPES):
            column = 0 if i < split else 2
            row = i if i < split else i - split
            spin = QSpinBox(self)
            spin.setRange(0, MAX_PER_TYPE)
            spin.setValue(checklist.counts[kind])
            spin.setAccessibleName(f'Cantidad de {kind}')
            grid.addWidget(QLabel(kind, self), row, column)
            grid.addWidget(spin, row, column + 1)
            self.inputs[kind] = spin
        grid.setHorizontalSpacing(18)
        layout.addLayout(grid)
        reset = QPushButton('Desmarcar todas las pruebas al aplicar', self)
        reset.setCheckable(True)
        reset.toggled.connect(self._set_reset)
        layout.addWidget(reset)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                       QDialogButtonBox.StandardButton.Cancel, self)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText('Aplicar')
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText('Cancelar')
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

    def _set_reset(self, checked):
        self.reset_requested = checked

    @property
    def counts(self):
        return {kind: widget.value() for kind, widget in self.inputs.items()}

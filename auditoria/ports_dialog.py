"""Catálogo filtrable con iconos y cantidades. Cancelar no altera el estado."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QLabel, QSpinBox, QDialogButtonBox,
    QPushButton, QCheckBox, QLineEdit, QTableWidget, QTableWidgetItem, QHeaderView, QInputDialog)
from .ports import PORT_TYPES, PORT_LABELS, MAX_PER_TYPE, clean_port_name
from .port_icons import port_icon


class PortsDialog(QDialog):
    def __init__(self, checklist, parent=None, catalog_mode=False):
        super().__init__(parent)
        self.setWindowTitle('Puertos del equipo');self.resize(700,600)
        self.setMinimumSize(520,440)
        self.reset_requested = False
        self.custom_types = list(checklist.custom_types)
        self.inputs = {}
        self.setStyleSheet('''QDialog {background:#111e30;color:#f6f9fc;}
          QLabel {color:#f6f9fc;font-size:14px;} QLineEdit,QSpinBox {font-size:15px;min-height:26px;}
          QTableWidget {background:#132438;color:#f6f9fc;font-size:15px;}
          QPushButton {font-size:14px;padding:6px;}''')
        layout = QVBoxLayout(self)
        note = 'Revisa la propuesta de controladores. 0 elimina el puerto; aumenta la cantidad para añadirlo.\n'
        note += 'Los checks empiezan activados; revísalos y desmarca los que corresponda. No dupliques USB-C/Thunderbolt.'
        if checklist.proposal:
            sources = checklist.proposal.get('sources', [])
            note += '\nFuentes: ' + ('; '.join(sources) if sources else 'sin datos suficientes; configura manualmente')
        self.note = QLabel(note,self);self.note.setTextFormat(Qt.TextFormat.PlainText);self.note.setWordWrap(True);layout.addWidget(self.note)
        self.search = QLineEdit(self);self.search.setPlaceholderText('Buscar puerto: USB, HDMI, red, audio…')
        self.search.textChanged.connect(self.filter_rows);layout.addWidget(self.search)
        self.table = QTableWidget(0,2,self);self.table.setHorizontalHeaderLabels(['Tipo de conector','Cantidad'])
        self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().hide();layout.addWidget(self.table)
        for kind in checklist.available_types:
            self.add_row(kind,checklist.counts.get(kind,0))
        custom = QPushButton('Añadir otro tipo de conector…',self)
        custom.clicked.connect(self.add_custom);layout.addWidget(custom)
        reset = QPushButton('Desmarcar todos los checks al aplicar',self);reset.setCheckable(True)
        reset.toggled.connect(self._set_reset);layout.addWidget(reset)
        reset.setVisible(not catalog_mode)
        self.save_profile=QCheckBox('Guardar cantidades como perfil de este modelo/SKU en el USB',self)
        layout.addWidget(self.save_profile)
        self.save_profile.setVisible(not catalog_mode)
        self.variant=QLineEdit(self);self.variant.setMaxLength(120);self.variant.setPlaceholderText("Variante / formato (por ejemplo Micro, SFF, Tower o Flex IO)")
        self.variant.setVisible(catalog_mode);layout.addWidget(self.variant)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel,self)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText('Guardar modelo' if catalog_mode else 'Aplicar')
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText('Cancelar')
        self.buttons.accepted.connect(self.accept);self.buttons.rejected.connect(self.reject);layout.addWidget(self.buttons)

    def add_row(self,kind,count=0):
        row=self.table.rowCount();self.table.insertRow(row)
        item=QTableWidgetItem(port_icon(kind),PORT_LABELS.get(kind,kind))
        item.setFlags(Qt.ItemFlag.ItemIsEnabled|Qt.ItemFlag.ItemIsSelectable)
        self.table.setItem(row,0,item)
        spin=QSpinBox(self.table);spin.setRange(0,MAX_PER_TYPE);spin.setValue(count)
        spin.setAccessibleName('Cantidad de '+kind)
        self.table.setCellWidget(row,1,spin);self.inputs[kind]=spin
        self.table.setRowHeight(row,34)

    def filter_rows(self,text):
        needle=text.casefold().strip()
        for row in range(self.table.rowCount()):
            self.table.setRowHidden(row,needle not in self.table.item(row,0).text().casefold())

    def add_custom(self):
        name,ok=QInputDialog.getText(self,'Otro conector','Nombre del puerto:')
        if not ok: return
        self.add_custom_name(name)

    def add_custom_name(self,name):
        name=clean_port_name(name)
        if not name: return
        existing=next((k for k in self.inputs if k.casefold()==name.casefold()),None)
        if existing:
            self.inputs[existing].setValue(min(MAX_PER_TYPE,self.inputs[existing].value()+1))
        else:
            self.custom_types.append(name);self.add_row(name,1)
        self.search.clear()
        self.table.scrollToBottom()

    def _set_reset(self,checked): self.reset_requested=checked

    @property
    def counts(self): return {kind:widget.value() for kind,widget in self.inputs.items()}

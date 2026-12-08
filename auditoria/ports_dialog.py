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
        note += 'Los checks empiezan pendientes; se marcan mediante prueba o confirmación manual. No dupliques USB-C/Thunderbolt.'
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


class ModelsDialog(QDialog):
    """All manufacturer templates and local corrections share one editable list."""
    def __init__(self,catalog,parent=None):
        super().__init__(parent);self.catalog=catalog;self.setWindowTitle('Modelos registrados y versiones');self.resize(940,650)
        layout=QVBoxLayout(self);search=QLineEdit(self);search.setPlaceholderText('Buscar marca, modelo o versión…');layout.addWidget(search)
        self.table=QTableWidget(0,4,self);self.table.setHorizontalHeaderLabels(['Marca','Modelo','Versión / formato','Puertos'])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows);self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers);self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch);layout.addWidget(self.table)
        for caption,copy in [('Editar seleccionado',False),('Crear otra versión del seleccionado',True)]:
            button=QPushButton(caption,self);button.clicked.connect(lambda checked=False,new=copy:self.edit_selected(new));layout.addWidget(button)
        close=QPushButton('Cerrar',self);close.clicked.connect(self.accept);layout.addWidget(close)
        search.textChanged.connect(self.filter);self.table.cellDoubleClicked.connect(lambda *_:self.edit_selected(False));self.reload()

    def reload(self):
        from .model_catalog import template_summary
        self.entries=self.catalog.entries();self.table.setRowCount(len(self.entries))
        for row,entry in enumerate(self.entries):
            for col,text in enumerate((entry['manufacturer'],entry['models'][0],entry.get('variant') or entry['category'],template_summary(entry))):self.table.setItem(row,col,QTableWidgetItem(text))

    def filter(self,text):
        for row in range(self.table.rowCount()):self.table.setRowHidden(row,text.casefold() not in ' '.join(self.table.item(row,c).text() for c in range(4)).casefold())

    def edit_selected(self,new=False):
        from .ports import PortChecklist
        from .model_catalog import machine_identity
        from PySide6.QtWidgets import QMessageBox
        row=self.table.currentRow()
        if row<0:return
        entry=self.entries[row];checklist=PortChecklist();checklist.configure(entry['counts'],custom_types=entry.get('custom_types',[]))
        dialog=PortsDialog(checklist,self,catalog_mode=True);dialog.note.setText('Editar cantidades físicas. Los resultados de prueba de las unidades no se guardan en el modelo.')
        dialog.variant.setText('' if new else entry.get('variant',''))
        if dialog.exec()!=QDialog.DialogCode.Accepted:return
        try:
            if new:
                variant=dialog.variant.text().strip()
                if not variant or any(e['manufacturer']==entry['manufacturer'] and e['models']==entry['models'] and e.get('variant','').casefold()==variant.casefold() for e in self.entries):raise ValueError('Escribe una versión nueva con un nombre distinto.')
                identity=machine_identity(entry['manufacturer'],entry['models'][0],entry.get('sku',''),entry['category'])
                saved=self.catalog.save(identity,dialog.counts,dialog.custom_types,variant)
                # Preserve all model aliases, especially Lenovo SMBIOS product-version aliases.
                self.catalog.edit({**saved,'models':entry['models']},dialog.counts,dialog.custom_types,variant)
            else:self.catalog.edit(entry,dialog.counts,dialog.custom_types,dialog.variant.text())
            self.reload()
        except (OSError,ValueError) as exc:QMessageBox.warning(self,'No se pudo guardar',str(exc))

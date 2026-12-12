"""Vista fotográfica: texto vectorial en negrita sin cortes ni ajuste de línea."""
from __future__ import annotations
from dataclasses import dataclass, replace
from datetime import datetime
from PySide6.QtCore import Qt, QRectF, QTimer, QSize, QPointF
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen, QKeyEvent, QLinearGradient, QPainterPath, QCursor
from PySide6.QtWidgets import QWidget, QDialog, QMessageBox, QMenu, QInputDialog
from .model import Row, Section
from .layout_cache import LayoutCache
from .collector import Collector, TITLES, BatteryProbe
from .power_status import read_power_status,live_section,ChargerCheck
from .label_editor import LicenseLabelEditor
from .license_labels import label_caption, normalize_label
from .ports import PortChecklist
from .model_catalog import ModelCatalog,machine_identity,template_summary
from .ports_dialog import PortsDialog,ModelsDialog
from .port_icons import paint_port_icon
from .presentation import present_rows
from .system_actions import InternetProbe, shutdown_windows,ActivationProbe,apply_activation
from .manual_tests import ManualTests, MODES
from .optional_hardware import PresenceProbe,resolve as resolve_optional
from .audit_context import window_context
from .snapshots import save_snapshot
from .port_profiles import ProfileStore,identity,with_model_hints
from .device_types import DEVICE_TYPES, paint_device, device_icon
import re
import logging
from .diagnostics import error_details

from .presentation_view import AuditPresentation,BG,CARD,BORDER,INK,MUTED,CYAN,TONES,font,Block,draw_icon


class AuditWindow(AuditPresentation,QWidget):
    def __init__(self, demo=None, snapshot_directory=None, profile_store=None, session_log=None):
        super().__init__()
        self.setWindowTitle('Características del equipo')
        self.setMinimumSize(640, 480)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.snapshot_time = datetime.now().strftime('%d/%m/%Y · %H:%M:%S')
        self.demo = demo is not None
        self.model_catalog=ModelCatalog();self.model_entry=None;self.model_catalog_enabled=not self.demo
        self.model_catalog_checked=None;self.model_dialog=None;self.model_catalog_error=False
        self.data = demo or {key: Section(key, title, [Row(title, 'Consultando…', 'info')], 'loading')
                             for key, title in TITLES.items()}
        self.last_font_size = 0
        self.last_blocks = []
        self.session_log=session_log
        self._ports_result_current=False
        self.manual_tests=ManualTests(self,session_log)
        self.manual_tests.context_provider=lambda:window_context(self)
        self.manual_tests.failed.connect(lambda message: QMessageBox.warning(self,'Pruebas de hardware',message))
        self.manual_tests.changed.connect(self.sync_test_state)
        self.manual_tests.ports_evaluated.connect(self.apply_port_verdict)
        self.manual_tests.ports_inventory_changed.connect(self.adopt_port_inventory)
        self.manual_tests.ports_changed.connect(self.apply_port_verification)
        self.port_monitor=ManualTests(self,session_log)
        self.port_monitor.context_provider=lambda:window_context(self)
        self.port_monitor.ports_changed.connect(self.apply_port_verification)
        self.port_monitor.failed.connect(self.port_monitor_failed)
        self.port_watch_timer=QTimer(self);self.port_watch_timer.setInterval(1800)
        self.port_watch_timer.timeout.connect(self.sync_port_monitor);self.port_watch_timer.start()
        self.port_watch_token=None;self.port_watch_failed=False
        self.manual_tests.evaluated.connect(lambda mode,result:self.return_from_test())
        self.close_after_report=False
        self.reporter=ManualTests(self,session_log)
        self.reporter.context_provider=lambda:window_context(self)
        self.reporter.report_directory=snapshot_directory
        self.reporter.failed.connect(lambda message: QMessageBox.warning(self,'Informe completo',message))
        self.reporter.changed.connect(self.sync_test_state)
        self.test_rects=[]
        self.activation_rect=QRectF()
        self.photo_mode = False
        self.snapshot_directory = snapshot_directory
        self.last_snapshot = None
        self.snapshot_timer = QTimer(self)
        self.snapshot_timer.setSingleShot(True)
        self.snapshot_timer.setInterval(180)
        self.snapshot_timer.timeout.connect(self.capture_photo)
        self.layout_cache=LayoutCache()
        self.font_steps = {}
        self.active_font_steps = {}
        self.font_buttons = []
        self.photo_blink = False
        self.photo_button_rect = QRectF()
        self.last_sn_rects = []
        self.last_sn_font_size = 0
        self.last_text_rects = []
        self.internet = InternetProbe(self)
        self.internet.changed.connect(lambda state:self.update())
        self.activation=ActivationProbe(self,session_log);self.activation.changed.connect(self.update);self.activation.observed.connect(self.activation_observed)
        self.activation_rect=QRectF();self.activation_state=None
        self.internet_rect = QRectF()
        self.shutdown_rect = QRectF()
        self.internet_hover = False
        self.device_rect = QRectF()
        self.refresh_rect=QRectF();self.refresh_requested=False
        self.device_override = None
        self.optional_overrides={}
        equipment=self.data.get('equipo')
        self.optional_state=(equipment.metadata.get('optional_hardware',{}) if self.demo and equipment else {'touchpad':None,'battery':None,'external_power':None,'pending':True})
        self.live_power=None;self.power_read_failed=False;self.charger_check=ChargerCheck()
        self.battery_probe=None if self.demo else BatteryProbe()
        self.presence_probe=None if self.demo else PresenceProbe()
        self.presence_timer=QTimer(self);self.presence_timer.setInterval(500);self.presence_timer.timeout.connect(self.poll_optional)
        if self.presence_probe:self.presence_timer.start()
        self.shutdown_hover = False
        self.ports = PortChecklist()
        self.profile_store=profile_store or ProfileStore()
        self.profile_loaded=False
        self.profile_checked=None
        self.port_hit_rects = []
        self.port_config_rect = QRectF()
        self.registry_row_rect = QRectF()
        self.registry_row = None
        self.registry_label = ''
        self.registry_label_key = None
        self.editor_key = None
        self.editor_suppressed = False
        self.setMouseTracking(True)
        self.label_editor = LicenseLabelEditor(self)
        self.label_editor.applied.connect(self.apply_registry_label)
        self.label_editor.cancelled.connect(self._editor_cancelled)
        self.label_editor.pointer_left.connect(self.schedule_editor_hide)
        self.editor_hide_timer = QTimer(self)
        self.editor_hide_timer.setSingleShot(True)
        self.editor_hide_timer.setInterval(220)
        self.editor_hide_timer.timeout.connect(self.dismiss_editor_if_idle)
        self.blink_timer = QTimer(self)
        self.blink_timer.setInterval(650)
        self.blink_timer.timeout.connect(self.blink_photo_button)
        self.blink_timer.start()
        self.sync_test_state()
        self.collector = None if self.demo else Collector()
        if self.collector:
            self.ports.detection_state = 'pending'
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.poll)
        if self.collector:
            self.collector.start()
            self.timer.start()

    def refresh_information(self):
        if not self.activation.running:self.activation_state=None
        if self.demo or self.photo_mode or (self.collector and self.collector.pending):return
        self.refresh_requested=True
        self._start_refresh()

    def _start_refresh(self):
        if not self.refresh_requested:return
        if self.battery_probe and self.battery_probe.worker and self.battery_probe.worker.is_alive():
            if self.battery_probe.process_reader is None:return
        if self.collector and any(t.is_alive() for t in self.collector.threads):return
        if self.collector and callable(getattr(self.collector,"close",None)):self.collector.close()
        if self.battery_probe and callable(getattr(self.battery_probe,"close",None)):self.battery_probe.close()
        # Replace only the reader: technician checks, labels, variants and font controls survive.
        self.refresh_requested=False;self.collector=Collector()
        self.battery_probe=BatteryProbe()
        self.snapshot_time=datetime.now().strftime('%d/%m/%Y · %H:%M:%S')
        self.ports.detection_state='pending'
        if self.presence_probe:self.presence_probe.refresh()
        logging.info('Actualización completa solicitada por el auditor')
        self.collector.start();self.timer.start();self.update()

    def poll(self):
        for section in self.collector.poll():
            if section.key=='licencia' and self.activation_state is not None:section=apply_activation(section,self.activation_state)
            self.data[section.key] = section
            if section.key == 'puertos':
                if section.metadata:
                    self.ports.proposal=section.metadata
                    self.ports.detection_state='done'
                elif section.status == 'error':
                    self.ports.detection_state = 'error'
        self.apply_port_profile()
        self.ensure_model_catalog()
        self.sync_test_state()
        self.update()
        if not self.collector.pending:
            self.timer.stop()

    def port_monitor_failed(self,message):
        self.port_watch_failed=True
        logging.error('Monitor de conexiones detenido: %s',message)

    def sync_port_monitor(self):
        import sys
        if self.demo or sys.platform!='win32' or not self.model_entry or self.port_watch_failed:return
        if self.manual_tests.running or self.model_dialog is not None:
            if self.port_monitor.running:self.port_monitor.stop()
            self.port_watch_token=None;return
        token=tuple((p.label,self.ports.checked(p)) for p in self.ports.ports)
        # Only restart for an explicit edit; packets update the remembered token.
        if self.port_monitor.running and token!=self.port_watch_token:self.port_monitor.stop()
        if not self.port_monitor.running:
            self.port_watch_token=token;self.port_monitor.start('portwatch')

    def activation_observed(self,state):
        self.activation_state=state
        if 'licencia' in self.data:self.data['licencia']=apply_activation(self.data['licencia'],state)
        logging.info('Activación Windows actualizada en pantalla: estado=%s',state)
        self.update()

    def sync_test_state(self):
        if hasattr(self,'port_monitor') and self.manual_tests.running:self.port_monitor.stop();self.port_watch_token=None
        if self.close_after_report and not self.reporter.running:QTimer.singleShot(0,self.close)
        if self.session_log and not self.manual_tests.running and not self.reporter.running:
            self.session_log.set_serial(self.serial_number())
        self.update()

    def sizeHint(self):
        return QSize(1366, 768)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key.Key_F8:
            self.set_photo_mode(not self.photo_mode)
        elif event.key() == Qt.Key.Key_Escape:
            if self.photo_mode:
                self.set_photo_mode(False)
            elif self.label_editor.isVisible():
                self.label_editor.cancel()
            else:
                self.close()
        elif event.key() == Qt.Key.Key_F11:
            self.label_editor.cancel()
            if self.isFullScreen():
                self.setWindowFlag(Qt.WindowType.FramelessWindowHint, False)
                self.resize(1200, 750)
                self.showNormal()
            else:
                self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
                self.showFullScreen()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        if self.reporter.running:
            self.close_after_report=True
            self.set_photo_mode(False)
            event.ignore()
            return
        self.timer.stop()
        self.presence_timer.stop()
        self.blink_timer.stop()
        self.snapshot_timer.stop()
        self.reporter.stop()
        self.port_watch_timer.stop();self.port_monitor.stop()
        if self.collector and callable(getattr(self.collector,"close",None)):self.collector.close()
        if self.battery_probe and callable(getattr(self.battery_probe,"close",None)):self.battery_probe.close()
        if self.presence_probe and callable(getattr(self.presence_probe,"close",None)):self.presence_probe.close()
        self.manual_tests.stop()
        self.internet.stop()
        self.activation.stop()
        self.editor_hide_timer.stop()
        self.label_editor.hide()
        # Collector threads are daemons: don't wait for an unresponsive WMI service.
        super().closeEvent(event)

    def _editor_cancelled(self):
        self.editor_suppressed = True
        self.editor_key = None
        self.setFocus()

    def schedule_editor_hide(self):
        if self.label_editor.isVisible():
            self.editor_hide_timer.start()

    def dismiss_editor_if_idle(self):
        editor = self.label_editor
        if not editor.isVisible():
            return
        combo = editor.combo
        if editor.rect().contains(editor.mapFromGlobal(QCursor.pos())) or combo.view().isVisible() or combo.hasFocus() or combo.lineEdit().hasFocus():
            return
        editor.cancel()

    def mouseMoveEvent(self, event):
        if self.photo_mode:
            hit=any(rect.contains(event.position()) for _,rect in self.test_rects)
            self.setCursor(Qt.CursorShape.PointingHandCursor if hit else Qt.CursorShape.ArrowCursor)
            self.setToolTip('Abrir prueba' if hit else '')
            return
        point = event.position()
        net_hover=self.internet_rect.contains(point)
        if net_hover!=self.internet_hover:
            self.internet_hover=net_hover
            self.update(self.internet_rect.adjusted(-5,-5,5,5).toAlignedRect())
        hover = self.shutdown_rect.contains(point)
        if hover != self.shutdown_hover:
            self.shutdown_hover = hover
            self.update(self.shutdown_rect.adjusted(-9,-9,9,9).toAlignedRect())
        test_hover=next((mode for mode,rect in self.test_rects if rect.contains(point)),None)
        tips={'microfono':'Grabar temporalmente tu voz y reproducirla; no se guarda en el log.',
              'avanzada':'Abrir las pruebas y valoraciones de auditoría avanzada.',
              'inventario':'Inventario de dispositivos presentes y componentes internos publicados por Windows.',
              'pantalla':'Pantalla completa: cualquier tecla cambia de color; Esc vuelve a la auditoría.',
              'audio':'Escuchar canal derecho e izquierdo en la salida de sonido predeterminada.',
              'teclado':'Ver las teclas pulsadas y escribir sin guardar el texto.',
              'webcam':'Abrir vista en directo; cerrar libera la cámara.',
              'puertos':'Probar conectores mediante inserciones y confirmación física.',
              'touchpad':'Comprobar movimiento, clic y desplazamiento del touchpad.',
              'wifi':'Consultar adaptador y redes; conectar desde el panel de Windows.',
              'bluetooth':'Consultar adaptador; buscar y emparejar desde el panel de Windows.'}
        self.setToolTip(tips.get(test_hover,''))
        port_hover = next((port for rect, port in self.port_hit_rects if rect.contains(point)), None)
        if test_hover or port_hover or self.port_config_rect.contains(point) or self.photo_button_rect.contains(point) or self.internet_rect.contains(point) or self.device_rect.contains(point) or self.refresh_rect.contains(point) or self.activation_rect.contains(point) or self.shutdown_hover or any(rect.contains(point) for rect,_ in self.font_buttons):
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.schedule_editor_hide()
            self.editor_suppressed = False
            return
        if self.registry_row is not None and self.registry_row_rect.contains(event.position()):
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.editor_hide_timer.stop()
            if not self.label_editor.isVisible() and not self.editor_suppressed:
                self.editor_key = self.registry_row.value
                current = self.registry_label if self.registry_label_key == self.editor_key else ''
                self.label_editor.open_for(self.registry_row_rect, current)
        else:
            self.editor_suppressed = False
            self.unsetCursor()
            self.schedule_editor_hide()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self.internet_hover=False
        self.shutdown_hover = False
        self.update()
        self.schedule_editor_hide()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            for mode,rect in self.test_rects:
                if rect.contains(event.position()):
                    self.manual_tests.start(mode);event.accept();return
        if self.photo_mode:
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton and self.photo_button_rect.contains(event.position()):
            self.set_photo_mode(True)
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            if self.activation_rect.contains(event.position()):
                self.activation.start();event.accept();return
            if self.refresh_rect.contains(event.position()):
                self.refresh_information();event.accept();return
            if self.device_rect.contains(event.position()):
                self.choose_device();event.accept();return
            if self.internet_rect.contains(event.position()):
                self.internet.start();event.accept();return
            if self.shutdown_rect.contains(event.position()):
                self.request_shutdown();event.accept();return
            for rect, key in self.font_buttons:
                if rect.contains(event.position()):
                    self.increase_section_font(key)
                    event.accept()
                    return
            if self.port_config_rect.contains(event.position()):
                self.label_editor.cancel()
                self.show_models_menu()
                event.accept()
                return
            for rect, port in self.port_hit_rects:
                if rect.contains(event.position()):
                    self.label_editor.cancel()
                    self.port_monitor.stop();self.port_watch_token=None
                    self.ports.toggle(port)
                    self.update()
                    event.accept()
                    return
        if self.label_editor.isVisible():
            self.label_editor.cancel()
        super().mousePressEvent(event)

    def poll_optional(self):
        self._start_refresh()
        if not self.demo:
            try:
                power=read_power_status()
                if self.charger_check.observe(power):
                    logging.info('PRUEBA CARGADOR: OK · conexión y desconexión detectadas; no evalúa salud ni autonomía')
                    self.update()
                if power!=self.live_power:
                    if power and (self.live_power or {}).get('online')!=power.get('online'):logging.info('Alimentación en vivo: cargador=%s',power.get('online'))
                    self.live_power=power;self.update()
                self.power_read_failed=False
            except (OSError,AttributeError) as exc:
                self.live_power=None
                if not self.power_read_failed:logging.warning('Estado CA no disponible: %s',error_details(exc));self.power_read_failed=True
            if self.battery_probe and not self.refresh_requested and (not self.collector or 'bateria' not in self.collector.pending):
                battery=self.battery_probe.poll()
                if battery is not None:self.data['bateria']=battery;self.update()
        self.ensure_model_catalog()
        state=self.presence_probe.poll() if self.presence_probe else None
        if state is not None:
            self.optional_state=state
            self.data['opcionales']=Section('opcionales','DETECCIÓN OPCIONAL',[], 'error' if state.get('errors') else 'hidden',metadata=state)
            self.update()

    def optional_hardware(self):
        battery=self.data.get('bateria')
        present=bool(battery and battery.rows and battery.status not in ('hidden','loading','error'))
        raw=self.optional_state
        if raw.get('battery') is None and battery and battery.status=='hidden':raw={**raw,'battery':False}
        return resolve_optional(raw,self.current_device(),present,self.optional_overrides)

    def available_test_modes(self):
        present=self.optional_hardware()
        return [(mode,label) for mode,label in MODES if mode!='touchpad' or present.get('touchpad') is True]

    def set_optional_override(self,key,value):
        if value is None:self.optional_overrides.pop(key,None)
        else:self.optional_overrides[key]=value
        logging.info('Hardware opcional: corrección del técnico %s=%s',key,value)
        self.update()

    def current_device(self):
        if self.device_override:return self.device_override
        equipment=self.data.get('equipo')
        detected=equipment.metadata.get('device_type') if equipment else None
        if detected in DEVICE_TYPES:return detected
        battery=self.data.get('bateria')
        return 'portatil' if battery and battery.rows and battery.status=='ready' else 'sobremesa'

    def set_device_type(self,kind):
        if kind in DEVICE_TYPES:
            self.device_override=kind;self.update()

    def choose_device(self):
        menu=QMenu(self)
        for kind,label in DEVICE_TYPES.items():
            action=menu.addAction(device_icon(kind),label)
            action.setCheckable(True);action.setChecked(kind==self.current_device())
            action.triggered.connect(lambda checked=False,value=kind:self.set_device_type(value))
        menu.addSeparator()
        for key,label in (('touchpad','Touchpad'),('battery','Batería'),('external_power','Cargador / alimentación externa')):
            submenu=menu.addMenu(label)
            for title,value in (('Detección automática',None),('Presente (técnico)',True),('No presente (técnico)',False)):
                action=submenu.addAction(title);action.setCheckable(True);action.setChecked(self.optional_overrides.get(key)==value)
                action.triggered.connect(lambda checked=False,k=key,v=value:self.set_optional_override(k,v))
        if self.presence_probe:menu.addAction('Actualizar detección',self.presence_probe.refresh)
        menu.exec(self.mapToGlobal(self.device_rect.bottomLeft().toPoint()))
        menu.deleteLater()

    def request_shutdown(self):
        self.label_editor.cancel()
        answer=QMessageBox.question(self,'Apagar unidad','¿Quieres apagar este equipo?',
                                   QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                                   QMessageBox.StandardButton.No)
        if answer==QMessageBox.StandardButton.Yes:
            try:shutdown_windows()
            except OSError as exc:
                logging.getLogger(__name__).error('Apagado fallido: %s',error_details(exc))
                QMessageBox.warning(self,'No se pudo apagar',str(exc))

    def resizeEvent(self, event):
        if hasattr(self, 'label_editor'):
            self.label_editor.cancel()
        super().resizeEvent(event)

    def apply_registry_label(self, value):
        # A late collector update must not apply an old label to a new key or ineligible row.
        eligible = [r for s in self.data.values() for r in s.rows
                    if r.editable_label and r.value == self.editor_key]
        if eligible:
            self.registry_label_key = self.editor_key
            self.registry_label = normalize_label(value)
        self.editor_key = None
        self.editor_suppressed = True
        self.editor_hide_timer.stop()
        self.label_editor.hide()
        self.setFocus()
        self.update()

    def visible(self, names):
        sections = []
        for name in names:
            section = self.data.get(name)
            if name=='entrada':
                optional=self.optional_hardware();rows=[]
                for field,label in (('microphones','MICRÓFONO'),('speakers','ALTAVOCES'),('keyboards','TECLADO'),('touchpads','TOUCHPAD')):
                    if field=='touchpads' and optional.get('touchpad') is not True:continue
                    values=list(dict.fromkeys(' '.join(str(v).split()) for v in optional.get(field,[]) if v))
                    value=(values[0][:76]+('…' if len(values[0])>76 else '')+(' | +'+str(len(values)-1)+' más' if len(values)>1 else '')+' | Detectado') if values else ('Consultando…' if optional.get('pending') else 'Nombre no disponible' if field=='touchpads' else 'No identificado')
                    rows.append(Row(label,value,'info'))
                section=Section('entrada','AUDIO Y ENTRADAS',rows)
            if name=='pantalla' and section and len(section.rows)>2:
                section=replace(section,rows=[section.rows[0],Row('PANTALLAS',str(len(section.rows))+' conectadas','screen')])
            if name=='bateria':
                optional=self.optional_hardware()
                if optional.get('battery') is not True:section=None
                if optional.get('external_power') is True and not (section and section.rows and section.status not in ('hidden','loading','error')):
                    section=Section('bateria','CARGADOR',[Row('ALIMENTACIÓN','Externa · comprobar adaptador y conector','battery')])
                elif optional.get('battery') is True and (section is None or section.status=='hidden'):
                    section=Section('bateria','BATERÍA Y CARGADOR',[Row('BATERÍA','Detectada · telemetría no publicada','battery')])
                if section and optional.get('battery') is True:
                    section=live_section(section,self.live_power)
                    if not self.demo:section=replace(section,rows=section.rows+[self.charger_check.row()])
            if section is None or not section.rows or section.status == 'hidden':
                continue
            rows = [replace(row, label=label_caption(self.registry_label))
                    if row.editable_label and row.value == self.registry_label_key and self.registry_label
                    else row for row in present_rows(section)]
            sections.append(replace(section, rows=rows))
        if 'webcam' in names:
            screen=next((section for section in sections if section.key=='pantalla'),None)
            camera=next((section for section in sections if section.key=='webcam'),None)
            if screen and camera:
                sections=[replace(section,rows=screen.rows+camera.rows) if section.key=='pantalla' else section
                          for section in sections if section.key!='webcam']
        return sections

    def port_identity(self):
        equipment=self.data.get('equipo')
        if equipment is None or equipment.status in {'loading','error'}:return None
        values={row.label:row.value for row in equipment.rows}
        return identity(values.get('MARCA'),values.get('MODELO'),equipment.metadata.get('sku'))

    def catalog_identity(self):
        equipment=self.data.get('equipo')
        if not equipment or equipment.status in {'loading','error'}:return None
        values={r.label:r.value for r in equipment.rows}
        return machine_identity(values.get('MARCA'),values.get('MODELO'),equipment.metadata.get('sku',''),self.current_device(),equipment.metadata.get('product_version',''))

    def show_models_menu(self):
        menu=QMenu(self)
        menu.addAction('Editar modelo actual',lambda:self.ensure_model_catalog(force=True))
        menu.addAction('Todos los modelos / crear versiones',self.show_models)
        menu.exec(QCursor.pos())

    def show_models(self):
        if self.manual_tests.running:
            QMessageBox.information(self,'Prueba abierta','Cierra la prueba actual antes de editar el catálogo.');return
        self.port_monitor.stop()
        try:
            dialog=ModelsDialog(self.model_catalog,self);self.model_dialog=dialog
            dialog.exec();self.model_dialog=None
            self.model_catalog_checked=None;self.ensure_model_catalog()
        except (OSError,ValueError) as exc:
            logging.error('Editor de modelos: %s',error_details(exc));QMessageBox.warning(self,'Catálogo no disponible',str(exc))
        finally:self.model_dialog=None

    def apply_model_ports(self,entry):
        if not entry:return
        self.port_monitor.stop();self.port_watch_token=None;self.port_watch_failed=False
        before={p.label:p.kind for p in self.ports.ports}
        self.ports.configure(entry['counts'],custom_types=entry.get('custom_types',[]),manual=False)
        after={p.label:p.kind for p in self.ports.ports}
        if before!=after:
            self.ports.verification={p.label:(self.ports.verification or {}).get(p.label,{'label':p.label,'kind':p.kind,'verified':False,'evidence':''}) for p in self.ports.ports}
        self.update()

    def expected_ports_text(self):
        if not self.model_entry:return ''
        origin='auditor' if self.model_entry['confidence']=='auditor' else 'fabricante'
        return 'BASE ('+origin+'): '+template_summary(self.model_entry)

    def ensure_model_catalog(self,force=False):
        if not self.model_catalog_enabled or self.model_dialog is not None:return
        identity=self.catalog_identity()
        if not identity:
            if force:QMessageBox.information(self,'Modelo no identificado','El firmware publica un nombre genérico. No se guardará como un modelo compartido; las pruebas siguen disponibles.')
            return
        token=tuple(identity.items())
        if not force and self.model_catalog_checked==token:return
        if self.manual_tests.process is not None or self.photo_mode:return
        if self.model_catalog_checked!=token:self.model_entry=None
        self.model_catalog_checked=token
        try:candidates=self.model_catalog.find(identity)
        except (OSError,ValueError) as exc:
            self.model_catalog_error=True;logging.error('Catálogo de modelos no disponible: %s',error_details(exc))
            if force:QMessageBox.warning(self,'Catálogo no disponible','No se pudo leer el catálogo. Se conserva el archivo; consulta el log.')
            return
        self.model_catalog_error=False
        if len(candidates)==1 and not force:
            self.model_entry=candidates[0]
            if self.device_override is None and self.model_entry['category']!=identity['category']:self.device_override=self.model_entry['category']
            self.apply_model_ports(self.model_entry)
            logging.info('Base de puertos: modelo=%s; origen=%s',self.model_entry['id'],self.model_entry['confidence']);self.update();return
        entry=self.model_entry if force and self.model_entry else candidates[0] if len(candidates)==1 else None
        if len(candidates)>1 and not force:
            labels=[f"{n+1}. {e.get('variant') or e['models'][0]} · {e['category']}" for n,e in enumerate(candidates)]+['Registrar otra variante']
            choice,ok=QInputDialog.getItem(self,'Elegir variante del equipo','Este nombre coincide con varios formatos. Elige el que tienes delante:',labels,0,False)
            if not ok:return
            if choice!=labels[-1]:
                entry=candidates[labels.index(choice)]
                self.device_override=entry['category'];identity={**identity,'category':entry['category']}
                self.model_catalog_checked=tuple(identity.items())
                self.model_entry=entry;self.apply_model_ports(entry)
                self.update();return
        if not entry and not force and self.ports.detection_state not in ('done','error'):
            self.model_catalog_checked=None;return
        checklist=PortChecklist()
        if not entry and self.ports.proposal:
            from .ports import default_usb_counts
            checklist.configure(default_usb_counts(self.ports.proposal.get('counts',{})),manual=False)
        if entry:checklist.configure(entry['counts'],custom_types=entry.get('custom_types',[]))
        dialog=PortsDialog(checklist,self,catalog_mode=True);self.model_dialog=dialog
        dialog.setWindowTitle('Configurar modelo: '+identity['manufacturer']+' '+identity['model'])
        note=('Modelo no registrado. Revisa la propuesta de controladores y confirma las tomas físicas.' if not entry else 'Revisa la configuración base; guardar crea una corrección local para este modelo/SKU.')
        note+='\n0 indica que no tiene ese puerto. No cuentes DisplayPort sobre USB-C como otra toma. Estos datos no aprueban las pruebas.'
        note+='\nMarca/modelo: '+identity['manufacturer']+' / '+identity['model']+' | SKU: '+(identity['sku'] or 'no publicado')+' | Formato: '+identity['category']
        if entry and entry.get('optional_ports'):note+='\nOpcionales: '+'; '.join(entry['optional_ports'])[:350]
        dialog.note.setText(note);dialog.note.setMaximumHeight(160);dialog.note.setToolTip('\n'.join(entry.get('sources',[])) if entry else '')
        dialog.variant.setText(entry.get('variant','') if entry else '')
        dialog.setWindowModality(Qt.WindowModality.WindowModal)
        def finished(code):
            try:
                if code==QDialog.DialogCode.Accepted:
                    self.model_entry=self.model_catalog.edit(entry,dialog.counts,dialog.custom_types,dialog.variant.text()) if entry else self.model_catalog.save(identity,dialog.counts,dialog.custom_types,dialog.variant.text())
                    self.apply_model_ports(self.model_entry)
                    logging.info('Modelo registrado por auditor: %s; cantidades=%s',self.model_entry['id'],self.model_entry['counts'])
            except (OSError,ValueError) as exc:
                logging.error('No se pudo guardar modelo: %s',error_details(exc));QMessageBox.warning(self,'Modelo no guardado','No se pudo guardar en el USB. Consulta el log; puedes reintentar desde Modelo.')
            finally:self.model_dialog=None;dialog.deleteLater();self.update()
        dialog.finished.connect(finished);dialog.open()

    def apply_port_profile(self):
        if not self.demo:return  # Counts come exclusively from tested socket insertions.
        if self.demo or self.profile_loaded or self.ports.reviewed or self.ports.checks_edited:return
        identifier=self.port_identity()
        if not identifier:return
        if identifier==self.profile_checked:
            candidate=with_model_hints(self.ports.proposal,identifier)
            if candidate['counts']:self.ports.apply_proposal(candidate)
            return
        self.profile_checked=identifier
        try:profile=self.profile_store.load(identifier)
        except (OSError,ValueError) as exc:
            logging.getLogger(__name__).warning('No se pudo cargar perfil de puertos: %s',error_details(exc));return
        if profile:
            self.ports.configure(profile['counts'],custom_types=profile['custom_types'],manual=False)
            self.profile_loaded=True
            self.ports.proposal={'sources':['Perfil del técnico para este modelo/SKU; revisar la unidad'], 'counts':profile['counts']}
            logging.getLogger(__name__).info('Perfil de puertos aplicado; modelo=%s; SKU=%s',identifier['model'],identifier['sku'] or 'N/D')
        else:
            candidate=with_model_hints(self.ports.proposal,identifier)
            if candidate['counts']:self.ports.apply_proposal(candidate)

    def configure_ports(self):
        dialog = PortsDialog(self.ports, self)
        identifier=self.port_identity()
        dialog.save_profile.setEnabled(bool(identifier) and not self.demo)
        dialog.save_profile.setChecked(bool(identifier) and not self.demo)
        if identifier:dialog.note.setText(dialog.note.text()+'\nPerfil: '+identifier['manufacturer']+' '+identifier['model']+' | SKU: '+(identifier['sku'] or 'sin SKU; revisar variantes'))
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.ports.configure(dialog.counts, reset=dialog.reset_requested, custom_types=dialog.custom_types)
            if dialog.save_profile.isChecked() and identifier and not self.demo:
                try:self.profile_store.save(identifier,self.ports.counts,self.ports.custom_types)
                except (OSError,ValueError) as exc:
                    logging.getLogger(__name__).error('No se pudo guardar perfil de puertos: %s',error_details(exc))
                    QMessageBox.warning(self,'Perfil no guardado','Los cambios se aplicaron a esta sesión, pero no se pudo guardar el perfil en el USB. Consulta el log.')
            self.update()
        dialog.deleteLater()


    def set_photo_mode(self, enabled):
        self.label_editor.cancel()
        entering = bool(enabled) and not self.photo_mode
        self.photo_mode = bool(enabled)
        if not self.photo_mode:
            self.snapshot_timer.stop()
        if entering:
            self.snapshot_timer.start()
        if self.photo_mode:
            self.shutdown_hover = False
            self.internet_hover = False
            self.blink_timer.stop()
        else:
            self.blink_timer.start()
        self.editor_hide_timer.stop()
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update()

    def capture_photo(self):
        if not self.photo_mode or not self.isVisible():return
        self.repaint()
        try:
            self.last_snapshot = save_snapshot(self.grab(),self.serial_number(),self.snapshot_directory)
            if not self.demo and not self.reporter.running:self.reporter.start('informe')
        except (OSError,ValueError) as exc:
            logging.getLogger(__name__).error('Guardado de captura fallido: %s',error_details(exc))
            QMessageBox.warning(self,'No se pudo guardar la captura',
                                'No se ha guardado la foto en snapshoot. Comprueba el espacio y los permisos del USB.\n'+str(exc))

    def blink_photo_button(self):
        self.photo_blink = not self.photo_blink
        self.update()

    def increase_section_font(self, key):
        previous = dict(self.font_steps)
        before = self.last_font_size + self.active_font_steps.get(key, 0)
        self.font_steps[key] = self.font_steps.get(key, 0) + 2
        self.best_layout(self.frame_geometry()[0])
        if self.last_font_size + self.active_font_steps.get(key, 0) <= before:
            self.font_steps = previous
            self.best_layout(self.frame_geometry()[0])
        self.label_editor.cancel()
        self.update()


    def serial_number(self):
        section = self.data.get('equipo')
        if section:
            row = next((r for r in section.rows if r.label == 'SN'), None)
            if row:
                return row.value
            if section.status != 'loading':
                return 'NO DISPONIBLE'
        return 'CONSULTANDO…'


















    def apply_port_verdict(self,verdict):
        if self._ports_result_current:self.ports.audit_result=verdict;self.update()

    def adopt_port_inventory(self,packet):
        from collections import Counter
        counts=dict(Counter(p['kind'] for p in packet.values()))
        custom=list(dict.fromkeys(self.ports.custom_types+[kind for kind in counts if kind not in self.ports.available_types]))
        self.ports.configure(counts,custom_types=custom,manual=True)
        self.ports.verification=None
        logging.info('Inventario de puertos corregido desde prueba: %s',counts)
        self.update()

    def apply_port_verification(self,packet):
        expected={p.label:p.kind for p in self.ports.ports}
        if set(packet)!=set(expected) or any(p['kind']!=expected[label] for label,p in packet.items()):
            self._ports_result_current=False
            logging.warning('Resultado de puertos obsoleto; el inventario se ha modificado');return
        self._ports_result_current=True
        self.ports.verification=packet;self.ports.checks_edited=True
        self.port_watch_token=tuple((p.label,self.ports.checked(p)) for p in self.ports.ports)
        self.ports.audit_result="OK" if packet and all(p["verified"] for p in packet.values()) else None
        logging.info('Puertos comprobados: %s/%s',sum(p['verified'] for p in packet.values()),len(packet))
        self.update()

    def return_from_test(self):
        self.raise_();self.activateWindow();self.update()









"""Vista fotográfica: texto vectorial en negrita sin cortes ni ajuste de línea."""
from __future__ import annotations
from dataclasses import dataclass, replace
from datetime import datetime
from PySide6.QtCore import Qt, QRectF, QTimer, QSize, QPointF
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen, QKeyEvent
from PySide6.QtWidgets import QWidget, QDialog
from .model import Row, Section
from .collector import Collector, TITLES
from .label_editor import LicenseLabelEditor
from .license_labels import label_caption, normalize_label
from .ports import PortChecklist
from .ports_dialog import PortsDialog
from .port_icons import paint_port_icon

BG = QColor('#0a101c')
CARD = QColor('#111e30')
BORDER = QColor('#26394e')
INK = QColor('#f6f9fc')
MUTED = QColor('#adc0d4')
CYAN = QColor('#56dfd5')
TONES = {'normal': INK, 'good': QColor('#9ae6bc'), 'warning': QColor('#ffbd69')}


def font(size: float, bold=True) -> QFont:
    f = QFont('Segoe UI')
    f.setPixelSize(max(1, round(size)))
    f.setBold(bold)
    return f


@dataclass
class Block:
    rect: QRectF
    sections: list[Section]

    @property
    def rows(self) -> list[Row]:
        return [r for s in self.sections for r in s.rows]


class AuditWindow(QWidget):
    def __init__(self, demo=None):
        super().__init__()
        self.setWindowTitle('Características del equipo')
        self.setMinimumSize(640, 480)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.snapshot_time = datetime.now().strftime('%d/%m/%Y · %H:%M:%S')
        self.demo = demo is not None
        self.data = demo or {key: Section(key, title, [Row(title, 'Consultando…', 'info')], 'loading')
                             for key, title in TITLES.items()}
        self.last_font_size = 0
        self.last_blocks = []
        self.ports = PortChecklist()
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
        self.collector = None if self.demo else Collector()
        if self.collector:
            self.ports.detection_state = 'pending'
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.poll)
        if self.collector:
            self.collector.start()
            self.timer.start()

    def poll(self):
        for section in self.collector.poll():
            self.data[section.key] = section
            if section.key == 'puertos':
                if section.metadata:
                    self.ports.apply_proposal(section.metadata)
                elif section.status == 'error':
                    self.ports.detection_state = 'error'
        self.update()
        if not self.collector.pending:
            self.timer.stop()

    def sizeHint(self):
        return QSize(1366, 768)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key.Key_Escape:
            if self.label_editor.isVisible():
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
        self.timer.stop()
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
        if editor.underMouse() or combo.view().isVisible() or combo.hasFocus() or combo.lineEdit().hasFocus():
            return
        editor.cancel()

    def mouseMoveEvent(self, event):
        point = event.position()
        port_hover = next((port for rect, port in self.port_hit_rects if rect.contains(point)), None)
        if port_hover or self.port_config_rect.contains(point):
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
        self.schedule_editor_hide()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self.port_config_rect.contains(event.position()):
                self.label_editor.cancel()
                self.configure_ports()
                event.accept()
                return
            for rect, port in self.port_hit_rects:
                if rect.contains(event.position()):
                    self.label_editor.cancel()
                    self.ports.toggle(port)
                    self.update()
                    event.accept()
                    return
        if self.label_editor.isVisible():
            self.label_editor.cancel()
        super().mousePressEvent(event)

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
            if section is None or not section.rows or section.status == 'hidden':
                continue
            rows = [replace(row, label=label_caption(self.registry_label))
                    if row.editable_label and row.value == self.registry_label_key and self.registry_label
                    else row for row in section.rows]
            sections.append(replace(section, rows=rows))
        return sections

    def configure_ports(self):
        dialog = PortsDialog(self.ports, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.ports.configure(dialog.counts, reset=dialog.reset_requested, custom_types=dialog.custom_types)
            self.update()
        dialog.deleteLater()

    def port_lines(self, size, width):
        """Wrap whole connectors, never split a checkbox from its label."""
        metrics = QFontMetricsF(font(size))
        checkbox = max(10, size * 0.78)
        inner_gap = max(6, size * 0.25)
        spacing = max(16, size * 0.7)
        icon = max(12, size * 0.90)
        lines = []
        line, used = [], 0.0
        for port in self.ports.ports:
            item_width = checkbox + inner_gap + icon + inner_gap + metrics.horizontalAdvance(port.label)
            extra = spacing if line else 0
            if line and used + extra + item_width > width:
                lines.append(line)
                line, used, extra = [], 0.0, 0
            line.append((port, item_width))
            used += extra + item_width
        if line:
            lines.append(line)
        return lines, (checkbox, inner_gap, spacing, icon)

    def layout_for(self, size: float, area: QRectF, separate_license=False):
        fm = QFontMetricsF(font(size))
        line_h = fm.height() * 1.13
        pad = max(10, size * 0.45)
        icon = size * 0.85
        icon_gap = max(7, size * 0.27)
        gap = max(10, size * 0.42)
        heading_h = max(18, size * 0.72)
        left = self.visible(['equipo'] if separate_license else ['equipo', 'licencia'])
        right = self.visible(['bateria', 'pantalla'])
        bottom = ([self.visible(['licencia'])] if separate_license else []) + [self.visible(['ram']), self.visible(['discos'])]
        port_width = max(1, area.width() - 2 * pad)
        port_lines, _ = self.port_lines(size, port_width)
        port_rows = [Row('', '  '.join(port.label for port, _ in line)) for line in port_lines]
        if not port_rows:
            port_rows = [Row('', self.empty_ports_text())]
        bottom.append([Section('puertos', self.ports.title, port_rows)])

        def count(sections):
            return sum(len(s.rows) for s in sections)

        def measured(sections):
            return max((fm.horizontalAdvance(r.text) for s in sections for r in s.rows), default=0)

        def height(sections):
            return 2 * pad + count(sections) * line_h + len(sections) * heading_h

        overhead = 2 * pad + icon + icon_gap
        left_w = area.width()
        right_w = 0
        if right:
            needed_left, needed_right = measured(left) + overhead, measured(right) + overhead
            left_w = (area.width() - gap) * needed_left / max(1, needed_left + needed_right)
            right_w = area.width() - gap - left_w
        top_h = max(height(left), height(right) if right else 0)
        blocks = [Block(QRectF(area.x(), area.y(), left_w, top_h), left)] if left else []
        if right:
            blocks.append(Block(QRectF(area.x() + left_w + gap, area.y(), right_w, top_h), right))
        y = area.y() + top_h + gap
        for sections in bottom:
            if sections:
                h = height(sections)
                blocks.append(Block(QRectF(area.x(), y, area.width(), h), sections))
                y += h + gap
        fits = y - gap <= area.bottom() + 0.1
        fits = fits and all(measured(b.sections) + overhead <= b.rect.width() + 0.1 for b in blocks)
        # Checkbox widths are measured separately from text in this card.
        fits = fits and all(sum(width for _, width in line) + max(0, len(line) - 1) * max(16, size * 0.7)
                            <= port_width + 0.1 for line in port_lines)
        return fits, blocks, (pad, icon, icon_gap, line_h, heading_h)

    def best_layout(self, area: QRectF):
        candidates = []
        # Put long license keys at full width when that permits larger text.
        for separate_license in (False, True):
            lo, hi = 1.0, 180.0
            while hi - lo > 0.25:
                mid = (lo + hi) / 2
                if self.layout_for(mid, area, separate_license)[0]:
                    lo = mid
                else:
                    hi = mid
            size = max(1, int(lo))
            while size > 1 and not self.layout_for(size, area, separate_license)[0]:
                size -= 1
            _, blocks, measures = self.layout_for(size, area, separate_license)
            candidates.append((size, blocks, measures))
        return max(candidates, key=lambda candidate: candidate[0])

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), BG)
        margin = max(16, min(self.width(), self.height()) * 0.025)
        header_h = 74 if self.height() >= 700 else 60
        footer_h = 30
        area = QRectF(margin, header_h + margin / 2, self.width() - 2 * margin,
                      self.height() - header_h - footer_h - margin)
        size, blocks, measures = self.best_layout(area)
        self.last_font_size, self.last_blocks = size, blocks
        self.paint_header(p, margin, header_h)
        pad, icon, icon_gap, line_h, heading_h = measures
        main_font = font(size)
        self.registry_row_rect = QRectF()
        self.registry_row = None
        self.port_hit_rects = []
        self.port_config_rect = QRectF()
        for block in blocks:
            p.setPen(QPen(BORDER, 1))
            p.setBrush(CARD)
            p.drawRoundedRect(block.rect, 12, 12)
            y = block.rect.y() + pad
            for section in block.sections:
                if section.key == 'puertos':
                    self.paint_ports(p, block, y, size, measures)
                    y += heading_h + len(section.rows) * line_h
                    continue
                p.setPen(CYAN)
                p.setFont(font(max(11, min(size * 0.53, 18))))
                p.drawText(QRectF(block.rect.x() + pad, y, block.rect.width() - 2 * pad, heading_h),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, section.title)
                y += heading_h
                for row in section.rows:
                    color = TONES.get(row.tone, INK)
                    x = block.rect.x() + pad
                    if row.editable_label:
                        self.registry_row_rect = QRectF(x, y, block.rect.width() - 2 * pad, line_h)
                        self.registry_row = row
                    draw_icon(p, row.icon, QRectF(x, y + (line_h - icon) / 2, icon, icon), color)
                    p.setFont(main_font)
                    p.setPen(color)
                    p.drawText(QRectF(x + icon + icon_gap, y,
                                     block.rect.width() - 2 * pad - icon - icon_gap, line_h),
                               Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, row.text)
                    y += line_h
        p.setFont(font(12, False))
        p.setPen(MUTED)
        footer = 'ESC · Salir     F11 · Pantalla completa / ventana'
        p.drawText(QRectF(margin, self.height() - footer_h, self.width() - 2 * margin, footer_h),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, footer)
        p.end()

    def empty_ports_text(self):
        if self.ports.detection_state == 'pending' and not self.ports.reviewed:
            return 'Detectando puertos… Puedes configurarlos manualmente'
        if self.ports.detection_state in {'done', 'error'} and not self.ports.reviewed:
            return 'Recuento no disponible · Pulsa Configurar'
        return 'Configura los puertos del equipo'

    def paint_ports(self, p, block, y, size, measures):
        pad, _, _, line_h, heading_h = measures
        x = block.rect.x() + pad
        width = block.rect.width() - 2 * pad
        header_font = font(max(11, min(size * 0.53, 18)))
        p.setFont(header_font)
        p.setPen(CYAN)
        button_width = QFontMetricsF(header_font).horizontalAdvance('Configurar') + 18
        self.port_config_rect = QRectF(x + width - button_width, y - 2, button_width, heading_h + 3)
        p.drawText(QRectF(x, y, width - button_width - 12, heading_h),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.ports.title)
        p.setPen(QPen(BORDER, 1))
        p.setBrush(QColor('#1b344a'))
        p.drawRoundedRect(self.port_config_rect, 5, 5)
        p.setPen(INK)
        p.drawText(self.port_config_rect, Qt.AlignmentFlag.AlignCenter, 'Configurar')
        y += heading_h
        lines, (checkbox, inner_gap, spacing, port_icon_size) = self.port_lines(size, width)
        p.setFont(font(size))
        if not lines:
            p.setPen(MUTED)
            p.drawText(QRectF(x, y, width, line_h),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.empty_ports_text())
        for line in lines:
            current_x = x
            for port, item_width in line:
                rect = QRectF(current_x, y, item_width, line_h)
                self.port_hit_rects.append((rect, port))
                checked = self.ports.checked(port)
                color = QColor('#60e89d') if checked else MUTED
                box = QRectF(current_x, y + (line_h - checkbox) / 2, checkbox, checkbox)
                p.setPen(QPen(color, 2))
                p.setBrush(QColor('#123d2b') if checked else QColor('#0b1524'))
                p.drawRoundedRect(box, 3, 3)
                if checked:
                    p.drawLine(QPointF(box.x() + checkbox * .20, box.y() + checkbox * .52),
                               QPointF(box.x() + checkbox * .43, box.y() + checkbox * .75))
                    p.drawLine(QPointF(box.x() + checkbox * .43, box.y() + checkbox * .75),
                               QPointF(box.x() + checkbox * .83, box.y() + checkbox * .25))
                icon_x = current_x + checkbox + inner_gap
                paint_port_icon(p, port.kind, QRectF(icon_x, y + (line_h-port_icon_size)/2,
                                                     port_icon_size, port_icon_size), color)
                p.setPen(color)
                text_x = icon_x + port_icon_size + inner_gap
                p.drawText(QRectF(text_x, y, item_width - (text_x-current_x), line_h),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, port.label)
                current_x += item_width + spacing
            y += line_h

    def paint_header(self, p, margin, header_h):
        title_size = 25 if self.width() >= 1100 else 20
        p.setFont(font(title_size))
        p.setPen(INK)
        p.drawText(QRectF(margin, 8, self.width() * 0.65, 36),
                   Qt.AlignmentFlag.AlignVCenter, 'CARACTERÍSTICAS DEL EQUIPO')
        p.setFont(font(12, False))
        p.setPen(MUTED)
        p.drawText(QRectF(margin, 39, self.width() * 0.65, 22),
                   Qt.AlignmentFlag.AlignVCenter, f'DEPARTAMENTO DE AUDITORÍA   |   {self.snapshot_time}')
        badge, color = self.collection_badge()
        p.setFont(font(12))
        badge_w = QFontMetricsF(p.font()).horizontalAdvance(badge) + 24
        rect = QRectF(self.width() - margin - badge_w, 15, badge_w, 30)
        p.setPen(QPen(color, 1))
        p.setBrush(QColor('#172a37'))
        p.drawRoundedRect(rect, 9, 9)
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, badge)

    def collection_badge(self):
        if self.demo:
            badge = 'DEMO · DATOS FICTICIOS'
            color = TONES['warning']
        elif self.collector and self.collector.pending:
            badge = f'CONSULTANDO · {len(self.collector.pending)}'
            color = CYAN
        elif any(s.status == 'error' for s in self.data.values()):
            badge = 'LECTURA CON INCIDENCIAS'
            color = TONES['warning']
        else:
            badge = 'DATOS RECOPILADOS'
            color = MUTED
        return badge, color


def draw_icon(p: QPainter, kind: str, rect: QRectF, color: QColor):
    """Iconos vectoriales locales; sin fuentes de emoji ni descargas."""
    p.save()
    p.translate(rect.x(), rect.y())
    p.scale(rect.width() / 24, rect.height() / 24)
    p.setPen(QPen(color, 1.8))
    p.setBrush(Qt.BrushStyle.NoBrush)
    if kind in {'computer', 'screen'}:
        p.drawRoundedRect(QRectF(2, 3, 20, 14), 2, 2)
        p.drawLine(12, 17, 12, 21)
        p.drawLine(7, 21, 17, 21)
    elif kind == 'ram':
        p.drawRoundedRect(QRectF(2, 6, 20, 12), 2, 2)
        for x in (5, 10, 15):
            p.drawRect(QRectF(x, 9, 3, 5))
        for x in range(4, 22, 3):
            p.drawLine(x, 18, x, 21)
    elif kind == 'disk':
        p.drawRoundedRect(QRectF(3, 3, 18, 18), 3, 3)
        p.drawEllipse(QRectF(7, 6, 10, 10))
        p.drawLine(12, 11, 18, 17)
        p.drawLine(6, 18, 9, 18)
    elif kind == 'battery':
        p.drawRoundedRect(QRectF(2, 6, 18, 12), 2, 2)
        p.drawLine(22, 10, 22, 14)
        p.drawLine(6, 9, 6, 15)
        p.drawLine(10, 9, 10, 15)
    elif kind == 'key':
        p.drawEllipse(QRectF(2, 3, 9, 9))
        p.drawLine(10, 11, 20, 21)
        p.drawLine(15, 16, 18, 13)
        p.drawLine(18, 19, 21, 16)
    elif kind == 'windows':
        for x in (3, 13):
            for y in (3, 13):
                p.drawRect(QRectF(x, y, 8, 8))
    elif kind == 'barcode':
        for x in (2, 5, 7, 11, 14, 16, 20, 22):
            p.drawLine(x, 4, x, 20)
    elif kind == 'warning':
        p.drawLine(12, 2, 23, 21)
        p.drawLine(23, 21, 1, 21)
        p.drawLine(1, 21, 12, 2)
        p.drawLine(12, 8, 12, 14)
        p.drawPoint(12, 18)
    else:
        p.drawEllipse(QRectF(3, 3, 18, 18))
        p.drawLine(12, 10, 12, 17)
        p.drawPoint(12, 7)
    p.restore()

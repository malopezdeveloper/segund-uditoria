"""Presentation only: geometry, cached measurement and drawing. No hardware I/O."""
from dataclasses import dataclass
import re
from PySide6.QtCore import Qt,QRectF,QPointF
from PySide6.QtGui import QColor,QFont,QFontMetricsF,QPainter,QPen,QLinearGradient,QPainterPath
from .model import Row,Section
from .port_icons import paint_port_icon
from .device_types import paint_device,device_icon

BG = QColor('#0a101c')
CARD = QColor('#101d2d')
BORDER = QColor('#23364a')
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
    elif kind == 'camera':
        p.drawRoundedRect(QRectF(2,5,20,15),3,3);p.drawEllipse(QRectF(8,9,8,8))
        p.drawLine(7,5,9,2);p.drawLine(9,2,15,2)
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


class AuditPresentation:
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
            item_width = 2 * max(5, size * .20) + checkbox + inner_gap + icon + inner_gap + metrics.horizontalAdvance(self.ports.display(port))
            extra = spacing if line else 0
            if line and used + extra + item_width > width:
                lines.append(line)
                line, used, extra = [], 0.0, 0
            line.append((port, item_width))
            used += extra + item_width
        if line:
            lines.append(line)
        return lines, (checkbox, inner_gap, spacing, icon)


    @staticmethod
    def section_measures(size, pad):
        return (pad, size*.85, max(7,size*.27), QFontMetricsF(font(size)).height()*1.13,
                max(24,size*.72))


    def frame_geometry(self):
        margin = max(16, min(self.width(), self.height()) * .022)
        title_h = 52 if self.height() < 900 else 56
        sn_h = max(52, min(98, self.height() * .085))
        controls_h = 24
        gap = max(8, self.height() * .010)
        top = QRectF(margin, title_h, self.width()-2*margin, sn_h)
        bottom = QRectF(margin, self.height()-margin-controls_h-sn_h, self.width()-2*margin, sn_h)
        body = QRectF(margin, top.bottom()+gap, self.width()-2*margin,
                      max(1, bottom.top()-gap-(top.bottom()+gap)))
        return body, top, bottom, margin


    @staticmethod
    def row_segments(row):
        return row.value.split(' | ') if re.fullmatch(r'(RAM|DISCO) \d+', row.label) else None


    @staticmethod
    def activation_parts(row):
        if row.icon != 'windows' or ' | ' not in row.value:
            return None
        head, state = row.value.rsplit(' | ', 1)
        if state in {'ACTIVADO','SIN ACTIVAR','SIN LICENCIA','EN GRACIA','NO ORIGINAL','ESTADO N/D'}:
            return head, state
        return None


    def row_width(self, row, size):
        label_width = QFontMetricsF(font(size*.77,False)).horizontalAdvance(row.label + ':') if row.label else 0
        gap = size*.4 if row.label else 0
        parts = self.activation_parts(row)
        if parts:
            width = QFontMetricsF(font(size)).horizontalAdvance(parts[0])
            width += size*.5 + QFontMetricsF(font(size*.78)).horizontalAdvance(parts[1]) + size*.65
        else:
            width = QFontMetricsF(font(size)).horizontalAdvance(row.value)
        return label_width + gap + width


    def section_columns(self, section, size):
        values = [self.row_segments(row) for row in section.rows]
        if not any(values):
            return None
        metrics = QFontMetricsF(font(size))
        cols = max(len(parts) for parts in values if parts)
        return [max((metrics.horizontalAdvance(parts[i]) for parts in values if parts and i<len(parts)),default=0)
                for i in range(cols)]


    def section_width(self, section, size):
        widths = self.section_columns(section,size)
        largest = max((self.row_width(row,size) for row in section.rows),default=0)
        if widths:
            labels = QFontMetricsF(font(size*.77,False))
            label_w = max((labels.horizontalAdvance(row.label+':') for row in section.rows),default=0)
            largest = max(largest,label_w+size*.4+sum(widths)+size*.72*(len(widths)-1))
        return largest


    def layout_for(self, size: float, area: QRectF, separate_license=False, adjustments=None):
        adjustments = self.font_steps if adjustments is None else adjustments
        fm = QFontMetricsF(font(size))
        line_h = fm.height() * 1.13
        pad = max(10, size * 0.45)
        icon = size * 0.85
        icon_gap = max(7, size * 0.27)
        gap = max(10, size * 0.42)
        heading_h = max(24, size * 0.72)
        left = self.visible((['equipo'] if separate_license else ['equipo', 'licencia'])+['pantalla','ram'])
        right = self.visible(['bateria', 'webcam', 'entrada'])
        bottom = ([self.visible(['licencia'])] if separate_license else []) + [self.visible(['discos'])]
        port_width = max(1, area.width() - 2 * pad)
        port_lines, _ = self.port_lines(size + adjustments.get("puertos",0), port_width)
        port_rows = [Row('', '  '.join(self.ports.display(port) for port, _ in line)) for line in port_lines]
        if not port_rows:
            port_rows = [Row('', self.empty_ports_text())]
        if self.expected_ports_text():port_rows.insert(0,Row('',self.expected_ports_text(),'info','info'))
        bottom.append([Section('puertos', self.ports.title, port_rows)])

        def count(sections):
            return sum(len(s.rows) for s in sections)

        def measured(sections):
            return max((self.section_width(section,size+adjustments.get(section.key,0)) for section in sections), default=0)

        def height(sections):
            return 2 * pad + sum(len(section.rows)*self.section_measures(size+adjustments.get(section.key,0),pad)[3]
                                 + heading_h
                                 for section in sections)

        overhead = 2 * pad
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
        sections=self.visible(['equipo','licencia','pantalla','ram','bateria','webcam','entrada','discos'])
        facts=tuple((s.key,s.title,s.status,tuple((r.label,r.value,r.icon,r.tone,r.editable_label) for r in s.rows)) for s in sections)
        key=(area.x(),area.y(),area.width(),area.height(),self.devicePixelRatioF(),self.logicalDpiX(),self.logicalDpiY(),tuple(sorted(self.font_steps.items())),facts,
             tuple((p.label,p.kind,self.ports.display(p)) for p in self.ports.ports),self.ports.title,self.expected_ports_text(),self.empty_ports_text())
        cached=self.layout_cache.get(key)
        if cached is not None:
            result,steps,regions=cached;self.active_font_steps=dict(steps);self.section_regions=dict(regions)
            return result
        result=self._compute_best_layout(area)
        self.layout_cache.put(key,(result,dict(self.active_font_steps),dict(self.section_regions)))
        return result


    def _compute_best_layout(self, area: QRectF):
        candidates = []
        # Put long license keys at full width when that permits larger text.
        for separate_license in (False, True):
            lo, hi = 1.0, 180.0
            while hi - lo > 0.25:
                mid = (lo + hi) / 2
                if self.layout_for(mid, area, separate_license, {})[0]:
                    lo = mid
                else:
                    hi = mid
            size = max(1, int(lo))
            while size > 1 and not self.layout_for(size, area, separate_license, {})[0]:
                size -= 1
            _, blocks, measures = self.layout_for(size, area, separate_license, {})
            candidates.append((size, blocks, measures))
        base = max(candidates, key=lambda candidate: candidate[0])
        size=base[0]
        applied={}
        chosen=base
        for key,requested in self.font_steps.items():
            for step in range(requested,0,-1):
                trial={**applied,key:step}
                matches=[]
                for separate in (False,True):
                    fits,blocks,measures=self.layout_for(size,area,separate,trial)
                    if fits:matches.append((size,blocks,measures))
                if matches:
                    applied=trial;chosen=matches[0];break
        self.active_font_steps=applied
        self.section_regions={section.key:region for block in chosen[1]
                              for section,region in self.fixed_regions(block,chosen[2])}
        return chosen


    def fixed_regions(self, block, measures):
        pad, _, _, _, heading_h = measures
        # Base font is encoded by layout_for's icon measure; independent of last paint.
        base_size=measures[1]/.85
        heights=[heading_h+len(section.rows)*self.section_measures(base_size+self.active_font_steps.get(section.key,0),pad)[3]
                 for section in block.sections]
        spare=max(0,block.rect.height()-2*pad-sum(heights))/max(1,len(heights))
        y=block.rect.y()+pad;regions=[]
        for section,height in zip(block.sections,heights):
            height+=spare
            regions.append((section,QRectF(block.rect.x()+pad,y,block.rect.width()-2*pad,height)))
            y+=height
        return regions


    def section_fits(self, section, region, size, measures):
        heading_h = measures[4]
        if section.key == 'puertos' and self.ports.ports:
            lines, _ = self.port_lines(size,region.width())
            spacing=max(16,size*.7)
            if any(sum(w for _,w in line)+max(0,len(line)-1)*spacing>region.width()+.1 for line in lines):
                return False
            count=len(lines)+bool(self.expected_ports_text())
            if self.expected_ports_text() and QFontMetricsF(font(size)).horizontalAdvance(self.expected_ports_text())>region.width()+.1:return False
        else:
            if self.section_width(section,size)>region.width()+.1:
                return False
            count=len(section.rows)
        return heading_h+count*QFontMetricsF(font(size)).height() <= region.height()+.1


    def paintEvent(self, event):
        self.activation_rect=QRectF()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), BG)
        area, top_sn, bottom_sn, margin = self.frame_geometry()
        size, blocks, measures = self.best_layout(area)
        self.last_font_size, self.last_blocks = size, blocks
        self.last_text_rects = []
        self.paint_header(p,margin,52)
        self.paint_serials(p,top_sn,bottom_sn)
        self.paint_shutdown(p,bottom_sn)
        pad, icon, icon_gap, line_h, heading_h = measures
        self.registry_row_rect=QRectF();self.registry_row=None
        self.port_hit_rects=[];self.port_config_rect=QRectF()
        self.font_buttons=[]
        for block in blocks:
            p.setPen(QPen(BORDER,1));p.setBrush(CARD)
            p.drawRoundedRect(block.rect,10,10)
            for section, region in self.fixed_regions(block, measures):
                y=region.y()
                section_size=size+self.active_font_steps.get(section.key,0)
                heading_h=measures[4]
                count=len(section.rows)
                if section.key=='puertos' and self.ports.ports:
                    count=max(1,len(self.port_lines(section_size,region.width())[0]))+bool(self.expected_ports_text())
                line_h=min(self.section_measures(section_size,pad)[3],
                           (region.height()-heading_h)/max(1,count))
                section_metrics=(pad,icon,icon_gap,line_h,heading_h)
                if not self.photo_mode:
                    button=QRectF(block.rect.right()-pad-24-(220 if section.key=="puertos" else 0),y-1,24,24)
                    self.font_buttons.append((button,section.key))
                    p.setPen(QPen(BORDER,1));p.setBrush(QColor('#1b344a'))
                    p.drawRoundedRect(button,4,4);p.setPen(INK);p.setFont(font(20))
                    p.drawText(button,Qt.AlignmentFlag.AlignCenter,'+')
                if section.key=='licencia' and not self.photo_mode:
                    self.activation_rect=QRectF(block.rect.right()-pad-220,y,185,24)
                    p.setPen(QPen(BORDER,1));p.setBrush(QColor('#1b344a'));p.drawRoundedRect(self.activation_rect,4,4)
                    p.setFont(font(11));p.setPen(INK);p.drawText(self.activation_rect,Qt.AlignmentFlag.AlignCenter,self.activation.message)
                if section.key=='puertos':
                    self.paint_ports(p,block,y,section_size,section_metrics)
                    y+=heading_h+len(section.rows)*line_h
                    continue
                header_font=font(max(11,min(size*.55,18)))
                p.setFont(header_font);p.setPen(CYAN)
                first_icon=section.rows[0].icon if section.rows else 'info'
                draw_icon(p,first_icon,QRectF(block.rect.x()+pad,y+1,heading_h-3,heading_h-3),CYAN)
                p.drawText(QRectF(block.rect.x()+pad+heading_h+5,y,block.rect.width()-2*pad-heading_h-(225 if section.key=='licencia' and not self.photo_mode else 37),heading_h),
                           Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,section.title)
                y+=heading_h
                widths=self.section_columns(section,section_size)
                label_w=max((QFontMetricsF(font(section_size*.77,False)).horizontalAdvance(r.label+':')
                             for r in section.rows),default=0) if widths else None
                for row in section.rows:
                    rect=QRectF(block.rect.x()+pad,y,block.rect.width()-2*pad,line_h)
                    if rect.bottom()>region.bottom():rect.setBottom(region.bottom())
                    if row.editable_label:
                        self.registry_row_rect=rect;self.registry_row=row
                    self.paint_row(p,row,rect,section_size,widths,label_w)
                    y+=line_h
        self.photo_button_rect=QRectF()
        self.test_rects=[]
        self.paint_controls(p,margin)
        p.end()


    def paint_row(self,p,row,rect,size,columns=None,label_width=None):
        x=rect.x()
        if row.label:
            p.setFont(font(size*.77,False));p.setPen(MUTED)
            width=QFontMetricsF(p.font()).horizontalAdvance(row.label+':')
            p.drawText(QRectF(x,rect.y(),width,rect.height()),Qt.AlignmentFlag.AlignVCenter,row.label+':')
            x+=(label_width if label_width is not None else width)+size*.4
        parts=self.activation_parts(row)
        color=TONES.get(row.tone,INK)
        if parts:
            p.setFont(font(size));p.setPen(INK)
            width=QFontMetricsF(p.font()).horizontalAdvance(parts[0])
            p.drawText(QRectF(x,rect.y(),width,rect.height()),Qt.AlignmentFlag.AlignVCenter,parts[0])
            x+=width+size*.5
            p.setFont(font(size*.78));badge_w=QFontMetricsF(p.font()).horizontalAdvance(parts[1])+size*.65
            badge=QRectF(x,rect.y()+2,badge_w,rect.height()-4)
            p.setBrush(QColor('#15382d') if parts[1]=='ACTIVADO' else QColor('#40321e'))
            p.setPen(Qt.PenStyle.NoPen);p.drawRoundedRect(badge,6,6)
            p.setPen(color);p.drawText(badge,Qt.AlignmentFlag.AlignCenter,parts[1])
        else:
            p.setFont(font(size));p.setPen(color)
            segments=self.row_segments(row)
            if segments and columns:
                for i,segment in enumerate(segments):
                    p.drawText(QRectF(x,rect.y(),columns[i]+1,rect.height()),Qt.AlignmentFlag.AlignVCenter,segment)
                    x+=columns[i]
                    if i < len(segments)-1:
                        p.setPen(MUTED)
                        p.drawText(QRectF(x,rect.y(),size*.72,rect.height()),Qt.AlignmentFlag.AlignCenter,'|')
                        p.setPen(color)
                    x+=size*.72
            else:
                p.drawText(QRectF(x,rect.y(),rect.right()-x,rect.height()),Qt.AlignmentFlag.AlignVCenter,row.value)
        self.last_text_rects.append((QRectF(rect),row))


    def paint_serials(self,p,top,bottom):
        text='SN: '+str(self.serial_number())
        target=min(100,max(40,self.height()*.070))
        size=int(target)
        while size>1:
            f=font(size);f.setFamily('Consolas')
            metrics=QFontMetricsF(f)
            if metrics.horizontalAdvance(text)<=top.width()-340 and metrics.height()<=min(top.height(),bottom.height())-6:
                break
            size-=1
        self.last_sn_rects=[QRectF(top),QRectF(bottom)]
        self.last_sn_font_size=size
        f=font(size);f.setFamily('Consolas')
        p.setFont(f);p.setPen(INK)
        for rect in (top,bottom):
            p.drawText(rect,Qt.AlignmentFlag.AlignCenter,text)


    def paint_shutdown(self,p,bottom):
        self.shutdown_rect=QRectF()
        if self.photo_mode:return
        side=min(48,bottom.height()-6)
        self.shutdown_rect=QRectF(bottom.right()-side,bottom.center().y()-side/2,side,side)
        r=self.shutdown_rect
        p.save()
        hover=self.shutdown_hover
        # Sombra exterior y halo rojo por capas, sin imágenes ni recursos externos.
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(0,0,0,130))
        p.drawRoundedRect(r.translated(0,3),9,9)
        if hover:
            p.setBrush(Qt.BrushStyle.NoBrush)
            for spread,alpha in ((7,20),(5,35),(3,65)):
                p.setPen(QPen(QColor(255,45,65,alpha),3))
                p.drawRoundedRect(r.adjusted(-spread,-spread,spread,spread),10,10)
        gradient=QLinearGradient(r.topLeft(),r.bottomLeft())
        gradient.setColorAt(0,QColor('#b33b4b') if hover else QColor('#526174'))
        gradient.setColorAt(.48,QColor('#672332') if hover else QColor('#2b3545'))
        gradient.setColorAt(1,QColor('#36121c') if hover else QColor('#141d2a'))
        p.setBrush(gradient);p.setPen(QPen(QColor('#ff6174') if hover else QColor('#748499'),1))
        p.drawRoundedRect(r,8,8)
        # Texture brossée discrète, découpée dans la surface du bouton.
        p.save();clip=QPainterPath();clip.addRoundedRect(r.adjusted(1,1,-1,-1),7,7)
        p.setClipPath(clip)
        for offset in range(3,int(side)-2,3):
            p.setPen(QPen(QColor(255,255,255,16 if offset%2 else 8),1))
            p.drawLine(QPointF(r.left()+2,r.top()+offset),QPointF(r.right()-2,r.top()+offset-2))
        p.restore()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(255,255,255,60),1));p.drawRoundedRect(r.adjusted(2,2,-2,-2),6,6)
        p.setPen(QPen(QColor('#fff2f3') if hover else INK,2.6))
        circle=r.adjusted(side*.24,side*.24,-side*.24,-side*.24)
        p.drawArc(circle,130*16,280*16)
        p.drawLine(QPointF(r.center().x(),r.top()+side*.18),QPointF(r.center().x(),r.center().y()))
        p.restore()


    def paint_internet(self,p,rect):
        self.internet_rect=rect
        state=self.internet.state
        color=QColor('#ff6174') if self.internet_hover else QColor('#69f5a0') if state=='ok' else TONES['warning'] if state=='failed' else CYAN if state=='running' else MUTED
        p.save()
        if state=='ok':
            p.setPen(QPen(QColor('#235d3d'),5));p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect.adjusted(1,1,-1,-1),6,6)
        if self.internet_hover:
            p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(QColor(255,60,80,85),4))
            p.drawRoundedRect(rect.adjusted(-1,-1,1,1),6,6)
        p.setBrush(QColor('#53232e') if self.internet_hover else QColor('#163d2b') if state=='ok' else QColor('#1b2b3c'))
        p.setPen(QPen(color,1));p.drawRoundedRect(rect,5,5)
        # Monitor y conector Ethernet, como el indicador de red cableada de Windows.
        x,y=rect.x()+7,rect.center().y()
        p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(color,1.5))
        p.drawRoundedRect(QRectF(x,y-7,16,11),1,1)
        p.drawLine(QPointF(x+8,y+4),QPointF(x+8,y+8))
        p.drawLine(QPointF(x+3,y+8),QPointF(x+13,y+8))
        p.drawRect(QRectF(x+12,y,7,7))
        p.setFont(font(12));p.setPen(color)
        p.drawText(rect.adjusted(32,0,-25,0),Qt.AlignmentFlag.AlignVCenter,'Conexión a internet')
        if state=='ok':
            x,y=rect.right()-18,rect.center().y()
            p.setPen(QPen(QColor('#69f5a0'),2.3))
            p.drawLine(QPointF(x,y),QPointF(x+4,y+4));p.drawLine(QPointF(x+4,y+4),QPointF(x+12,y-5))
        p.restore()


    def paint_controls(self,p,margin):
        rect=QRectF(margin,self.height()-26,self.width()-2*margin,23)
        # Keep the inventory exactly centred below the lower SN at every width.
        gap=5
        inventory_width=128 if self.width()>=800 else 112
        photo_width=115 if self.width()>=800 else 100
        inventory=QRectF((self.width()-inventory_width)/2,rect.y(),inventory_width,22)
        left_width=min(660,inventory.left()-rect.left()-gap)
        left_modes=[item for item in self.available_test_modes() if item[0] not in ('puertos','inventario','avanzada')]
        first_count=sum(mode not in ('wifi','bluetooth') for mode,_ in left_modes)
        left_count=first_count if self.width()<800 else len(left_modes)
        right_inventory=QRectF(rect.right()-(112 if self.width()>=800 else 100),rect.y(),112 if self.width()>=800 else 100,22)
        widths=[(left_width-(left_count-1)*gap)/left_count]*len(left_modes)
        x=rect.x()
        for i,(mode,label) in enumerate(left_modes):
            if i==first_count and self.width()<800:x=rect.x()+165
            button=QRectF(x,rect.y()-(26 if i>=first_count and self.width()<800 else 0),widths[i],22)
            self.test_rects.append((mode,button))
            label=self.test_result_label(mode,label)
            active=self.manual_tests.mode==mode
            p.setPen(QPen(BORDER,1))
            p.setBrush(QColor('#234052') if active else QColor('#1b344a'))
            p.drawRoundedRect(button,4,4)
            text_size=10
            while text_size>8 and QFontMetricsF(font(text_size)).horizontalAdvance(label)>button.width()-6:text_size-=1
            p.setFont(font(text_size));p.setPen(self.test_result_color(mode))
            if mode=='pantalla':
                draw_icon(p,'screen',QRectF(button.x()+4,button.y()+4,14,14),INK)
                p.drawText(button.adjusted(16,0,0,0),Qt.AlignmentFlag.AlignCenter,self.test_result_label(mode,'Pantalla'))
            else:p.drawText(button,Qt.AlignmentFlag.AlignCenter,label)
            x+=widths[i]+gap
        for mode,label,button in (
                ('avanzada','Auditoría avanzada',QRectF(rect.x(),self.last_sn_rects[-1].center().y()+2,160,22)),):
            self.test_rects.append((mode,button))
            p.setPen(QPen(CYAN,1));p.setBrush(QColor('#234052') if self.manual_tests.mode==mode else QColor('#1b344a'))
            p.drawRoundedRect(button,4,4);p.setFont(font(11));p.setPen(self.test_result_color(mode))
            p.drawText(button,Qt.AlignmentFlag.AlignCenter,self.test_result_label(mode,label))
        if self.photo_mode:return
        self.test_rects.append(('puertos',inventory))
        p.setPen(QPen(CYAN,1));p.setBrush(QColor('#234052') if self.manual_tests.mode=='puertos' else QColor('#1b344a'))
        p.drawRoundedRect(inventory,4,4)
        # A summary sheet with three device rows: local vector icon.
        icon=QRectF(inventory.x()+7,inventory.y()+4,14,14)
        p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(INK,1))
        p.drawRoundedRect(icon,1,1)
        for dy in (4,7,10):
            p.drawLine(QPointF(icon.x()+3,icon.y()+dy),QPointF(icon.x()+4,icon.y()+dy))
            p.drawLine(QPointF(icon.x()+6,icon.y()+dy),QPointF(icon.right()-2,icon.y()+dy))
        p.setFont(font(10));p.setPen(self.test_result_color('puertos'));p.drawText(inventory.adjusted(24,0,0,0),Qt.AlignmentFlag.AlignCenter,self.test_result_label('puertos','Probar puertos'))
        self.test_rects.append(('inventario',right_inventory))
        p.setPen(QPen(BORDER,1));p.setBrush(QColor('#1b344a'));p.drawRoundedRect(right_inventory,4,4)
        p.setPen(INK);p.drawText(right_inventory,Qt.AlignmentFlag.AlignCenter,'Dispositivos')
        self.photo_button_rect=QRectF(right_inventory.left()-gap-photo_width,rect.y(),photo_width,22)
        p.setPen(QPen(CYAN if self.photo_blink else BORDER,1));p.setBrush(QColor('#28665e') if self.photo_blink else QColor('#1b344a'))
        p.drawRoundedRect(self.photo_button_rect,5,5)
        p.setFont(font(11));p.setPen(INK)
        p.drawText(self.photo_button_rect,Qt.AlignmentFlag.AlignCenter,'Modo foto · F8')


    def test_result_label(self,mode,label):
        result=self.ports.audit_result if mode=='puertos' else self.manual_tests.results.get(mode)
        return label+(' ✓ OK' if result=='OK' else ' ✕ F' if result=='F' else '')


    def test_result_color(self,mode):
        result=self.ports.audit_result if mode=='puertos' else self.manual_tests.results.get(mode)
        return QColor('#65e5a0') if result=='OK' else QColor('#ff4c61') if result=='F' else INK


    def empty_ports_text(self):
        return 'Sin tomas comprobadas · Pulsa Probar puertos e inserta dispositivos'


    def paint_ports(self, p, block, y, size, measures):
        pad, _, _, line_h, heading_h = measures
        x = block.rect.x() + pad
        width = block.rect.width() - 2 * pad
        header_font = font(max(11, min(size * 0.53, 18)))
        p.setFont(header_font)
        p.setPen(QColor("#8aefb5") if self.ports.audit_result=="OK" else QColor("#ff4c61") if self.ports.audit_result=="F" else CYAN)
        button_width = QFontMetricsF(header_font).horizontalAdvance('Modelos') + 18
        self.port_config_rect=QRectF() if self.photo_mode else QRectF(x+width-button_width-252,y-2,button_width,heading_h+3)
        p.drawText(QRectF(x,y,width-(button_width+264 if not self.photo_mode else 220),heading_h),
                   Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,self.ports.title)
        if not self.photo_mode:
            p.setPen(QPen(BORDER,1));p.setBrush(QColor('#1b344a'))
            p.drawRoundedRect(self.port_config_rect,5,5);p.setPen(INK)
            p.drawText(self.port_config_rect,Qt.AlignmentFlag.AlignCenter,'Modelos')
        self.paint_internet(p,QRectF(x+width-210,y-2,210,heading_h+3))
        y += heading_h
        if self.expected_ports_text():
            p.setFont(font(size));p.setPen(MUTED)
            base_rect=QRectF(x,y,width,line_h)
            p.drawText(base_rect,Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,self.expected_ports_text())
            self.last_text_rects.append((base_rect,Row('BASE DEL MODELO',self.expected_ports_text(),'info','info')));y+=line_h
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
                if not self.photo_mode:
                    self.port_hit_rects.append((rect,port))
                checked=self.ports.checked(port)
                color=QColor('#8aefb5') if checked else MUTED
                p.setPen(QPen(QColor('#285440') if checked else BORDER,1))
                p.setBrush(QColor('#15382b') if checked else QColor('#162638'))
                p.drawRoundedRect(rect.adjusted(0,2,0,-2),6,6)
                chip_pad=max(5,size*.20)
                box=QRectF(current_x+chip_pad,y+(line_h-checkbox)/2,checkbox,checkbox)
                p.setPen(QPen(color, 2))
                p.setBrush(QColor('#123d2b') if checked else QColor('#0b1524'))
                p.drawRoundedRect(box, 3, 3)
                if checked:
                    p.drawLine(QPointF(box.x() + checkbox * .20, box.y() + checkbox * .52),
                               QPointF(box.x() + checkbox * .43, box.y() + checkbox * .75))
                    p.drawLine(QPointF(box.x() + checkbox * .43, box.y() + checkbox * .75),
                               QPointF(box.x() + checkbox * .83, box.y() + checkbox * .25))
                icon_x = current_x + chip_pad + checkbox + inner_gap
                paint_port_icon(p, port.kind, QRectF(icon_x, y + (line_h-port_icon_size)/2,
                                                     port_icon_size, port_icon_size), color)
                p.setPen(color)
                text_x = icon_x + port_icon_size + inner_gap
                p.drawText(QRectF(text_x, y, item_width - (text_x-current_x)-chip_pad, line_h),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.ports.display(port))
                current_x += item_width + spacing
            y += line_h


    def paint_header(self, p, margin, header_h):
        self.refresh_rect=QRectF() if self.photo_mode else QRectF(self.width()-margin-48-8-130,7,130,26)
        title_size = 22 if self.width() >= 1100 else 17
        title_width=(self.refresh_rect.left()-margin-10) if not self.photo_mode else self.width()-2*margin-62
        while title_size>10 and QFontMetricsF(font(title_size)).horizontalAdvance('CARACTERÍSTICAS DEL EQUIPO')>title_width:title_size-=1
        p.setFont(font(title_size))
        p.setPen(INK)
        p.drawText(QRectF(margin, 8, title_width, 29),
                   Qt.AlignmentFlag.AlignVCenter, 'CARACTERÍSTICAS DEL EQUIPO')
        p.setFont(font(11, False))
        p.setPen(MUTED)
        p.drawText(QRectF(margin, 34, max(100,self.width()-2*margin-350), 18),
                   Qt.AlignmentFlag.AlignVCenter, QFontMetricsF(p.font()).elidedText(f'DEPARTAMENTO DE AUDITORÍA   |   {self.snapshot_time}',Qt.TextElideMode.ElideRight,int(max(100,self.width()-2*margin-350))))
        self.device_rect=QRectF(self.width()-margin-48,5,48,46)
        p.setBrush(QColor('#172a37'));p.setPen(QPen(BORDER,1))
        p.drawRoundedRect(self.device_rect,8,8)
        paint_device(p,self.current_device(),self.device_rect.adjusted(7,7,-7,-7),CYAN)
        if not self.photo_mode:
            busy=self.refresh_requested or bool(self.collector and self.collector.pending)
            p.setBrush(QColor('#172a37' if busy else '#1b344a'));p.setPen(QPen(BORDER,1));p.drawRoundedRect(self.refresh_rect,5,5)
            p.setFont(font(12));p.setPen(MUTED if busy or self.demo else CYAN)
            p.drawText(self.refresh_rect,Qt.AlignmentFlag.AlignCenter,'Actualizando…' if busy else '↻ Actualizar')
        # Keep collection incidents and demo data explicit without the former completion badge.
        badge,color=self.collection_badge()
        if self.reporter.running and not self.photo_mode:badge,color='GENERANDO INFORME · ESPERA ANTES DE SALIR',TONES['warning']
        if self.demo or badge!='DATOS RECOPILADOS':
            p.setFont(font(11));p.setPen(color)
            p.drawText(QRectF(self.width()-margin-340,35,280,16),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,badge)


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



"""Iconos locales de conectores, dibujados sin fuentes ni recursos externos."""
from functools import lru_cache
from PySide6.QtCore import QRectF, QPointF, Qt
from PySide6.QtGui import QIcon, QPainter, QPen, QPolygonF, QPixmap, QColor
from .ports import port_family


def paint_port_icon(p, kind, rect, color):
    p.save(); p.translate(rect.x(), rect.y()); p.scale(rect.width()/24, rect.height()/24)
    p.setPen(QPen(color, 1.5)); p.setBrush(Qt.BrushStyle.NoBrush)
    family = port_family(kind)
    if family in ('usb_a', 'usb_c'):
        p.drawRoundedRect(QRectF(2, 6, 20, 12), 6 if family == 'usb_c' else 1, 6 if family == 'usb_c' else 1)
        p.drawLine(6, 12, 18, 12)
        for x in (7, 10, 13, 16): p.drawLine(x, 9, x, 11)
    elif family in ('hdmi', 'displayport', 'vga', 'dvi', 'serial'):
        if family == 'displayport': points = [(2,5),(18,5),(22,9),(22,19),(2,19)]
        elif family == 'hdmi': points = [(2,6),(22,6),(19,18),(5,18)]
        else: points = [(2,5),(22,5),(20,19),(4,19)]
        p.drawPolygon(QPolygonF([QPointF(x,y) for x,y in points]))
        if family in ('vga','dvi','serial'):
            for x in (7,12,17):
                for y in (10,14): p.drawEllipse(QRectF(x-0.7,y-0.7,1.4,1.4))
        else: p.drawLine(6,11,18,11)
    elif family == 'network':
        p.drawPolygon(QPolygonF([QPointF(x,y) for x,y in [(2,4),(22,4),(22,18),(16,18),(16,21),(8,21),(8,18),(2,18)]]))
        for x in (6,9,12,15,18): p.drawLine(x,6,x,10)
    elif family == 'fiber':
        p.drawRect(QRectF(3,5,8,14)); p.drawRect(QRectF(13,5,8,14))
        p.drawEllipse(QRectF(5,9,4,4)); p.drawEllipse(QRectF(15,9,4,4))
    elif family in ('audio','power','round'):
        p.drawEllipse(QRectF(3,3,18,18)); p.drawEllipse(QRectF(8,8,8,8))
        if family == 'power': p.drawPoint(12,12)
        elif family == 'round':
            for x,y in ((8,7),(16,7),(7,13),(17,13)): p.drawPoint(x,y)
    elif family == 'card':
        p.drawPolygon(QPolygonF([QPointF(x,y) for x,y in [(4,2),(16,2),(21,7),(21,22),(4,22)]]))
        for x in (7,10,13,16): p.drawLine(x,5,x,10)
    else:
        p.drawRoundedRect(QRectF(4,8,16,12),2,2)
        p.drawLine(8,3,8,8);p.drawLine(16,3,16,8);p.drawLine(12,20,12,23)
    p.restore()


@lru_cache(maxsize=100)
def port_icon(kind):
    pixmap = QPixmap(32,32);pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap);painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    paint_port_icon(painter,kind,QRectF(2,2,28,28),QColor('#56dfd5'));painter.end()
    return QIcon(pixmap)

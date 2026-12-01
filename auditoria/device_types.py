"""Tipo de equipo orientativo y símbolos vectoriales editables por el técnico."""
from PySide6.QtCore import QRectF,Qt
from PySide6.QtGui import QPainter,QPen,QColor,QPixmap,QIcon

DEVICE_TYPES={'portatil':'Portátil','sobremesa':'Sobremesa','minipc':'Mini PC','tablet':'Tablet','movil':'Móvil'}


def infer_device(pc,chassis):
    types={n for c in chassis for n in (c.get('ChassisTypes') or [])}
    if 30 in types:return 'tablet'
    if 11 in types:return 'movil'
    if types & {8,9,10,14,31,32} or pc.get('PCSystemType')==2:return 'portatil'
    model=str(pc.get('Model') or '').casefold()
    if 35 in types or any(word in model for word in ('mini','micro','tiny','nuc')):return 'minipc'
    return 'sobremesa'


def paint_device(p,kind,rect,color):
    p.save();p.translate(rect.topLeft());p.scale(rect.width()/32,rect.height()/32)
    p.setPen(QPen(color,1.8));p.setBrush(Qt.BrushStyle.NoBrush)
    if kind=='portatil':
        p.drawRoundedRect(QRectF(5,5,22,17),2,2);p.drawLine(2,26,30,26)
        p.drawLine(5,22,2,26);p.drawLine(27,22,30,26)
    elif kind=='sobremesa':
        p.drawRoundedRect(QRectF(2,6,19,15),1,1);p.drawLine(11,21,11,26);p.drawLine(6,26,16,26)
        p.drawRoundedRect(QRectF(24,4,7,23),1,1);p.drawLine(26,8,29,8);p.drawPoint(27,23)
    elif kind=='minipc':
        p.drawRoundedRect(QRectF(3,8,26,17),3,3);p.drawLine(7,12,25,12)
        p.drawLine(8,20,12,20);p.drawPoint(24,20)
    else:
        r=QRectF(7 if kind=='tablet' else 10,2,18 if kind=='tablet' else 12,28)
        p.drawRoundedRect(r,3,3);p.drawLine(int(r.left()+3),6,int(r.right()-3),6);p.drawPoint(16,26)
    p.restore()


def device_icon(kind):
    pix=QPixmap(40,40);pix.fill(Qt.GlobalColor.transparent)
    p=QPainter(pix);p.setRenderHint(QPainter.RenderHint.Antialiasing)
    paint_device(p,kind,QRectF(2,2,36,36),QColor('#56dfd5'));p.end()
    return QIcon(pix)

import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from PySide6.QtCore import QRectF,Qt
from PySide6.QtGui import QFontMetricsF
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from auditoria.demo import sections
from auditoria.model import key_rows,Row
from auditoria.ui import AuditWindow,font

class LayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def check_layout(self,data,width,height):
        window=AuditWindow(data)
        window.resize(width,height)
        area=window.frame_geometry()[0]
        size,blocks,measures=window.best_layout(area)
        pad,icon,gap,line_h,heading_h=measures
        fm=QFontMetricsF(font(size))
        self.assertTrue(font(size).bold())
        for b in blocks:
            self.assertLessEqual(b.rect.right(),area.right()+0.1)
            self.assertLessEqual(b.rect.bottom(),area.bottom()+0.1)
            self.assertGreaterEqual(b.rect.x(),area.x())
            self.assertLessEqual(2*pad+len(b.rows)*line_h+len(b.sections)*heading_h,b.rect.height()+0.1)
            for section in b.sections:
                self.assertLessEqual(window.section_width(section,size)+2*pad,b.rect.width()+0.1)
        window.close()
        return size

    def test_common_resolutions(self):
        for laptop in (False,True):
            for w,h in ((1024,768),(1366,768),(1920,1080),(2560,1440)):
                with self.subTest(laptop=laptop,size=(w,h)):
                    self.assertGreaterEqual(self.check_layout(sections(laptop),w,h),16 if w==1024 else 17)

    def test_many_disks_long_serial_and_different_keys_fit(self):
        data=sections(True)
        data['licencia'].rows=[data['licencia'].rows[0]]+key_rows(
            'ABCDE-12345-FGHIJ-67890-KLMNO','PQRST-12345-UVWXY-67890-ZABCD','Win 10 RTM Professional OEM:DM')
        data['discos'].rows.extend(Row(f'DISCO {i}','SSD | OEM MODEL | 512 GB | SN: '+'X'*40,'disk') for i in range(3,7))
        self.check_layout(data,1366,768)

    def test_desktop_shows_screen_but_hides_battery(self):
        w=AuditWindow(sections(False))
        _,blocks,_=w.best_layout(QRectF(20,85,1326,640))
        keys=[s.key for b in blocks for s in b.sections]
        self.assertIn('pantalla',keys)
        self.assertNotIn('bateria',keys)
        w.close()

    def test_render_bold_without_clipping(self):
        w=AuditWindow(sections(True))
        w.resize(1366,768);w.show();self.app.processEvents()
        image=w.grab().toImage()
        self.assertEqual(w.windowTitle(), 'Características del equipo')
        self.assertEqual(image.width(),1366)
        self.assertGreaterEqual(w.last_font_size,18)
        self.assertNotEqual(image.pixelColor(5,5),image.pixelColor(25,int(w.frame_geometry()[0].top()+20)))
        QTest.keyClick(w, Qt.Key.Key_F11)
        self.app.processEvents()
        self.assertTrue(w.isFullScreen())
        QTest.keyClick(w, Qt.Key.Key_F11)
        self.app.processEvents()
        self.assertFalse(w.isFullScreen())
        QTest.keyClick(w, Qt.Key.Key_Escape)
        self.app.processEvents()
        self.assertFalse(w.isVisible())

    def test_collection_completed_is_neutral_even_when_windows_unactivated(self):
        from auditoria.ui import MUTED, TONES
        data = sections(False)
        data['licencia'].rows = [Row('WINDOWS', '11 Pro | SIN ACTIVAR', 'windows', 'warning')]
        w = AuditWindow(data)
        w.demo = False
        badge, color = w.collection_badge()
        self.assertEqual(badge, 'DATOS RECOPILADOS')
        self.assertEqual(color, MUTED)
        self.assertNotEqual(color, TONES['good'])
        w.close()

    def test_collection_error_stays_an_incident(self):
        from auditoria.ui import TONES
        data = sections(False)
        data['ram'].status = 'error'
        w = AuditWindow(data)
        w.demo = False
        badge, color = w.collection_badge()
        self.assertEqual(badge, 'LECTURA CON INCIDENCIAS')
        self.assertEqual(color, TONES['warning'])
        w.close()

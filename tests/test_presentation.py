import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from copy import deepcopy
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetricsF
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from auditoria.demo import sections
from auditoria.model import Row
from auditoria.presentation import compact_capacities,present_rows
from auditoria.ui import AuditWindow,font

class PresentationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.app=QApplication.instance() or QApplication([])

    def test_capacity_conversion_preserves_mwh_precision(self):
        self.assertEqual(compact_capacities('Actual: 47231 | Máx: 63119 | Diseño: 78590 mWh'),
                         'Restante: 47.231 Wh | Máxima: 63.119 Wh | Diseño: 78.59 Wh')
        self.assertEqual(compact_capacities('Capacidad relativa: 42'),'Capacidad relativa: 42')

    def test_compact_battery_preserves_source_and_health(self):
        data=sections(True); original=deepcopy(data['bateria'])
        shown=present_rows(data['bateria'])
        self.assertEqual(data['bateria'],original)
        self.assertEqual(sum(r.value.count('Salud estimada:') for r in shown),1)
        self.assertIn('Salud estimada:',shown[0].value)
        self.assertFalse(any(r.label=='SN' for r in present_rows(data['equipo'])))
        self.assertTrue(any(r.label=='SN' for r in data['equipo'].rows))

    def test_serial_bands_and_body_do_not_overlap_at_common_resolutions(self):
        for width,height in [(1024,768),(1366,768),(1920,1080)]:
            w=AuditWindow(sections(True));w.resize(width,height);w.show();self.app.processEvents()
            body,top,bottom,_=w.frame_geometry()
            self.assertLess(top.bottom(),body.top())
            self.assertLess(body.bottom(),bottom.top())
            self.assertEqual(top.center().x(),width/2)
            self.assertEqual(bottom.center().x(),width/2)
            self.assertEqual(w.last_sn_rects,[top,bottom])
            self.assertGreater(w.last_sn_font_size,w.last_font_size)
            self.assertEqual(w.serial_number(),'DEMO123')
            for block in w.last_blocks:
                self.assertLessEqual(block.rect.bottom(),body.bottom()+.1)
            w.close()

    def test_long_serial_fits_without_changing_data(self):
        data=sections(False)
        data['equipo'].rows=[Row('SN','X'*90)]
        w=AuditWindow(data);w.resize(1024,768);w.show();self.app.processEvents()
        f=font(w.last_sn_font_size);f.setFamily('Consolas')
        self.assertLessEqual(QFontMetricsF(f).horizontalAdvance('SN: '+'X'*90),w.last_sn_rects[0].width()-8)
        self.assertEqual(w.serial_number(),'X'*90)
        w.close()

    def test_photo_mode_hides_controls_keeps_data_and_returns_with_escape(self):
        w=AuditWindow(sections(True));w.resize(1366,768);w.show();self.app.processEvents()
        before=deepcopy(w.data); timestamp=w.snapshot_time
        self.assertFalse(w.port_config_rect.isEmpty())
        QTest.keyClick(w,Qt.Key.Key_F8);self.app.processEvents()
        self.assertTrue(w.photo_mode)
        self.assertTrue(w.port_config_rect.isEmpty())
        self.assertTrue(w.photo_button_rect.isEmpty())
        self.assertEqual(w.port_hit_rects,[])
        self.assertEqual(w.cursor().shape(),Qt.CursorShape.ArrowCursor)
        self.assertEqual(w.data,before)
        self.assertEqual(w.snapshot_time,timestamp)
        self.assertIn('DEMO',w.collection_badge()[0])
        QTest.keyClick(w,Qt.Key.Key_Escape);self.app.processEvents()
        self.assertFalse(w.photo_mode)
        self.assertTrue(w.isVisible())
        self.assertFalse(w.port_config_rect.isEmpty())
        w.close()

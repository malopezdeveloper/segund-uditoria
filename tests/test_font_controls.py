import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from auditoria.ui import AuditWindow
from auditoria.demo import sections

class FontControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.w=AuditWindow(sections(True));self.w.resize(1920,1080)
        self.w.show();self.app.processEvents()

    def tearDown(self):self.w.close()

    def test_all_sections_have_separate_controls(self):
        self.assertEqual({key for _,key in self.w.font_buttons},
                         {'equipo','licencia','bateria','pantalla','ram','discos','puertos'})

    def test_click_increases_ram_only_and_stops_before_overflow(self):
        base=self.w.last_font_size
        rect=next(r for r,k in self.w.font_buttons if k=='ram')
        QTest.mouseClick(self.w,Qt.MouseButton.LeftButton,pos=rect.center().toPoint())
        self.app.processEvents()
        self.assertEqual(self.w.active_font_steps,{'ram':2})
        self.assertEqual(self.w.last_font_size,base)
        for _ in range(40):self.w.increase_section_font('ram')
        self.app.processEvents()
        area=self.w.frame_geometry()[0]
        for block in self.w.last_blocks:
            self.assertLessEqual(block.rect.bottom(),area.bottom()+.1)
            for section in block.sections:
                size=base+self.w.active_font_steps.get(section.key,0)
                self.assertLessEqual(self.w.section_width(section,size),block.rect.width()-20+.1)

    def test_photo_hides_controls_stops_blink_preserves_sizes(self):
        self.w.increase_section_font('ram');self.app.processEvents()
        before=dict(self.w.active_font_steps)
        self.assertTrue(self.w.blink_timer.isActive())
        state=self.w.photo_blink;self.w.blink_photo_button()
        self.assertNotEqual(state,self.w.photo_blink)
        QTest.keyClick(self.w,Qt.Key.Key_F8);self.app.processEvents()
        self.assertEqual(self.w.font_buttons,[])
        self.assertFalse(self.w.blink_timer.isActive())
        self.assertEqual(self.w.active_font_steps,before)
        QTest.keyClick(self.w,Qt.Key.Key_F8);self.app.processEvents()
        self.assertEqual(len(self.w.font_buttons),7)
        self.assertTrue(self.w.blink_timer.isActive())

    def test_configure_and_plus_do_not_overlap(self):
        plus=next(r for r,k in self.w.font_buttons if k=='puertos')
        self.assertFalse(plus.intersects(self.w.port_config_rect))

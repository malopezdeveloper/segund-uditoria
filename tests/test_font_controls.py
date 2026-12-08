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
                         {'equipo','licencia','bateria','pantalla','ram','discos','puertos','entrada','webcam'})

    def test_click_increases_ram_only_and_stops_before_overflow(self):
        base=self.w.last_font_size
        rect=next(r for r,k in self.w.font_buttons if k=='ram')
        QTest.mouseClick(self.w,Qt.MouseButton.LeftButton,pos=rect.center().toPoint())
        self.app.processEvents()
        self.assertGreater(self.w.active_font_steps.get('ram',0),0)
        self.assertEqual(set(self.w.active_font_steps),{'ram'})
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
        self.assertEqual(len(self.w.font_buttons),9)
        self.assertTrue(self.w.blink_timer.isActive())

    def test_configure_and_plus_do_not_overlap(self):
        plus=next(r for r,k in self.w.font_buttons if k=='puertos')
        self.assertFalse(plus.intersects(self.w.port_config_rect))

    def test_increase_can_expand_its_card_without_shrinking_other_text(self):
        rectangles=[block.rect for block in self.w.last_blocks]
        base=self.w.last_font_size
        self.w.increase_section_font('ram');self.app.processEvents()
        self.assertGreater(self.w.active_font_steps.get('ram',0),0)
        self.assertEqual(self.w.last_font_size,base)
        old=next(r for r,b in zip(rectangles,self.w.last_blocks) if any(s.key=='ram' for s in b.sections))
        new=next(b.rect for b in self.w.last_blocks if any(s.key=='ram' for s in b.sections))
        self.assertGreaterEqual(new.height(),old.height())

    def test_repeated_clicks_use_local_space_without_overflow_or_moving_cards(self):
        self.w.ports.configure({'USB-A':2,'HDMI':1})
        self.w.update();self.app.processEvents()
        before=[block.rect for block in self.w.last_blocks]
        for key in ('equipo','ram','discos','puertos'):
            for _ in range(12):self.w.increase_section_font(key)
        self.app.processEvents()
        self.assertTrue(all(block.rect.bottom()<=self.w.frame_geometry()[0].bottom()+.1 for block in self.w.last_blocks))
        size=self.w.last_font_size
        measures=self.w.best_layout(self.w.frame_geometry()[0])[2]
        for block in self.w.last_blocks:
            for section,region in self.w.fixed_regions(block,measures):
                current=size+self.w.active_font_steps.get(section.key,0)
                self.assertTrue(self.w.section_fits(section,region,current,measures))
        for rect,row in self.w.last_text_rects:
            self.assertTrue(any(region.contains(rect) for region in self.w.section_regions.values()))

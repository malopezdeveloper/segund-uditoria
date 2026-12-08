import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from auditoria.optional_hardware import detect

class DetectionSummaryTests(unittest.TestCase):
    def test_only_present_microphone_endpoints_and_keyboards(self):
        class Provider:
            def query(self,q):
                if 'Win32_PnPEntity' not in q:return []
                return [dict(Name='Teclado HID',PNPClass='Keyboard'),dict(Name='Teclado HID',PNPClass='Keyboard'),
                        dict(Name='Micrófono (Realtek)',PNPClass='AudioEndpoint'),
                        dict(Name='Altavoces Realtek',PNPClass='AudioEndpoint'),
                        dict(Name='Speakers desconectados',PNPClass='AudioEndpoint',Present=False),
                        dict(Name='Speaker controller',PNPClass='Media'),
                        dict(Name='HDMI Output',PNPClass='AudioEndpoint'),
                        dict(Name='Microphone antiguo',PNPClass='AudioEndpoint',ConfigManagerErrorCode=45),
                        dict(Name='Controlador Microphone',PNPClass='Media'),
                        dict(Name='Precision Touchpad',PNPClass='Mouse')]
        state=detect(Provider())
        self.assertEqual(state['microphones'],['Micrófono (Realtek)'])
        self.assertEqual(state['speakers'],['Altavoces Realtek'])
        self.assertEqual(state['keyboards'],['Teclado HID'])
        self.assertEqual(state['touchpads'],['Precision Touchpad'])

class MainSummaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])

    def test_summary_is_left_compact_and_does_not_invent_optional_devices(self):
        from auditoria.demo import sections
        from auditoria.ui import AuditWindow
        from auditoria.model import Row
        w=AuditWindow(sections(False));w.resize(1366,768)
        try:
            w.optional_state.update(keyboards=['Teclado USB'],microphones=['Micrófono USB'],touchpads=[],touchpad=False)
            w.data['pantalla'].rows=[Row('PANTALLA '+str(i),'1920 × 1080','screen') for i in range(1,5)]
            w.show();self.app.processEvents()
            self.assertEqual([r.label for r in w.visible(['entrada'])[0].rows],['MICRÓFONO','ALTAVOCES','TECLADO'])
            self.assertEqual(len(w.visible(['pantalla'])[0].rows),2)
            self.assertEqual(len(w.data['pantalla'].rows),4)  # Compact display keeps original facts.
            left={s.key for s in w.last_blocks[0].sections}
            self.assertTrue({'pantalla','ram'}<=left)
            right={s.key for s in w.last_blocks[1].sections}
            self.assertIn('entrada',right);self.assertNotIn('ram',right)
            w.optional_state.update(touchpad=True,touchpads=['USB Trackpad'])
            self.assertEqual(w.visible(['entrada'])[0].rows[-1].label,'TOUCHPAD')
            from auditoria.audit_context import window_context
            self.assertIn('entrada',[s['key'] for s in window_context(w)['sections']])
            w.photo_mode=True;w.update();self.app.processEvents()
            self.assertEqual(w.font_buttons,[])
        finally:w.close()

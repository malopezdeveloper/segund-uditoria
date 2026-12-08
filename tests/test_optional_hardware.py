import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from auditoria.optional_hardware import touchpad_record,detect,resolve

class OptionalRuleTests(unittest.TestCase):
    def test_generic_mouse_and_touchscreen_are_not_touchpads(self):
        for row in ({'Name':'HID-compliant mouse','PointingType':3},{'Name':'Mouse PS/2','PointingType':2},{'Name':'ELAN Touch Screen','PointingType':8,'CompatibleID':['HID_DEVICE_UP:000D_U:0004']}):
            self.assertFalse(touchpad_record(row))
        self.assertTrue(touchpad_record({'Name':'Dispositivo HID','CompatibleID':['HID_DEVICE_UP:000D_U:0005']}))
        self.assertTrue(touchpad_record({'Name':'Synaptics TouchPad','ConfigManagerErrorCode':22}))
        self.assertTrue(touchpad_record({'PointingType':7}))
        self.assertFalse(touchpad_record({'PointingType':7,'Present':False}))
        self.assertFalse(touchpad_record({'Name':'Touchpad','ConfigManagerErrorCode':45}))

    def test_query_failure_is_unknown_not_confirmed_absence(self):
        class Provider:
            def query(self,q):raise RuntimeError('WMI sin datos')
        state=detect(Provider())
        self.assertIsNone(state['touchpad']);self.assertIsNone(state['battery']);self.assertEqual(len(state['errors']),3)

    def test_positive_evidence_survives_partial_failure(self):
        class Provider:
            def query(self,q):
                if 'Win32_PointingDevice' in q:return [{'Name':'USB Trackpad'}]
                if 'Win32_Battery' in q:return []
                raise RuntimeError('PnP no disponible')
        self.assertTrue(detect(Provider())['touchpad'])

    def test_desktop_mini_and_laptop_are_not_touchpad_evidence(self):
        raw={'touchpad':False,'battery':False,'external_power':None,'pending':False}
        self.assertFalse(resolve(raw,'sobremesa')['external_power'])
        mini=resolve(raw,'minipc');self.assertTrue(mini['external_power']);self.assertFalse(mini['battery']);self.assertFalse(mini['touchpad'])
        self.assertFalse(resolve(raw,'portatil')['touchpad'])
        self.assertFalse(resolve({**raw,'external_power':True},'sobremesa')['external_power'])
        override=resolve(raw,'sobremesa',overrides={'external_power':True});self.assertTrue(override['external_power']);self.assertTrue(override['power_override'])

class OptionalInterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])

    def make(self,device,raw):
        from auditoria.demo import sections
        from auditoria.ui import AuditWindow
        w=AuditWindow(sections(False));w.set_device_type(device);w.optional_state=dict(raw);w.resize(1366,768);w.show();self.app.processEvents();return w

    def test_desktop_hides_touchpad_and_power_but_usb_touchpad_enables_it(self):
        w=self.make('sobremesa',{'touchpad':False,'battery':False,'external_power':None,'pending':False})
        try:
            self.assertNotIn('touchpad',dict(w.test_rects));self.assertEqual(w.visible(['bateria']),[])
            w.optional_state['touchpad']=True;w.update();self.app.processEvents()
            self.assertIn('touchpad',dict(w.test_rects))
            from auditoria.audit_context import window_context
            self.assertTrue(window_context(w)['optional']['touchpad'])
            w.optional_state['touchpad']=False;w.update();self.app.processEvents()
            self.assertNotIn('touchpad',dict(w.test_rects))
        finally:w.close()

    def test_mini_shows_external_power_without_battery_claims(self):
        w=self.make('minipc',{'touchpad':False,'battery':False,'external_power':None,'pending':False})
        try:
            section=w.visible(['bateria'])[0]
            self.assertEqual(section.title,'CARGADOR');self.assertNotIn('%',' '.join(r.value for r in section.rows))
            from auditoria.audit_context import window_context
            flags=window_context(w)['optional'];self.assertFalse(flags['battery']);self.assertTrue(flags['external_power'])
        finally:w.close()

    def test_manual_presence_correction_is_explicit_and_session_only(self):
        w=self.make('sobremesa',{'touchpad':None,'battery':False,'external_power':None,'pending':True})
        try:
            w.set_optional_override('touchpad',True);w.update();self.app.processEvents()
            flags=w.optional_hardware();self.assertTrue(flags['touchpad']);self.assertFalse(flags['pending'])
            self.assertIn('touchpad',dict(w.test_rects))
            w.set_optional_override('touchpad',None);w.update();self.app.processEvents()
            self.assertNotIn('touchpad',dict(w.test_rects));self.assertIsNone(w.optional_state['touchpad'])
        finally:w.close()

import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import base64
import json
from copy import deepcopy
import unittest
from PySide6.QtWidgets import QApplication
from auditoria.audit_context import encode_context,window_context,MAX_CONTEXT_BYTES
from auditoria.demo import sections
from auditoria.ui import AuditWindow
from auditoria.model import Row
from auditoria.manual_tests import command

class AuditContextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def test_on_screen_values_and_manual_ports_survive_unicode_transport(self):
        w=AuditWindow(sections(True))
        try:
            w.ports.configure({'USB-A':2,'HDMI':1});w.ports.toggle(w.ports.ports[0]);w.internet.state='ok'
            context=window_context(w)
            decoded=json.loads(base64.b64decode(encode_context(context)))
            self.assertEqual(decoded,context);self.assertEqual(context['serial'],'DEMO123')
            ports=next(s for s in context['sections'] if s['key']=='puertos')
            self.assertEqual(ports['rows'][0]['value'],'Desmarcado')
            self.assertTrue(any(r['value']=='Respuesta recibida' for r in ports['rows']))
            self.assertIn('webcam',{s['key'] for s in context['sections']})
        finally:w.close()

    def test_manual_licence_label_is_transferred_without_mutating_source(self):
        w=AuditWindow(sections(False))
        try:
            key='ABCDE-12345-FGHIJ-67890-KLMNO'
            w.data['licencia'].rows=[Row('CLAVE REGISTRO',key,'key','normal',True)]
            w.registry_label='CMAR';w.registry_label_key=key
            before=deepcopy(w.data)
            context=window_context(w)
            licence=next(s for s in context['sections'] if s['key']=='licencia')
            self.assertIn('CMAR',licence['rows'][0]['label']);self.assertEqual(licence['rows'][0]['value'],key)
            self.assertEqual(w.data,before)
            executable,args=command('avanzada','C:/snapshoot/SN.log','test')
            self.assertNotIn(key,str(args));self.assertNotIn(key,executable)
        finally:w.close()

    def test_hidden_battery_is_not_invented_for_desktop(self):
        w=AuditWindow(sections(False))
        try:
            context=window_context(w)
            self.assertNotIn('bateria',{s['key'] for s in context['sections']})
        finally:w.close()

    def test_payload_limit_prevents_unbounded_context(self):
        with self.assertRaises(ValueError):encode_context({'value':'x'*(MAX_CONTEXT_BYTES+1)})

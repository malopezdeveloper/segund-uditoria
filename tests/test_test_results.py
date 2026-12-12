import base64
import json
import unittest
from auditoria.test_results import decode_result

class TestResultsTests(unittest.TestCase):
    def packet(self,method='automatic'):
        return b'AUDIT_RESULT:'+base64.b64encode(json.dumps({'version':1,'test':'wifi','verdict':'OK','method':method,'evidence':'enlace comprobado','recorded_utc':'2026-12-12T12:00:00Z'}).encode())
    def test_origins_are_preserved(self):
        for method in ('manual','automatic'):
            value=decode_result(self.packet(method));self.assertEqual(value.method,method);self.assertEqual(value.document()['verdict'],'OK')
    def test_windows_line_endings(self):
        self.assertEqual(decode_result(self.packet()+b'\r\n').method,'automatic')

    def test_unrelated_or_invalid_packets(self):
        self.assertIsNone(decode_result(b'AUDIT_PORTS:irrelevant'))
        with self.assertRaises(ValueError):decode_result(self.packet('invented'))
        with self.assertRaises(ValueError):decode_result(b'AUDIT_RESULT:'+b'a'*17000)

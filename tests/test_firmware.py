import io
import logging
import struct
import unittest
from unittest.mock import patch
from auditoria.firmware import parse_msdm,recover_oem
from auditoria.diagnostics import SafeFormatter,error_details
from auditoria.windows import licensing

KEY='ABCDE-12345-FGHIJ-67890-KLMNO'


def msdm(key=KEY):
    data=bytearray(56+len(key));data[:4]=b'MSDM'
    struct.pack_into('<I',data,4,len(data));data[8]=1
    struct.pack_into('<IIIII',data,36,1,0,1,0,len(key))
    data[56:]=key.encode('ascii');data[9]=(-sum(data)) & 255
    return bytes(data)


class FirmwareTests(unittest.TestCase):
    def test_valid_table_and_reject_corruption_truncation_or_wrong_signature(self):
        data=msdm();self.assertEqual(parse_msdm(data),KEY)
        corrupt=bytearray(data);corrupt[-1]^=1
        for invalid in [b'',data[:55],b'BAD!'+data[4:],bytes(corrupt),msdm('SHORT')]:
            with self.assertRaises((ValueError,UnicodeError)):parse_msdm(invalid)

    def test_empty_wmi_recovers_from_acpi(self):
        class Provider:
            def query(self,q):return [{'OA3xOriginalProductKey':''}]
        result=recover_oem(Provider(),lambda:msdm())
        self.assertEqual(result.key,KEY)
        self.assertEqual(result.source,'ACPI/MSDM')
        self.assertEqual(result.wmi_state,'empty')

    def test_primary_property_error_retries_class_and_description_error_does_not_lose_key(self):
        queries=[]
        class Provider:
            def query(self,q):
                queries.append(q)
                if 'SELECT *' in q:return [{'OA3xOriginalProductKey':KEY}]
                raise PermissionError('Property unavailable')
        with patch('auditoria.firmware.read_msdm_native') as native:
            result=recover_oem(Provider())
            native.assert_not_called()
        self.assertEqual(result.key,KEY)
        self.assertEqual(result.source,'WMI')
        self.assertEqual(len(queries),3)

    def test_read_error_and_absence_distinguished(self):
        class Empty:
            def query(self,q):return []
        absent=OSError('MSDM no expuesta');absent.winerror=1168
        def no_table():raise absent
        result=recover_oem(Empty(),no_table)
        self.assertEqual(result.state,'not_recovered')
        self.assertEqual(result.msdm_state,'not_exposed')
        def denied():raise PermissionError('Access denied')
        result=recover_oem(Empty(),denied)
        self.assertEqual(result.state,'error')
        self.assertIn('ERROR DE LECTURA',result.unavailable_text)

    def test_invalid_key_tries_fallback_and_invalid_firmware_does_not_become_oem(self):
        class Provider:
            def query(self,q):return [{'OA3xOriginalProductKey':'bad'}]
        result=recover_oem(Provider(),lambda:msdm('SHORT'))
        self.assertIsNone(result.key)
        self.assertEqual(result.state,'invalid')

    def test_native_call_uses_correct_acpi_provider_and_msdm_table_id(self):
        import ctypes
        from types import SimpleNamespace
        from auditoria.firmware import read_msdm_native
        data=msdm();calls=[]
        def api(provider,table,buffer,size):
            calls.append((provider,table,size))
            if buffer is not None:ctypes.memmove(buffer,data,len(data))
            return len(data)
        library=SimpleNamespace(GetSystemFirmwareTable=api)
        with patch('auditoria.firmware.sys.platform','win32'),patch.object(ctypes,'WinDLL',return_value=library,create=True):
            self.assertEqual(read_msdm_native(),data)
        self.assertEqual(calls,[(0x41435049,int.from_bytes(b'MSDM','little'),0),
                                (0x41435049,int.from_bytes(b'MSDM','little'),len(data))])

    def test_logging_redacts_key_from_exception_and_traceback(self):
        output=io.StringIO();handler=logging.StreamHandler(output);handler.setFormatter(SafeFormatter('%(message)s'))
        logger=logging.getLogger('test.oem.redact');logger.addHandler(handler);logger.setLevel(logging.INFO)
        try:
            try:raise RuntimeError('No volcar '+KEY)
            except RuntimeError as exc:
                logger.exception('Error %s',error_details(exc))
        finally:logger.removeHandler(handler)
        self.assertNotIn(KEY,output.getvalue())
        self.assertIn('[CLAVE OCULTA]',output.getvalue())
        self.assertIn('RuntimeError',output.getvalue())

    def test_license_ui_recovers_oem_without_changing_activation(self):
        class Provider:
            def optional(self,q,*args):
                if 'OperatingSystem' in q:return [{'Caption':'Windows 11 Pro'}]
                return [{'LicenseStatus':5,'PartialProductKey':'KLMNO','Description':'Windows, OEM_DM channel'}]
            def query(self,q):return [{'OA3xOriginalProductKey':''}]
        with patch('auditoria.firmware.read_msdm_native',return_value=msdm()),patch('auditoria.windows.read_registry_key',return_value=None):
            section=licensing(Provider())[0]
        self.assertTrue(any(row.value==KEY for row in section.rows))
        self.assertIn('SIN ACTIVAR',section.rows[0].value)
        self.assertEqual(section.metadata['oem_source'],'ACPI/MSDM')

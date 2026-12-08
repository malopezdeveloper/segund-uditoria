import struct
import unittest
from unittest.mock import patch
from auditoria.smbios_ports import parse_table,parse_raw,read_connectors,kind_for
from auditoria.port_detection import propose_ports


def entry(handle,name,external=0xFF,port=0x1C,internal='J1'):
    strings=[internal,name]
    return struct.pack('<BBHBBBBB',8,9,handle,1,0,2,external,port)+b'\0'.join(s.encode() for s in strings)+b'\0\0'


def raw(table):return bytes([0,3,7,0])+struct.pack('<I',len(table))+table


class SmbiosTests(unittest.TestCase):
    def test_decodes_external_physical_ports_and_keeps_internal_out(self):
        table=entry(1,'HDMI')+entry(2,'DisplayPort')+entry(3,'USB-C',0x23,0x10)+entry(4,'INTERNAL HEADER',0,0x1C)
        result=parse_raw(raw(table))
        self.assertEqual(result['version'],'3.7');self.assertEqual(result['errors'],[])
        self.assertEqual([r['kind'] for r in result['records']],['HDMI','DisplayPort','USB-C',None])
        self.assertEqual(result['records'][0]['internal'],'J1')
        self.assertEqual(result['records'][0]['external'],'HDMI')

    def test_no_model_lookup_or_gpu_guess_and_cim_is_not_raw_enum(self):
        self.assertEqual(kind_for('',0x23,0x10),'USB-C')
        self.assertEqual(kind_for('DP1',0xFF,0x1C),'DisplayPort')
        self.assertEqual(kind_for('USB-B',0x12,0x10),'USB-B')
        self.assertEqual(kind_for('VIDEO',0xFF,0x1C),'Vídeo (tipo N/D)')
        self.assertEqual(kind_for('P1',0x0B,0x1F),'RJ45')
        self.assertIsNone(kind_for('HDMI',0,0x1C))
        self.assertEqual(kind_for('USB-C DisplayPort',0x23,0x10),'USB-C')
        records=parse_table(entry(1,'HDMI'))['records']
        proposal=propose_ports([{'Tag':'WMI1','ExternalReferenceDesignator':'HDMI'},{'Tag':'WMI2','ExternalReferenceDesignator':'HDMI'}],[],[],[],[],firmware_records=records)
        self.assertEqual(proposal['counts'],{'HDMI':1})
        self.assertIn('SMBIOS directo',str(proposal['sources']))

    def test_duplicate_handle_not_counted_but_two_distinct_ports_same_name_are(self):
        table=entry(1,'HDMI')+entry(1,'HDMI')+entry(2,'HDMI')
        result=parse_table(table)
        self.assertEqual(len(result['records']),2);self.assertEqual(len(result['errors']),1)

    def test_truncation_strings_and_short_structures_do_not_crash_or_invent(self):
        for table in (b'\x08',b'\x08\x02\x01\0',entry(1,'HDMI')[:-1],bytes([8,4,0,0,0,0])):
            with self.subTest(table=table):self.assertTrue(parse_table(table)['errors'])
        partial=parse_table(entry(1,'HDMI')+b'\x08')
        self.assertEqual(len(partial['records']),1);self.assertTrue(partial['errors'])
        for data in (b'',bytes([0,3,0,0])+struct.pack('<I',999)):
            with self.assertRaises(ValueError):parse_raw(data)

    def test_end_marker_and_no_type8_is_not_absence_of_hdmi(self):
        result=parse_table(bytes([127,4,0,0,0,0])+entry(2,'HDMI'))
        self.assertEqual(result['records'],[])
        self.assertEqual(propose_ports([],[],[],[],[],firmware_records=[])['counts'],{})

    def test_native_first_wmi_raw_fallback_and_error_logging(self):
        class Provider:
            def query(self,*args):return [{'SMBiosData':entry(1,'HDMI')}]
        with patch('auditoria.smbios_ports.native_raw',return_value=raw(entry(1,'HDMI'))):
            result=read_connectors(Provider());self.assertEqual(result['source'],'GetSystemFirmwareTable/RSMB')
        with patch('auditoria.smbios_ports.native_raw',side_effect=OSError('denegado')),self.assertLogs('auditoria.smbios_ports') as logs:
            result=read_connectors(Provider());self.assertEqual(result['source'],'MSSmBios_RawSMBiosTables')
        self.assertTrue(any('denegado' in line for line in logs.output))
        class Broken:
            def query(self,*args):raise RuntimeError('WMI falló')
        with patch('auditoria.smbios_ports.native_raw',side_effect=OSError('RSMB')),self.assertLogs('auditoria.smbios_ports'):
            result=read_connectors(Broken());self.assertEqual(result['records'],[]);self.assertEqual(len(result['errors']),2)

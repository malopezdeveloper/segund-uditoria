import base64
import json
import unittest
from auditoria.port_verification import decode_port_packet,PREFIX
from auditoria.ports import PortChecklist

def encoded(ports,**kwargs):
    return PREFIX+base64.b64encode(json.dumps({'ports':ports,**kwargs}).encode())

def record(label='USB-A 1',kind='USB-A',verified=False):
    return {'label':label,'kind':kind,'verified':verified,'evidence':'Prueba'}

class VerificationProtocolTests(unittest.TestCase):
    def test_inventory_default_checks_do_not_become_verified(self):
        from auditoria.audit_context import window_context
        from auditoria.demo import sections
        from auditoria.ui import AuditWindow
        from PySide6.QtWidgets import QApplication
        app=QApplication.instance() or QApplication([])
        w=AuditWindow(sections(False))
        try:
            w.ports.configure({'USB-A':2})
            self.assertFalse(any(w.ports.checked(p) for p in w.ports.ports))
            self.assertFalse(any(p['verified'] for p in window_context(w)['ports']))
            packet=decode_port_packet(encoded([record(),record('USB-A 2')]),{'USB-A 1':'USB-A','USB-A 2':'USB-A'})
            w.apply_port_verification(packet)
            self.assertFalse(any(w.ports.checked(p) for p in w.ports.ports))
            packet['USB-A 1']['verified']=True;w.apply_port_verification(packet)
            self.assertTrue(w.ports.checked(w.ports.ports[0]));self.assertFalse(w.ports.checked(w.ports.ports[1]))
            self.assertTrue(window_context(w)['ports'][0]['verified'])
        finally:w.close()

    def test_stale_duplicate_or_invalid_results_never_mark_ports(self):
        for rows in ([record('HDMI 1','HDMI')],[record(verified='true')],[record(),record()],[record(kind='USB-C')]):
            with self.assertRaises(ValueError):decode_port_packet(encoded(rows),{'USB-A 1':'USB-A'})
        self.assertIsNone(decode_port_packet(b'Ordinary diagnostic output',{}))
        with self.assertRaises(ValueError):decode_port_packet(PREFIX+b'not base64',{})

    def test_completion_claim_does_not_override_each_port(self):
        packet=decode_port_packet(encoded([record()],complete=True),{'USB-A 1':'USB-A'})
        self.assertFalse(packet['USB-A 1']['verified'])

    def test_configuration_changes_leave_new_ports_pending(self):
        ports=PortChecklist();ports.configure({'HDMI':1})
        ports.verification={'HDMI 1':record('HDMI 1','HDMI',True)}
        ports.configure({'HDMI':2})
        self.assertTrue(ports.checked(ports.ports[0]));self.assertFalse(ports.checked(ports.ports[1]))
        ports.toggle(ports.ports[1]);self.assertTrue(ports.checked(ports.ports[1]))

    def test_explicit_verdict_is_separate_from_socket_coverage(self):
        rows,verdict=decode_port_packet(encoded([record()],verdict='F'),{'USB-A 1':'USB-A'},with_verdict=True)
        self.assertEqual(verdict,'F');self.assertFalse(rows['USB-A 1']['verified'])
        with self.assertRaises(ValueError):decode_port_packet(encoded([record()],verdict='AUTOPASS'),{'USB-A 1':'USB-A'})
        with self.assertRaises(ValueError):decode_port_packet(PREFIX+base64.b64encode(b'[]'),{})

    def test_stale_global_verdict_never_applies_after_inventory_change(self):
        from auditoria.demo import sections
        from auditoria.ui import AuditWindow
        from PySide6.QtWidgets import QApplication
        app=QApplication.instance() or QApplication([])
        w=AuditWindow(sections(False))
        try:
            w.ports.configure({'USB-A':1})
            packet={'USB-A 1':record(verified=True)};w.apply_port_verification(packet)
            self.assertEqual(w.ports.audit_result,'OK')
            w.ports.configure({'USB-A':2})
            w.apply_port_verification(packet);w.apply_port_verdict('OK')
            self.assertIsNone(w.ports.audit_result)
        finally:w.close()

    def test_socket_metadata_survives_helper_and_snapshot_without_numbering_the_display(self):
        from auditoria.demo import sections
        from auditoria.ui import AuditWindow
        from auditoria.audit_context import window_context
        from PySide6.QtWidgets import QApplication
        app=QApplication.instance() or QApplication([])
        w=AuditWindow(sections(False))
        try:
            w.ports.configure({'USB-A':1})
            port=record(verified=True);port.update(display='USB',socket='USB:socket-a',location='USB:location-a')
            packet=decode_port_packet(encoded([port]),{'USB-A 1':'USB-A'})
            w.apply_port_verification(packet)
            self.assertEqual(w.ports.display(w.ports.ports[0]),'USB')
            context=window_context(w)
            self.assertEqual(context['ports'][0]['socket'],'USB:socket-a')
            self.assertEqual(context['ports'][0]['location'],'USB:location-a')
            self.assertEqual(context['ports'][0]['label'],'USB-A 1') # Internal protocol identity remains stable.
        finally:w.close()

    def test_same_socket_cannot_be_reported_as_two_verified_ports(self):
        a=record(verified=True);b=record('USB-A 2',verified=True)
        a['socket']=b['socket']='USB:same-take'
        with self.assertRaises(ValueError):decode_port_packet(encoded([a,b]),{'USB-A 1':'USB-A','USB-A 2':'USB-A'})

class EditedInventoryTests(unittest.TestCase):
    def test_explicit_correction_is_bounded_and_new_ports_are_pending(self):
        rows=[record('HDMI 1','HDMI',True),record('USB-A 1','USB-A')]
        packet=encoded(rows,inventory_edited=True)
        with self.assertRaises(ValueError):decode_port_packet(packet,{'DisplayPort 1':'DisplayPort'})
        result,verdict,edited=decode_port_packet(packet,{},with_inventory=True)
        self.assertTrue(edited);self.assertFalse(result['USB-A 1']['verified'])
        for invalid in ([record('HDMI 2','HDMI')],[record('USB-A 1','USB-A')]*2):
            with self.assertRaises(ValueError):decode_port_packet(encoded(invalid,inventory_edited=True),{},with_inventory=True)
        from auditoria.demo import sections
        from auditoria.ui import AuditWindow
        from PySide6.QtWidgets import QApplication
        app=QApplication.instance() or QApplication([]);w=AuditWindow(sections(False))
        try:
            w.ports.configure({'HDMI':3,'DisplayPort':6})
            w.adopt_port_inventory(result);w.apply_port_verification(result)
            self.assertEqual(w.ports.counts['HDMI'],1);self.assertEqual(w.ports.counts['DisplayPort'],0)
            self.assertTrue(w.ports.reviewed);self.assertIsNone(w.ports.audit_result)
        finally:w.close()

class DiscoveryPacketTests(unittest.TestCase):
    def test_only_verified_stable_socket_is_accepted_in_insertion_mode(self):
        p=record(verified=True);p.update(stable_socket=True,socket='USB:canonical',location='USB:location')
        result,verdict,edited=decode_port_packet(encoded([p],inventory_edited=True,discovery_only=True),{},with_inventory=True)
        self.assertTrue(result['USB-A 1']['stable_socket']);self.assertTrue(edited)
        for update in ({'verified':False},{'stable_socket':False},{'socket':None}):
            with self.assertRaises(ValueError):decode_port_packet(encoded([{**p,**update}],inventory_edited=True,discovery_only=True),{},with_inventory=True)
        self.assertEqual(decode_port_packet(encoded([],inventory_edited=True,discovery_only=True),{},with_inventory=True)[0],{})

    def test_socket_metadata_survives_frontend_and_snapshot_for_reopening(self):
        from auditoria.demo import sections
        from auditoria.ui import AuditWindow
        from auditoria.audit_context import window_context
        from PySide6.QtWidgets import QApplication
        app=QApplication.instance() or QApplication([]);w=AuditWindow(sections(False))
        try:
            p=record(verified=True);p.update(stable_socket=True,socket='USB:canonical',location='USB:location')
            packet={'USB-A 1':p};w.adopt_port_inventory(packet);w.apply_port_verification(packet)
            saved=window_context(w)
            self.assertTrue(saved['port_discovery_only']);self.assertTrue(saved['ports'][0]['stable_socket'])
            self.assertEqual(saved['ports'][0]['socket'],'USB:canonical')
        finally:w.close()

    def test_two_aliases_of_one_physical_location_cannot_be_counted_twice(self):
        a=record(verified=True);a.update(stable_socket=True,socket='USB:a',location='USB:same')
        b={**a,'label':'USB-A 2','socket':'USB:b'}
        with self.assertRaises(ValueError):decode_port_packet(encoded([a,b],inventory_edited=True,discovery_only=True),{},with_inventory=True)

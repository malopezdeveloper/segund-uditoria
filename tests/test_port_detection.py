import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import struct
import unittest
from unittest.mock import patch
from auditoria.usb_ports import parse_connector, usb_counts
from auditoria.port_detection import connector_kind, propose_ports, collect_port_proposal
from auditoria.ports import PortChecklist, Port, PORT_TYPES


def connector(name, port_type=0, **extra):
    return {'ExternalReferenceDesignator':name,'PortType':port_type,**extra}


def usb(hub, port, user=True, type_c=False, companions=()):
    return {'hub':hub,'port':port,'user':user,'type_c':type_c,'companions':list(companions)}


class UsbTests(unittest.TestCase):
    def test_binary_connector_flags_and_companion(self):
        name='USB#ROOT_HUB30#ONE'
        raw=struct.pack('<IIIHH',3,16+(len(name)+1)*2,9,0,9)+(name+'\0').encode('utf-16-le')
        record=parse_connector(raw)
        self.assertTrue(record['user']);self.assertTrue(record['type_c'])
        self.assertEqual(record['companion_port'],9)
        self.assertEqual(record['companion_hub'],name)

    def test_truncated_driver_response_rejected(self):
        for raw in (b'\0'*8,struct.pack('<IIIHH',1,1000,1,0,0)):
            with self.assertRaises(ValueError):parse_connector(raw)

    def test_usb2_usb3_same_connector_counted_once(self):
        records=[usb('ROOT',1,companions=[('ROOT',9)]),usb('ROOT',9,companions=[('ROOT',1)])]
        counts=usb_counts(records)
        self.assertEqual(sum(counts.values()),1)

    def test_internal_ports_excluded_and_type_c_retained(self):
        counts=usb_counts([usb('ROOT',1,user=False),usb('ROOT',2,type_c=True)])
        self.assertEqual(counts,{'USB-C':1,'USB (tipo N/D)':0})

    def test_aliases_and_multiple_companions_merged(self):
        records=[usb('\\\\?\\USB#ROOT',1,companions=[('\\??\\USB#ROOT',2),('USB#ROOT',3)]),
                 usb('USB#ROOT',2,type_c=True),usb('USB#ROOT',3)]
        self.assertEqual(usb_counts(records),{'USB-C':1,'USB (tipo N/D)':0})


class ProposalTests(unittest.TestCase):
    def propose(self, connectors=(), usb_records=(), adapters=(), monitors=(), serial=()):
        return propose_ports(connectors,usb_records,adapters,monitors,serial)

    def test_firmware_external_only_and_duplicates_removed(self):
        records=[connector('USB-A rear',16,Tag='A'),connector('USB-A rear',16,Tag='A'),
                 connector('Internal USB header',16),connector('None',16),connector('HDMI',28)]
        self.assertEqual(self.propose(records)['counts'],{'USB-A':1,'HDMI':1})

    def test_generic_usb_does_not_invent_type_a(self):
        self.assertEqual(connector_kind(connector('Rear USB 1',16)),'USB (tipo N/D)')
        self.assertEqual(connector_kind(connector('USB Type C',16)),'USB-C')

    def test_unknown_usb_defaults_to_type_a_after_deduplication(self):
        records=[connector('USB-A rear',16),connector('USB rear 2',16)]
        counts=self.propose(records,[usb('ROOT',1),usb('ROOT',2)])['counts']
        self.assertEqual(counts,{'USB-A':2})

    def test_two_usb_sources_do_not_double_total(self):
        records=[connector('USB-A 1',16),connector('USB-A 2',16),connector('USB-C 1',16)]
        ports=[usb('R',1),usb('R',2),usb('R',3,type_c=True)]
        counts=self.propose(records,ports)['counts']
        self.assertEqual(counts,{'USB-C':1,'USB-A':2})

    def test_native_type_c_replaces_unknown_without_increasing_total(self):
        records=[connector('USB 1',16),connector('USB 2',16)]
        counts=self.propose(records,[usb('R',1,type_c=True)])['counts']
        self.assertEqual(sum(counts.values()),2)
        self.assertEqual(counts['USB-C'],1)

    def test_wifi_virtual_and_usb_dock_not_counted_as_onboard_network(self):
        base={'HardwareInterface':True,'Virtual':False,'ConnectorPresent':True,'NdisPhysicalMedium':14}
        adapters=[dict(base,InterfaceGuid='physical',PnPDeviceID='PCI\\ONE'),
                  dict(base,InterfaceGuid='wifi',NdisPhysicalMedium=9,PnPDeviceID='PCI\\WIFI'),
                  dict(base,InterfaceGuid='virtual',Virtual=True,PnPDeviceID='PCI\\FAKE'),
                  dict(base,InterfaceGuid='dock',PnPDeviceID='USB\\DOCK')]
        counts=self.propose(adapters=adapters)['counts']
        self.assertEqual(counts,{'Ethernet (tipo N/D)':1})

    def test_network_sources_merged_without_duplicate_rj45(self):
        adapter={'HardwareInterface':True,'Virtual':False,'ConnectorPresent':True,
                 'NdisPhysicalMedium':14,'PnPDeviceID':'PCI\\ONE','InterfaceGuid':'one'}
        counts=self.propose([connector('RJ45 LAN',31)],adapters=[adapter])['counts']
        self.assertEqual(counts,{'RJ45':1})

    def test_internal_display_and_mst_targets_not_counted_as_sockets(self):
        monitors=[{'VideoOutputTechnology':11},{'VideoOutputTechnology':6},
                  {'VideoOutputTechnology':5},{'VideoOutputTechnology':5}]
        self.assertEqual(self.propose(monitors=monitors)['counts'],{'HDMI':1})

    def test_generic_audio_controller_alone_does_not_create_jack(self):
        self.assertEqual(self.propose()['counts'],{})
        self.assertEqual(self.propose([connector('Headphone jack',29)])['counts'],{'Audio':1})

    def test_incomplete_sources_return_empty_proposal_not_guessed_counts(self):
        class Provider:
            def optional(self,*args):return []
        with patch('auditoria.usb_ports.root_usb_ports',return_value=[]):
            self.assertEqual(collect_port_proposal(Provider())['counts'],{})

    def test_usb_failure_preserves_firmware_results(self):
        class Provider:
            def optional(self,query,*args):
                return [connector('HDMI',28)] if 'Win32_PortConnector' in query else []
        with patch('auditoria.usb_ports.root_usb_ports',side_effect=OSError('no access')):
            self.assertEqual(collect_port_proposal(Provider())['counts'],{'HDMI':1})

    def test_every_detectable_type_belongs_to_catalogue(self):
        records=[connector(n,29 if n=='Audio' else 16 if 'USB' in n else 0)
                 for n in ('HDMI','USB-A','USB Type C','Audio','RJ45','COM1','VGA','DP','Thunderbolt')]
        self.assertTrue(set(self.propose(records)['counts']).issubset(PORT_TYPES))


class EditableProposalTests(unittest.TestCase):
    def test_initial_proposal_populates_checked_connectors(self):
        state=PortChecklist();state.apply_proposal({'counts':{'USB-C':2,'HDMI':1}})
        self.assertEqual(len(state.ports),3);self.assertEqual(state.confirmed,set(state.ports))
        self.assertEqual(state.title,'Puertos Disponibles')

    def test_late_proposal_never_overwrites_technician(self):
        state=PortChecklist();state.configure({'USB-A':3})
        state.apply_proposal({'counts':{'USB-C':2}})
        self.assertEqual(state.counts['USB-A'],3);self.assertEqual(state.counts['USB-C'],0)

    def test_late_proposal_never_removes_confirmed_port(self):
        state=PortChecklist();state.apply_proposal({'counts':{'USB-C':1}})
        state.toggle(Port('USB-C',1));state.apply_proposal({'counts':{'USB-A':2}})
        self.assertEqual(state.ports,[Port('USB-C',1)])
        self.assertFalse(state.checked(Port('USB-C',1)))

    def test_custom_connector_with_count_and_icon_family(self):
        from auditoria.ports import port_family
        state=PortChecklist();state.configure({'Puerto especial':2},custom_types=['Puerto especial'])
        self.assertEqual(len(state.ports),2);self.assertEqual(port_family('Puerto especial'),'plug')
        state.toggle(Port('Puerto especial',1));self.assertEqual(len(state.confirmed),1)

    def test_default_checks_do_not_block_updated_proposal(self):
        state=PortChecklist();state.apply_proposal({'counts':{'USB-C':1}})
        self.assertTrue(state.apply_proposal({'counts':{'USB-C':2}}))
        self.assertEqual(len(state.confirmed),2)

    def test_removed_connector_readded_is_checked_by_default(self):
        state=PortChecklist();state.configure({'HDMI':1})
        state.toggle(Port('HDMI',1));state.configure({})
        state.configure({'HDMI':1})
        self.assertTrue(state.checked(Port('HDMI',1)))

    def test_proposal_unknown_usb_merges_with_a_but_not_c(self):
        state=PortChecklist()
        state.apply_proposal({'counts':{'USB (tipo N/D)':2,'USB-A':1,'USB-C':1}})
        self.assertEqual(state.counts['USB-A'],3)
        self.assertEqual(state.counts['USB-C'],1)
        self.assertEqual(state.counts['USB (tipo N/D)'],0)
        self.assertEqual(len(state.confirmed),4)

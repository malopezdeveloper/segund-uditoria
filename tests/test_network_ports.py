import unittest
from auditoria.network_ports import ethernet_count
from auditoria.port_detection import propose_ports

class NetworkPortTests(unittest.TestCase):
    def test_disabled_native_nic_does_not_require_connector_present(self):
        self.assertEqual(ethernet_count([dict(PnPDeviceID='PCI\\VEN_8086\\A',InterfaceType=6,ConnectorPresent=False,HardwareInterface=False,Name='Intel Ethernet')]),1)

    def test_legacy_fills_missing_pnp_and_deduplicates(self):
        a={'InterfaceGuid':'{1234}','NdisMedium':0,'ConnectorPresent':False}
        b={'GUID':'1234','PNPDeviceID':'PCI\\ETH1','AdapterTypeID':0,'NetEnabled':False}
        self.assertEqual(ethernet_count([a],[b]),1)

    def test_missing_driver_pci_ethernet_class(self):
        self.assertEqual(ethernet_count(devices=[{'DeviceID':'PCI\\MISSING','CompatibleID':['PCI\\CC_020000']}]),1)

    def test_pnp_nic_deduplicates_with_both_network_providers(self):
        a={'InterfaceGuid':'1234','PnPDeviceID':'PCI\\ETH1','NdisPhysicalMedium':14}
        b={'GUID':'{1234}','PNPDeviceID':'PCI\\ETH1','AdapterTypeID':0}
        c={'DeviceID':'PCI\\ETH1','CompatibleID':['PCI\\CC_0200']}
        self.assertEqual(ethernet_count([a],[b],[c]),1)

    def test_excludes_usb_wifi_bluetooth_virtual_with_reason(self):
        records=[{'PnPDeviceID':'USB\\DOCK','NdisPhysicalMedium':14},
                 {'PnPDeviceID':'PCI\\WIFI','NdisMedium':0,'NdisPhysicalMedium':9},
                 {'PnPDeviceID':'PCI\\VIRT','NdisPhysicalMedium':14,'Virtual':True}]
        with self.assertLogs('auditoria.network_ports',level='INFO') as captured:
            self.assertEqual(ethernet_count(records),0)
        self.assertEqual(len(captured.output),3)
        self.assertTrue(all('motivo=' in row for row in captured.output))

    def test_smbios_and_driver_counts_merge_not_add(self):
        result=propose_ports([{'ExternalReferenceDesignator':'RJ45','Tag':'LAN'}],[],[],[],[],legacy_adapters=[{'PNPDeviceID':'PCI\\LAN','AdapterTypeID':0}])
        self.assertEqual(result['counts'],{'RJ45':1})

import unittest
from auditoria.model import (key_rows, license_rows, ram_rows, disk_rows, match_disk,
                             is_portable, battery_detail, normalize_key)

A = 'ABCDE-12345-FGHIJ-67890-KLMNO'
B = 'PQRST-12345-UVWXY-67890-ZABCD'

class LicenseTests(unittest.TestCase):
    def test_equal_keys_one_complete_line(self):
        rows = key_rows('  '+A.lower()+' ', A)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].value, A)
        self.assertIn('REGISTRO = OEM', rows[0].label)

    def test_different_keys_both_highlighted(self):
        rows = key_rows(A, B)
        self.assertEqual([r.value for r in rows], ['DISTINTAS', A, B])
        self.assertTrue(all(r.tone == 'warning' for r in rows))

    def test_missing_keys_not_reported_equal_or_different(self):
        for reg, oem in [(None,None), (A,None), (None,B)]:
            rows = key_rows(reg,oem)
            self.assertEqual(len(rows),2)
            self.assertFalse(any(r.tone == 'warning' for r in rows))
            self.assertIn('NO DISPONIBLE', [r.value for r in rows])

    def test_invalid_key_not_present(self):
        self.assertIsNone(normalize_key('not a key'))
        self.assertEqual(len(key_rows('not a key',B)),2)

    def test_activation_belongs_only_to_installed_windows(self):
        rows = license_rows('Microsoft Windows 11 Pro', [{'LicenseStatus':5,
            'Description':'Windows(R) Operating System, RETAIL channel'}], A,B)
        self.assertEqual(rows[0].value,'11 Pro | RETAIL | SIN ACTIVAR')
        self.assertEqual(rows[0].tone,'warning')
        self.assertNotIn('SIN ACTIVAR',rows[-1].value)

    def test_multiple_records_preserved(self):
        products=[{'LicenseStatus':0,'Name':'Pro','Description':'OS, RETAIL channel'},
                  {'LicenseStatus':1,'Name':'Home','Description':'OS, OEM_DM channel'}]
        rows=license_rows('Windows 11 Home',products,None,None)
        self.assertIn('Home | OEM_DM | ACTIVADO',rows[0].value)
        self.assertIn('Pro | RETAIL | SIN LICENCIA',rows[1].value)

class HardwareTests(unittest.TestCase):
    def test_ram_null_part_number_safe(self):
        rows=ram_rows([{'Capacity':8*2**30,'SMBIOSMemoryType':26,
                        'ConfiguredClockSpeed':2400,'PartNumber':None}])
        self.assertEqual(rows[0].value,'8 GB')
        self.assertEqual(rows[1].label,'RAM 1')
        self.assertEqual(rows[1].value,'8 GB | DDR4 | 2400 MHz')

    def test_media_numeric_and_string(self):
        disk={'Model':'Disk','SerialNumber':'ABC','Size':256e9,'Index':0}
        for media in (4,'4','SSD'):
            row=disk_rows([disk],[{'SerialNumber':'ABC','MediaType':media}])[0]
            self.assertEqual(row.value,'SSD | Disk | 256 GB | SN: ABC')

    def test_duplicate_serial_does_not_assign_ambiguous_type(self):
        disk={'SerialNumber':'same','Model':'Generic disk','Index':0}
        physical=[{'SerialNumber':'same','MediaType':3},{'SerialNumber':'same','MediaType':4}]
        self.assertEqual(match_disk(disk,physical),{})
        self.assertTrue(disk_rows([disk],physical)[0].value.startswith('TIPO N/D'))

    def test_disk_order(self):
        rows=disk_rows([{'Index':5,'Model':'B'},{'Index':1,'Model':'A'}],[])
        self.assertEqual(rows[0].label,'DISCO 1')
        self.assertIn(' | A | ',rows[0].value)

    def test_portable_by_chassis_or_system(self):
        self.assertFalse(is_portable({'PCSystemType':1},[{'ChassisTypes':(3,)}]))
        self.assertTrue(is_portable({'PCSystemType':2},[]))
        self.assertTrue(is_portable({},[{'ChassisTypes':(10,)}]))

    def test_current_from_power_voltage(self):
        rows=battery_detail({'Charging':True,'PowerOnline':True,'Voltage':12000,
                             'ChargeRate':18000,'RemainingCapacity':10000},
                            {'DesignedCapacity':54000,'Capabilities':0},
                            {'FullChargedCapacity':48000},{'CycleCount':0},1)
        self.assertIn('Salud estimada: 88.9 %',rows[0].value)
        self.assertIn('1500 mA aprox.',rows[-1].value)
        self.assertIn('Ciclos: 0',rows[-1].value)

    def test_relative_units_not_mwh_or_ma(self):
        rows=battery_detail({'Charging':True,'ChargeRate':18000,'Voltage':12000},
                            {'Capabilities':0x40000000,'DesignedCapacity':100},
                            {'FullChargedCapacity':90},{},1)
        text=' '.join(r.text for r in rows)
        self.assertNotIn('mWh',text)
        self.assertNotIn('mA',text)
        self.assertIn('90 %',text)

    def test_unknown_battery_sentinels_not_converted(self):
        rows=battery_detail({'Charging':True,'ChargeRate':0xFFFFFFFF,'Voltage':0xFFFFFFFF},{},{},{},1)
        self.assertEqual(len(rows),1)

    def test_health_independent_of_current_charge(self):
        for remaining in (0, 10000, 48000):
            rows = battery_detail({'RemainingCapacity': remaining},
                                  {'DesignedCapacity': 60000, 'Capabilities': 0},
                                  {'FullChargedCapacity': 48000}, {}, 1)
            self.assertIn('Salud estimada: 80 %', rows[0].value)


class UsbDiskTests(unittest.TestCase):
    def test_explicit_bus_or_pnp_excludes_usb_but_unknown_is_retained(self):
        from auditoria.model import is_usb_disk
        self.assertTrue(is_usb_disk({'InterfaceType':'USB'}))
        self.assertTrue(is_usb_disk({'PNPDeviceID':r'USBSTOR\DISK'}))
        self.assertTrue(is_usb_disk({'Index':4},buses=[{'Number':4,'BusType':7}]))
        self.assertTrue(is_usb_disk({'SerialNumber':'ABC'},physical=[{'SerialNumber':'ABC','BusType':'USB'}]))
        self.assertFalse(is_usb_disk({'Model':'USB brand SATA disk','InterfaceType':'SCSI'}))
        self.assertFalse(is_usb_disk({'Index':1},buses=[{'Number':2,'BusType':7}]))
        self.assertFalse(is_usb_disk({'Index':1},buses=[{'Number':1,'BusType':17}]))


class BatteryHealthLimitTests(unittest.TestCase):
    def test_limit_with_diagnostic_and_original_capacities_preserved(self):
        from auditoria.model import battery_health,battery_detail
        with self.assertLogs('auditoria.model',level='WARNING') as logs:
            self.assertEqual(battery_health(54000,57167),'100 %')
        self.assertIn('calculada=105.864815%',logs.output[0])
        self.assertEqual(battery_health(50000,50000),'100 %')
        self.assertEqual(battery_health(50000,40000),'80 %')
        self.assertEqual(battery_health(0,40000),'N/D')
        static={'Capabilities':0,'DesignedCapacity':54000}
        full={'FullChargedCapacity':57167}
        rows=battery_detail({'RemainingCapacity':57167},static,full,{},1)
        self.assertIn('Salud estimada: 100 %',rows[0].value)
        self.assertIn('57167',rows[1].value)
        self.assertIn('54000',rows[1].value)
        self.assertEqual(static['DesignedCapacity'],54000)
        self.assertEqual(full['FullChargedCapacity'],57167)

class InternalDiskFilterTests(unittest.TestCase):
    def test_removable_flash_and_sd_are_excluded_but_internal_nvme_is_kept(self):
        from auditoria.model import is_usb_disk
        self.assertTrue(is_usb_disk({'MediaType':'Removable Media','InterfaceType':'SCSI'}))
        self.assertTrue(is_usb_disk({'Capabilities':[7],'InterfaceType':'SCSI'}))
        self.assertTrue(is_usb_disk({'Index':0},buses=[{'Number':0,'BusType':12}]))
        self.assertFalse(is_usb_disk({'Index':0,'MediaType':'Fixed hard disk media','Capabilities':[3,4]},buses=[{'Number':0,'BusType':17}]))

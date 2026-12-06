import unittest
from auditoria.smart import summary

class SmartTests(unittest.TestCase):
    disk={'Index':0,'SerialNumber':'SER1','PNPDeviceID':'SCSI\\DISK1_0','Model':'MODEL1'}
    physical=[{'SerialNumber':'SER1','DeviceId':'7','FriendlyName':'MODEL1','HealthStatus':0}]

    def test_unknown_does_not_report_good_health(self):
        value,warning=summary(self.disk,[],[],[])
        self.assertEqual(value,'Salud: Sin comprobar | SMART: N/D');self.assertFalse(warning)
        self.assertNotIn('100',value)

    def test_matches_counter_by_physical_serial_not_disk_order(self):
        value,_=summary(self.disk,self.physical,[],[{'DeviceId':'0','Wear':99},{'DeviceId':'7','Wear':12,'Temperature':34,'PowerOnHours':0}])
        self.assertIn('Desgaste: 12 %',value);self.assertNotIn('99',value)
        self.assertIn('Horas: 0 h',value)

    def test_prediction_suffix_only_removed_from_instance(self):
        predictions=[{'InstanceName':'SCSI\\DISK1_0_0','PredictFailure':True},
                     {'InstanceName':'SCSI\\DISK1_1_0','PredictFailure':False}]
        value,warning=summary(self.disk,self.physical,predictions,[])
        self.assertIn('SMART: ALERTA',value);self.assertTrue(warning)

    def test_inactive_provider_never_certifies_smart(self):
        value,_=summary(self.disk,[],[{'InstanceName':self.disk['PNPDeviceID']+'_0','PredictFailure':False,'Active':False}],[])
        self.assertEqual(value,'Salud: Sin comprobar | SMART: N/D')

    def test_duplicates_do_not_attach_ambiguous_values(self):
        c=[{'DeviceId':'7','Wear':10},{'DeviceId':'7','Wear':90}]
        value,_=summary(self.disk,self.physical,[],c)
        self.assertNotIn('Desgaste:',value)

    def test_uncorrected_errors_are_warned_and_missing_half_is_unknown(self):
        value,warning=summary(self.disk,self.physical,[],[{'DeviceId':'7','ReadErrorsUncorrected':2}])
        self.assertTrue(warning);self.assertIn('2 / N/D',value)

    def test_provider_health_does_not_imply_smart_supported(self):
        value,_=summary(self.disk,self.physical,[],[])
        self.assertIn('SMART: N/D',value);self.assertIn('Estado proveedor: correcto',value)

    def test_unavailable_temperature_not_displayed_as_zero(self):
        value,_=summary(self.disk,self.physical,[],[{'DeviceId':'7','Temperature':0,'Wear':0}])
        self.assertNotIn('Temp.',value);self.assertIn('Desgaste: 0 %',value)

    def test_remaining_life_is_derived_only_from_reported_wear_and_capped(self):
        value,_=summary(self.disk,self.physical,[],[{'DeviceId':'7','Wear':12}])
        self.assertIn('Salud: 88 %',value)
        value,warning=summary(self.disk,self.physical,[],[{'DeviceId':'7','Wear':106}])
        self.assertIn('Salud: 0 %',value);self.assertTrue(warning)
        value,_=summary(self.disk,self.physical,[],[])
        self.assertIn('Salud: OK ✓',value);self.assertNotIn('Salud: 100',value)

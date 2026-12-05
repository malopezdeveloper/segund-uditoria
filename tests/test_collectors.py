import unittest
from unittest.mock import patch
from time import monotonic
from auditoria.collector import Collector,TIMEOUT
from auditoria.model import Section,Row
from auditoria.windows import batteries,disks

class CollectorTests(unittest.TestCase):
    def test_absent_battery_skips_telemetry(self):
        class Provider:
            def query(self,q):return []
            def optional(self,*args):raise AssertionError('No consultar sin batería')
        section=batteries(Provider())[0]
        self.assertEqual(section.status,'hidden')
        self.assertEqual(section.rows,[])

    def test_basic_disks_published_before_media(self):
        events=[]
        class Provider:
            def query(self,q):return [{'Index':0,'Model':'Disk','SerialNumber':'123','Size':512e9}]
            def optional(self,*args):
                if 'FROM MSFT_Disk' in args[0]:
                    events.append('bus');return []
                events.append('media')
                return [{'SerialNumber':'123','MediaType':4}]
        generator=disks(Provider())
        basic=next(generator)
        self.assertEqual(events,['bus'])
        self.assertIn('512 GB',basic.rows[0].value)
        detailed=next(generator)
        self.assertEqual(events,['bus','media'])
        self.assertIn('SSD',detailed.rows[0].value)

    def test_timeout_and_late_results(self):
        collector=Collector()
        collector.pending={'discos'}
        collector.started=monotonic()-TIMEOUT-1
        sections=collector.poll()
        self.assertEqual([s.key for s in sections],['discos'])
        self.assertEqual(sections[0].status,'error')
        collector.queue.put(('section','discos',Section('discos','DISCOS',[Row('','late')])))
        self.assertEqual(collector.poll(),[])
        self.assertFalse(collector.pending)

    def test_smart_timeout_preserves_disk_identities(self):
        collector=Collector();collector.pending={'discos'}
        collector.queue.put(('section','discos',Section('discos','DISCOS',[Row('DISCO 1','SSD | SN: INTERNAL')],'loading')))
        collector.poll();collector.started=monotonic()-TIMEOUT-1
        result=collector.poll()[0]
        self.assertIn('INTERNAL',result.rows[0].value)
        self.assertEqual(result.status,'error')
        self.assertIn('SMART',result.rows[-1].label)

    def test_query_error_visible(self):
        collector=Collector()
        class Context:
            def __enter__(self):raise RuntimeError('WMI unavailable')
            def __exit__(self,*args):pass
        with patch('auditoria.collector.session',return_value=Context()):
            collector._run('equipo',lambda _:[])
        sections=collector.poll()
        self.assertEqual(sections[0].status,'error')
        self.assertEqual(sections[1].key,'pantalla')
        self.assertEqual(sections[1].status,'hidden')

    def test_two_batteries_reversed_status_order_keep_correct_identity(self):
        class Provider:
            def query(self, q):
                return [{'PNPDeviceID': 'ACPI/BAT/A', 'EstimatedChargeRemaining': 10},
                        {'PNPDeviceID': 'ACPI/BAT/B', 'EstimatedChargeRemaining': 90}]
            def optional(self, q, namespace):
                if 'FROM BatteryStatus' in q:
                    return [{'InstanceName': 'ACPI/BAT/B_0', 'Charging': True, 'PowerOnline': True},
                            {'InstanceName': 'ACPI/BAT/A_0', 'Discharging': True}]
                return []
        rows = batteries(Provider())[0].rows
        self.assertIn('Descargando', next(r.value for r in rows if r.label == 'BAT 1 ESTADO'))
        self.assertIn('Cargando', next(r.value for r in rows if r.label == 'BAT 2 ESTADO'))

    def test_unmatched_multi_battery_telemetry_not_assigned_by_position(self):
        class Provider:
            def query(self, q):
                return [{'DeviceID': 'A', 'EstimatedChargeRemaining': 10},
                        {'DeviceID': 'B', 'EstimatedChargeRemaining': 90}]
            def optional(self, q, namespace):
                return [{'InstanceName': 'OTHER', 'Charging': True}] if 'FROM BatteryStatus' in q else []
        rows = batteries(Provider())[0].rows
        self.assertFalse(any(r.label == 'BAT 1 ESTADO' for r in rows))
        self.assertTrue(any(r.label == 'TELEMETRÍA 1 ESTADO' for r in rows))

    def test_health_available_without_current_status(self):
        class Provider:
            def query(self, q):
                return [{'EstimatedChargeRemaining': 20}]
            def optional(self, q, namespace):
                if 'FROM BatteryStaticData' in q:
                    return [{'InstanceName': 'BAT', 'DesignedCapacity': 60000}]
                if 'FROM BatteryFullChargedCapacity' in q:
                    return [{'InstanceName': 'BAT', 'FullChargedCapacity': 48000}]
                return []
        rows = batteries(Provider())[0].rows
        self.assertIn('80 %', next(r.value for r in rows if r.label == 'BAT 1 SALUD ESTIMADA'))
        self.assertIn('Carga: 20 %', rows[0].value)

    def test_missing_capacities_do_not_invent_health(self):
        class Provider:
            def query(self, q):
                return [{'EstimatedChargeRemaining': 100}]
            def optional(self, *args):
                return []
        rows = batteries(Provider())[0].rows
        self.assertEqual(next(r.value for r in rows if r.label == 'BAT 1 SALUD ESTIMADA'), 'N/D')

    def test_usb_is_absent_in_initial_and_final_disk_lists(self):
        class Provider:
            def query(self,q):return [
                {'Index':0,'Model':'Internal','InterfaceType':'SCSI','SerialNumber':'A','Size':512e9},
                {'Index':1,'Model':'Flash','InterfaceType':'USB','SerialNumber':'B','Size':64e9},
                {'Index':2,'Model':'UASP SSD','InterfaceType':'SCSI','SerialNumber':'C','Size':1e12}]
            def optional(self,q,*args):
                if 'FROM MSFT_Disk' in q:return [{'Number':2,'BusType':7}]
                return []
        for section in disks(Provider()):
            self.assertEqual(len([r for r in section.rows if r.label=='DISCO 1']),1)
            self.assertEqual(section.rows[0].label,'DISCO 1')
            self.assertIn('Internal',section.rows[0].value)

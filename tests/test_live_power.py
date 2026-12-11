import unittest
from dataclasses import replace
from threading import Event
from unittest.mock import patch
from auditoria.power_status import SystemPowerStatus,decode,live_section,ChargerCheck
from auditoria.collector import BatteryProbe,TIMEOUT
from auditoria.model import Section,Row


def battery_section():
    return Section('bateria','BATERÍA',[
        Row('BATERÍA 1','Carga: 80 %','battery'),
        Row('BAT 1 ESTADO','Cargando | Con cargador | Salud estimada: 90 %','battery'),
        Row('BAT 1 CAPACIDAD','Actual: 40000 | Máx: 45000 | Diseño: 50000 mWh','battery')])

class LivePowerTests(unittest.TestCase):
    def test_windows_status_preserves_unknown_and_absent_values(self):
        self.assertEqual(decode(SystemPowerStatus(255,255,255,0,0,0)),{'online':None,'charging':None,'percent':None,'present':None})
        self.assertEqual(decode(SystemPowerStatus(1,8,74,0,0,0)),{'online':True,'charging':True,'percent':74,'present':True})
        self.assertFalse(decode(SystemPowerStatus(0,128,255,0,0,0))['present'])

    def test_unplug_replug_updates_without_changing_health_or_source(self):
        section=battery_section();power={'online':False,'charging':False,'percent':79,'present':True}
        offline=live_section(section,power)
        self.assertEqual(offline.rows[1].value,'Descargando | Sin cargador | Salud estimada: 90 %')
        self.assertEqual(offline.rows[0].value,'Carga: 79 %');self.assertEqual(section.rows[0].value,'Carga: 80 %')
        self.assertEqual(offline.rows[2],section.rows[2])
        online=live_section(section,{**power,'online':True,'charging':True})
        self.assertIn('Cargando | Con cargador',online.rows[1].value)
        full=live_section(section,{**power,'online':True,'charging':False,'percent':100})
        self.assertIn('En reposo | Con cargador',full.rows[1].value)

    def test_missing_telemetry_has_live_power_without_inventing_battery(self):
        power={'online':False,'charging':False,'percent':50,'present':True}
        minimal=Section('bateria','BATERÍA',[Row('BATERÍA','Detectada · telemetría no publicada','battery')])
        self.assertEqual(live_section(minimal,power).rows[-1].value,'Sin cargador')
        hidden=replace(minimal,rows=[],status='hidden');self.assertIs(live_section(hidden,power),hidden)
        self.assertIs(live_section(minimal,{**power,'online':None}),minimal)

    def test_aggregate_charge_not_assigned_to_multiple_packs(self):
        section=battery_section();section.rows += [Row('BATERÍA 2','Carga: 12 %'),Row('BAT 2 ESTADO','En reposo | Con cargador')]
        updated=live_section(section,{'online':True,'charging':True,'percent':90,'present':True})
        self.assertEqual(updated.rows[0].value,'Carga: 80 %');self.assertEqual(updated.rows[3].value,'Carga: 12 %')
        self.assertTrue(updated.rows[4].value.startswith('En reposo'))

    def test_refresh_does_not_overlap_a_slow_worker_and_recovers(self):
        started=Event();release=Event();clock=[0.0]
        def read():started.set();release.wait(2);return battery_section()
        probe=BatteryProbe(read,clock=lambda:clock[0]);probe.poll();self.assertTrue(started.wait(1));worker=probe.worker
        try:
            probe.poll();self.assertIs(probe.worker,worker)
            clock[0]=TIMEOUT+1;self.assertEqual(probe.poll().status,'error');self.assertIs(probe.worker,worker)
        finally:release.set();worker.join(1)
        # Avoid starting another worker while consuming the completed reading.
        probe.next=1000;self.assertEqual(probe.poll().rows,battery_section().rows)

    def test_failed_telemetry_can_retry_without_crashing(self):
        def fail():raise OSError('Proveedor ausente')
        probe=BatteryProbe(fail);probe._run();probe.next=float('inf')
        result=probe.poll();self.assertEqual(result.status,'error');self.assertIn('reintentando',result.rows[0].value)

    def test_main_window_reflects_charger_changes_and_refreshes_level(self):
        import os
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        from PySide6.QtWidgets import QApplication
        from auditoria.demo import sections
        from auditoria.ui import AuditWindow
        app=QApplication.instance() or QApplication([]);window=AuditWindow(sections(True))
        window.demo=False;window.model_catalog_enabled=False;window.presence_probe=None;window.collector=None
        class Probe:
            def poll(self):return battery_section()
        window.battery_probe=Probe();window.optional_state={'battery':True,'external_power':True}
        try:
            for online in (False,True,False):
                with patch('auditoria.ui.read_power_status',return_value={'online':online,'charging':online,'percent':72,'present':True}):window.poll_optional()
                rows=window.visible(['bateria'])[0].rows
                self.assertTrue(any(('Con cargador' if online else 'Sin cargador') in r.value for r in rows))
                self.assertTrue(any('72 %' in r.value for r in rows))
                check_row=next(r for r in rows if r.label=='PRUEBA CARGADOR')
                self.assertEqual(check_row.tone,'good' if window.charger_check.complete else 'normal')
        finally:window.close();app.processEvents()


class ChargerCheckTests(unittest.TestCase):
    def test_requires_both_valid_states_and_records_completion_once(self):
        for first in (True,False):
            check=ChargerCheck()
            self.assertFalse(check.observe({'online':first,'present':True}))
            self.assertFalse(check.observe({'online':first,'present':True}))
            self.assertFalse(check.complete)
            self.assertTrue(check.observe({'online':not first,'present':True}))
            self.assertTrue(check.complete)
            self.assertFalse(check.observe({'online':first,'present':True}))
            self.assertEqual(check.row().tone,'good')

    def test_unknown_absent_and_failed_read_never_approve(self):
        check=ChargerCheck()
        for power in (None,{}, {'online':None,'present':True},{'online':False,'present':False},{'online':True,'present':None},{'online':1,'present':True}):
            self.assertFalse(check.observe(power))
        self.assertFalse(check.complete)
        self.assertIn('Pendiente',check.row().value)

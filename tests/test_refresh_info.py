import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from unittest.mock import Mock,patch
from copy import deepcopy
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from auditoria.ui import AuditWindow
from auditoria.demo import sections
from auditoria.model import Section,Row

class RefreshInfoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.window=AuditWindow(sections(True));self.window.resize(1366,768);self.window.show();self.app.processEvents()

    def tearDown(self):self.window.close();self.app.processEvents()

    def test_header_button_is_clickable_and_hidden_in_photo_mode(self):
        w=self.window
        for width in (640,1024,1366,1920):
            w.resize(width,768);self.app.processEvents();self.assertFalse(w.refresh_rect.intersects(w.device_rect));self.assertGreaterEqual(w.refresh_rect.left(),0)
        with patch.object(w,'refresh_information') as update:
            QTest.mouseClick(w,Qt.MouseButton.LeftButton,pos=w.refresh_rect.center().toPoint());update.assert_called_once()
        w.set_photo_mode(True);self.app.processEvents();self.assertTrue(w.refresh_rect.isEmpty())

    def test_refresh_recollects_all_information_preserving_technician_state(self):
        w=self.window;w.demo=False;w.collector=None;w.presence_probe=Mock();w.battery_probe=None
        w.ports.configure({'USB-A':2});w.ports.toggle(w.ports.ports[0]);w.registry_label='CMAR';w.font_steps={'ram':3};w.device_override='portatil';w.manual_tests.results={'teclado':'OK'}
        checks=deepcopy(w.ports.confirmed);data=deepcopy(w.data)
        fresh=Mock();fresh.pending={'equipo','licencia','ram','discos','bateria','puertos','webcam'};fresh.threads=[]
        with patch('auditoria.ui.Collector',return_value=fresh) as factory:
            w.refresh_information();factory.assert_called_once();fresh.start.assert_called_once();self.assertTrue(w.timer.isActive())
        self.assertEqual(w.data,data);self.assertEqual(w.ports.confirmed,checks);self.assertEqual(w.registry_label,'CMAR');self.assertEqual(w.font_steps,{'ram':3});self.assertEqual(w.manual_tests.results,{'teclado':'OK'})
        fresh.poll.return_value=[Section('ram','MEMORIA RAM',[Row('RAM TOTAL','32 GB')])];fresh.pending=set()
        with patch.object(w,'ensure_model_catalog'):w.poll()
        self.assertEqual(w.data['ram'].rows[0].value,'32 GB');self.assertFalse(w.timer.isActive())

    def test_repeated_refresh_does_not_duplicate_current_workers(self):
        w=self.window;w.demo=False;w.collector=Mock();w.collector.pending={'licencia'}
        with patch('auditoria.ui.Collector') as factory:w.refresh_information();factory.assert_not_called()
        w.collector.pending=set();worker=Mock();worker.is_alive.return_value=True;w.collector.threads=[worker];w.battery_probe=None
        with patch('auditoria.ui.Collector') as factory:
            w.refresh_information();self.assertTrue(w.refresh_requested);factory.assert_not_called()
            worker.is_alive.return_value=False;fresh=Mock();fresh.pending={'equipo'};factory.return_value=fresh
            w._start_refresh();factory.assert_called_once();self.assertFalse(w.refresh_requested)

    def test_demo_does_not_query_host_and_photo_does_not_launch_read(self):
        w=self.window
        with patch('auditoria.ui.Collector') as factory:
            w.refresh_information();factory.assert_not_called()
            w.demo=False;w.photo_mode=True;w.refresh_information();factory.assert_not_called()

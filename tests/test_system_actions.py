import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from unittest.mock import patch
from PySide6.QtCore import QProcess,Qt
from PySide6.QtWidgets import QApplication,QMessageBox
from PySide6.QtTest import QTest
from auditoria.system_actions import echo_received,InternetProbe
from auditoria.ui import AuditWindow
from auditoria.demo import sections

class SystemActionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def test_only_real_echo_with_success_exit_is_green(self):
        self.assertTrue(echo_received(b'Respuesta desde 8.8.8.8: bytes=32 tiempo=9ms TTL=118',0))
        self.assertFalse(echo_received(b'Respuesta desde 192.168.1.1: Host de destino inaccesible.',0))
        self.assertFalse(echo_received(b'Request timed out',1))
        self.assertFalse(echo_received(b'TTL=118',1))
        self.assertFalse(echo_received(b'TTL=118',0,False))

    def test_probe_finishes_and_timeout_cannot_be_overwritten(self):
        probe=InternetProbe();probe.set_state('running')
        with patch.object(probe.process,'readAllStandardOutput',return_value=b'8.8.8.8 TTL=118'):
            probe.finished(0,QProcess.ExitStatus.NormalExit)
            self.assertEqual(probe.state,'ok')
            probe.set_state('running');probe.timed_out()
            probe.finished(0,QProcess.ExitStatus.NormalExit)
            self.assertEqual(probe.state,'failed')

    def test_buttons_positions_click_and_photo(self):
        w=AuditWindow(sections(True));w.resize(1024,768);w.show();self.app.processEvents()
        region=w.section_regions['puertos']
        self.assertLessEqual(w.internet_rect.right(),region.right()+.1)
        self.assertFalse(w.internet_rect.intersects(w.port_config_rect))
        for rect,key in w.font_buttons:
            if key=='puertos':self.assertFalse(rect.intersects(w.internet_rect))
        self.assertGreater(w.shutdown_rect.left(),w.width()/2)
        with patch.object(w.internet,'start') as start:
            QTest.mouseClick(w,Qt.MouseButton.LeftButton,pos=w.internet_rect.center().toPoint())
            start.assert_called_once()
        with patch('auditoria.ui.QMessageBox.question',return_value=QMessageBox.StandardButton.No),patch('auditoria.ui.shutdown_windows') as shutdown:
            QTest.mouseClick(w,Qt.MouseButton.LeftButton,pos=w.shutdown_rect.center().toPoint())
            shutdown.assert_not_called()
        w.set_photo_mode(True);self.app.processEvents()
        self.assertTrue(w.shutdown_rect.isEmpty())
        self.assertFalse(w.internet_rect.isEmpty())
        w.close()

    def test_shutdown_only_after_affirmative_confirmation(self):
        w=AuditWindow(sections(False))
        with patch('auditoria.ui.QMessageBox.question',return_value=QMessageBox.StandardButton.Yes),patch('auditoria.ui.shutdown_windows') as shutdown:
            w.request_shutdown();shutdown.assert_called_once()
        w.close()

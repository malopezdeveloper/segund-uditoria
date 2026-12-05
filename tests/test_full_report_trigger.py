import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from auditoria.ui import AuditWindow
from auditoria.demo import sections
from auditoria.manual_tests import command

class FullReportTriggerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.w=AuditWindow(sections(False));self.w.demo=False
        self.w.resize(1366,768);self.w.show();self.app.processEvents()

    def tearDown(self):self.w.reporter.process=None;self.w.close()

    def test_photo_starts_independent_report_after_success(self):
        self.w.photo_mode=True
        with patch('auditoria.ui.save_snapshot',return_value=Path('SN.png')),patch.object(self.w.reporter,'start') as start:
            self.w.capture_photo();start.assert_called_once_with('informe')
        exe,args=command('informe','C:/snapshoot/SN.log','test')
        self.assertIn('informe',args);self.assertNotIn('shutdown',str(args))

    def test_photo_failure_does_not_claim_report_created(self):
        self.w.photo_mode=True
        with patch('auditoria.ui.save_snapshot',side_effect=OSError('USB')),patch('auditoria.ui.QMessageBox.warning'),patch.object(self.w.reporter,'start') as start:
            self.w.capture_photo();start.assert_not_called()

    def test_normal_close_waits_for_report(self):
        self.w.reporter.process=object()
        self.w.close();self.assertTrue(self.w.isVisible());self.assertTrue(self.w.close_after_report)
        self.w.reporter.process=None;self.w.sync_test_state();self.app.processEvents()
        self.assertFalse(self.w.isVisible())

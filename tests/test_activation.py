import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
import unittest
from auditoria.model import Row,Section
from auditoria.system_actions import apply_activation

class ActivationTests(unittest.TestCase):
    def test_only_real_supported_status_replaces_windows_state(self):
        section=Section('licencia','WINDOWS Y LICENCIA',[Row('WINDOWS','11 Pro | RETAIL | SIN ACTIVAR'),Row('CLAVE OEM','NO DISPONIBLE')])
        active=apply_activation(section,1)
        self.assertEqual(active.rows[0].value,'11 Pro | RETAIL | ACTIVADO')
        self.assertEqual(active.rows[0].tone,'good')
        self.assertEqual(active.rows[1],section.rows[1])
        self.assertEqual(section.rows[0].value,'11 Pro | RETAIL | SIN ACTIVAR')
        self.assertIn('SIN ACTIVAR',apply_activation(active,5).rows[0].value)
        for unknown in (None,True,100,'1'):
            self.assertIs(apply_activation(section,unknown),section)

    def test_main_button_launches_and_photo_hides_it(self):
        from unittest.mock import patch
        from PySide6.QtWidgets import QApplication
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from auditoria.demo import sections
        from auditoria.ui import AuditWindow
        app=QApplication.instance() or QApplication([])
        window=AuditWindow(sections(True));window.resize(1366,768);window.show();app.processEvents()
        try:
            self.assertFalse(window.activation_rect.isEmpty())
            with patch.object(window.activation,'start') as start:
                QTest.mouseClick(window,Qt.MouseButton.LeftButton,pos=window.activation_rect.center().toPoint())
                start.assert_called_once()
            window.activation_observed(1)
            self.assertEqual(window.data['licencia'].rows[0].tone,'good')
            window.set_photo_mode(True);app.processEvents()
            self.assertTrue(window.activation_rect.isEmpty())
        finally:
            window.close();app.processEvents()

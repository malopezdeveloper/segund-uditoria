import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from unittest.mock import patch
from dataclasses import replace
from PySide6.QtWidgets import QApplication
from auditoria.ui import AuditWindow
from auditoria.demo import sections

class LayoutCacheTests(unittest.TestCase):
    def test_reuses_layout_and_invalidates_visible_changes(self):
        app=QApplication.instance() or QApplication([]);w=AuditWindow(sections(True))
        try:
            area=w.frame_geometry()[0]
            w.best_layout(area)
            with patch.object(w,'_compute_best_layout',wraps=w._compute_best_layout) as compute:
                for _ in range(10):w.best_layout(area)
                compute.assert_not_called()
                row=w.data['ram'].rows[0];w.data['ram'].rows[0]=replace(row,value='64 GB')
                w.best_layout(area);self.assertEqual(compute.call_count,1)
                w.font_steps['ram']=2;w.best_layout(area);self.assertEqual(compute.call_count,2)
                w.best_layout(area.adjusted(0,0,-10,0));self.assertEqual(compute.call_count,3)
        finally:w.close();app.processEvents()

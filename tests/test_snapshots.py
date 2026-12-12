import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PySide6.QtWidgets import QApplication,QMessageBox
from PySide6.QtGui import QPixmap,QColor
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt
from auditoria.snapshots import snapshot_name,application_directory,save_snapshot
from auditoria.ui import AuditWindow
from auditoria.demo import sections

class SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def test_file_name_and_invalid_serial_characters(self):
        when=datetime(2026,12,1,23,20,45,123000)
        self.assertEqual(snapshot_name('ABC123',when),'ABC123_2026-12-01_23-20-45_123.png')
        name=snapshot_name(' A/B:C*? ',when)
        self.assertTrue(name.startswith('A_B_C__'))
        self.assertNotIn('/',name)
        self.assertTrue(snapshot_name('N/D',when).startswith('SN_NO_DISPONIBLE_'))

    def test_exe_directory_not_bundle_temporary_directory(self):
        import auditoria.snapshots as module
        with TemporaryDirectory() as temp:
            usb=Path(temp).resolve()
            with patch.object(module.sys,'frozen',True,create=True),patch.object(module.sys,'executable',str(usb/'SegundaAuditoria.exe')):
                self.assertEqual(application_directory(),usb)

    def test_png_folder_and_collision_preserve_old_photo(self):
        with TemporaryDirectory() as temp:
            folder=Path(temp)/'snapshoot';pix=QPixmap(10,10);pix.fill(QColor('red'))
            when=datetime(2026,12,1,23,20,45)
            first=save_snapshot(pix,'SN1',folder,when)
            second=save_snapshot(pix,'SN1',folder,when)
            self.assertNotEqual(first,second)
            self.assertTrue(first.read_bytes().startswith(b'\x89PNG'))
            self.assertTrue(second.is_file())

    def test_enter_photo_hides_controls_then_saves_once(self):
        with TemporaryDirectory() as temp:
            folder=Path(temp)/'snapshoot';w=AuditWindow(sections(True),snapshot_directory=folder)
            w.resize(1366,768);w.show();self.app.processEvents()
            QTest.keyClick(w,Qt.Key.Key_F8)
            QTest.qWait(260);self.app.processEvents()
            self.assertTrue(w.photo_mode)
            self.assertEqual(w.font_buttons,[])
            self.assertTrue(w.photo_button_rect.isEmpty())
            self.assertEqual(len(list(folder.glob('*.png'))),1)
            self.assertTrue(w.last_snapshot.name.startswith('DEMO123_'))
            saved=QPixmap(str(w.last_snapshot)).toImage()
            self.assertEqual(saved.size(),w.grab().toImage().size())
            w.set_photo_mode(True);QTest.qWait(220)
            self.assertEqual(len(list(folder.glob('*.png'))),1)
            w.set_photo_mode(False);w.set_photo_mode(True);QTest.qWait(260)
            self.assertEqual(len(list(folder.glob('*.png'))),2)
            w.close()

    def test_fast_cancel_does_not_save_and_write_failure_is_reported(self):
        with TemporaryDirectory() as temp:
            folder=Path(temp)/'snapshoot';w=AuditWindow(sections(False),snapshot_directory=folder)
            w.show();self.app.processEvents()
            w.set_photo_mode(True);w.set_photo_mode(False);QTest.qWait(250)
            self.assertFalse(folder.exists())
            with patch('auditoria.ui.save_snapshot',side_effect=PermissionError('USB')),patch.object(QMessageBox,'warning') as warning:
                w.set_photo_mode(True);QTest.qWait(260)
                warning.assert_called_once()
                self.assertIsNone(w.last_snapshot)
            w.close()

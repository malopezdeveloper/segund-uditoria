import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from pathlib import Path
import logging
import tempfile
import unittest
from unittest.mock import patch
from PySide6.QtCore import Qt, QProcess
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from auditoria.manual_tests import command,helper_path,ManualTests,MODES
from auditoria.session_log import SessionLog,safe_serial
from auditoria.demo import sections
from auditoria.ui import AuditWindow


class SessionLogTests(unittest.TestCase):
    def test_early_incidents_survive_retarget_and_redact_keys(self):
        with tempfile.TemporaryDirectory() as folder:
            session=SessionLog(folder)
            try:
                before=session.path
                logging.warning('incidente inicial ABCDE-12345-FGHIJ-67890-KLMNO')
                session.set_serial('SN/123:*')
                logging.error('incidente posterior')
                self.assertEqual(session.path.parent,Path(folder)/'snapshoot')
                self.assertTrue(session.path.name.startswith('SN_123___'))
                self.assertFalse(before.exists())
                text=session.path.read_text()
                self.assertIn('incidente inicial',text);self.assertIn('incidente posterior',text)
                self.assertNotIn('ABCDE-12345',text);self.assertIn('[CLAVE OCULTA]',text)
                old=session.path;session.set_serial('SN/123:*');self.assertEqual(old,session.path)
            finally:session.close()

    def test_sessions_same_serial_never_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            a=SessionLog(folder);b=SessionLog(folder)
            try:
                a.set_serial('UNIT1');b.set_serial('UNIT1')
                self.assertNotEqual(a.path,b.path)
                self.assertTrue(a.path.exists() and b.path.exists())
            finally:a.close();b.close()

    def test_sanitized_unknown_serial(self):
        self.assertEqual(safe_serial('N/D'),'SN_NO_DISPONIBLE')
        self.assertEqual(safe_serial('a\\b/c:d*e?f'), 'a_b_c_d_e_f')


class NativeTestLaunchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def test_command_is_argument_list_not_shell_and_preserves_usb_path(self):
        path=Path('E:/USB técnico/snapshoot/SN 123.log')
        executable,args=command('webcam',path,'abc')
        self.assertIn('powershell.exe',executable)
        self.assertEqual(args[args.index('-LogPath')+1],str(path))
        self.assertIn('-STA',args)
        with self.assertRaises(ValueError):command('evil;shutdown',path,'abc')

    def test_frozen_helper_uses_bundle_not_usb_root(self):
        with patch('sys.frozen',True,create=True),patch('sys._MEIPASS','C:/bundle',create=True):
            self.assertEqual(helper_path(),Path('C:/bundle/manual_tests/pruebas_hardware.ps1'))

    def test_click_launch_and_photo_keeps_left_tests_visible_and_clickable(self):
        w=AuditWindow(sections(True));w.resize(1366,768);w.show();self.app.processEvents()
        try:
            self.assertCountEqual([mode for mode,_ in w.test_rects],[m for m,_ in w.available_test_modes()])
            ports=next(r for mode,r in w.test_rects if mode=='puertos')
            inventory=next(r for mode,r in w.test_rects if mode=='inventario')
            self.assertEqual(ports.center().x(),w.width()/2)
            self.assertGreater(inventory.left(),ports.right())
            self.assertLess(next(r for mode,r in w.test_rects if mode=="wifi").right(),ports.left())
            self.assertLess(next(r for mode,r in w.test_rects if mode=="bluetooth").right(),ports.left())
            with patch.object(w.manual_tests,'start') as start:
                for mode,rect in w.test_rects:
                    QTest.mouseClick(w,Qt.MouseButton.LeftButton,pos=rect.center().toPoint())
                    start.assert_called_with(mode)
            w.set_photo_mode(True);self.app.processEvents()
            expected={m for m,_ in w.available_test_modes()}-{'puertos','inventario'}
            self.assertEqual({m for m,_ in w.test_rects},expected)
            self.assertTrue(w.photo_button_rect.isEmpty());self.assertEqual(w.font_buttons,[])
            with patch.object(w.manual_tests,'start') as start:
                for mode,rect in w.test_rects:
                    QTest.mouseClick(w,Qt.MouseButton.LeftButton,pos=rect.center().toPoint());start.assert_called_with(mode)
            w.set_photo_mode(False);self.app.processEvents();self.assertEqual(len(w.test_rects),len(w.available_test_modes()))
        finally:w.close()

    def test_controls_have_no_overlaps_even_on_small_screen(self):
        for width in (640,1024,1366,1920):
            w=AuditWindow(sections(False));w.resize(width,768);w.show();self.app.processEvents()
            try:
                rectangles=[rect for _,rect in w.test_rects]+[w.photo_button_rect]
                for i,rect in enumerate(rectangles):
                    self.assertGreater(rect.width(),30)
                    self.assertGreaterEqual(rect.left(),0);self.assertLessEqual(rect.right(),width)
                    self.assertTrue(all(not rect.intersects(other) for other in rectangles[i+1:]))
            finally:w.close()

    def test_no_serial_rename_while_native_test_uses_log(self):
        with tempfile.TemporaryDirectory() as folder:
            session=SessionLog(folder);w=AuditWindow(sections(False),session_log=session)
            try:
                old=session.path
                w.manual_tests.process=object()
                w.data['equipo'].rows=[__import__('auditoria.model',fromlist=['Row']).Row('SN','REAL123')]
                w.sync_test_state();self.assertEqual(session.path,old)
                w.manual_tests.process=None;w.sync_test_state();self.assertIn('REAL123',session.path.name)
            finally:w.manual_tests.process=None;w.close();session.close()


class VerdictTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def test_only_explicit_normal_exit_is_a_verdict(self):
        from unittest.mock import Mock
        helper=ManualTests(None,None)
        failures=[];helper.failed.connect(failures.append)
        for code,status,expected in [(20,QProcess.ExitStatus.NormalExit,'OK'),(21,QProcess.ExitStatus.NormalExit,'F'),(0,QProcess.ExitStatus.NormalExit,'F'),(1,QProcess.ExitStatus.NormalExit,'F'),(20,QProcess.ExitStatus.CrashExit,'F')]:
            process=Mock();helper.process=process;helper.mode='touchpad'
            helper._finished(process,code,status)
            self.assertEqual(helper.results.get('touchpad'),expected)
            self.assertFalse(helper.running)
        self.assertEqual(len(failures),2)

    def test_main_button_has_manual_result_and_colour(self):
        w=AuditWindow(sections(False))
        try:
            self.assertEqual(w.test_result_label('touchpad','Touchpad'),'Touchpad')
            w.manual_tests.results['touchpad']='OK'
            self.assertEqual(w.test_result_label('touchpad','Touchpad'),'Touchpad ✓ OK')
            self.assertEqual(w.test_result_color('touchpad').name(),'#65e5a0')
            w.manual_tests.results['touchpad']='F'
            self.assertEqual(w.test_result_color('touchpad').name(),'#ff4c61')
        finally:w.close()

import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import unittest
from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox
from auditoria.ports import Port, PortChecklist
from auditoria.ports_dialog import PortsDialog
from auditoria.ui import AuditWindow
from auditoria.demo import sections


class PortStateTests(unittest.TestCase):
    def test_initial_state_does_not_invent_connectors_or_pass(self):
        checklist = PortChecklist()
        self.assertEqual(checklist.ports, [])
        self.assertEqual(checklist.confirmed, set())

    def test_ports_are_individually_numbered_and_initially_checked(self):
        checklist = PortChecklist()
        checklist.configure({'USB-A': 3, 'USB-C': 1, 'HDMI': 1})
        self.assertEqual([p.label for p in checklist.ports], ['USB-A 1', 'USB-A 2', 'USB-A 3', 'USB-C 1', 'HDMI 1'])
        self.assertTrue(all(checklist.checked(p) for p in checklist.ports))

    def test_toggle_only_one_physical_port(self):
        checklist = PortChecklist()
        checklist.configure({'USB-A': 2})
        checklist.toggle(Port('USB-A', 2))
        self.assertEqual(checklist.confirmed, {Port('USB-A', 1)})
        checklist.toggle(Port('USB-A', 2))
        self.assertEqual(checklist.confirmed,set(checklist.ports))

    def test_configuration_preserves_remaining_tests_and_drops_removed_ports(self):
        checklist = PortChecklist()
        checklist.configure({'USB-A': 2})
        checklist.toggle(Port('USB-A',1))
        checklist.configure({'USB-A': 1, 'HDMI': 1})
        self.assertEqual(checklist.confirmed, {Port('HDMI', 1)})
        self.assertFalse(checklist.checked(Port('USB-A', 1)))

    def test_explicit_reset_clears_all_checks(self):
        checklist = PortChecklist()
        checklist.configure({'RJ45': 1})
        checklist.toggle(Port('RJ45', 1))
        checklist.configure({'RJ45': 1}, reset=True)
        self.assertFalse(checklist.confirmed)

    def test_invalid_configuration_does_not_change_previous_state(self):
        checklist = PortChecklist()
        checklist.configure({'HDMI': 1})
        for invalid in ({'HDMI': -1}, {'HDMI': 33}, {'HDMI': True}, {'unknown': 1}):
            with self.assertRaises(ValueError):
                checklist.configure(invalid)
            self.assertEqual(checklist.ports, [Port('HDMI', 1)])

    def test_unknown_port_cannot_be_confirmed(self):
        checklist = PortChecklist()
        with self.assertRaises(ValueError):
            checklist.toggle(Port('USB-A', 1))
        self.assertFalse(checklist.confirmed)


class PortInterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = AuditWindow(sections(False))
        self.window.resize(1366, 768)
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.app.processEvents()

    def test_unconfigured_card_has_configure_button_without_checks(self):
        self.assertFalse(self.window.port_config_rect.isEmpty())
        self.assertEqual(self.window.port_hit_rects, [])
        self.assertFalse(self.window.ports.confirmed)

    def test_click_marks_and_unmarks_one_connector(self):
        self.window.ports.configure({'USB-A': 2, 'HDMI': 1})
        self.window.update(); self.app.processEvents()
        before = list(self.window.data['licencia'].rows)
        rect, port = self.window.port_hit_rects[1]
        QTest.mouseClick(self.window, Qt.MouseButton.LeftButton, pos=rect.center().toPoint())
        self.app.processEvents()
        self.assertEqual(self.window.ports.confirmed, set(self.window.ports.ports)-{port})
        self.assertEqual(self.window.data['licencia'].rows, before)
        rect = next(r for r, p in self.window.port_hit_rects if p == port)
        QTest.mouseClick(self.window, Qt.MouseButton.LeftButton, pos=rect.center().toPoint())
        self.assertEqual(self.window.ports.confirmed,set(self.window.ports.ports))

    def configure_with_dialog(self, accept):
        responses = []
        def respond():
            dialog = self.window.findChild(PortsDialog)
            if dialog is None:
                responses.append('missing')
                return
            dialog.inputs['USB-A'].setValue(3)
            dialog.inputs['RJ45'].setValue(1)
            button = QDialogButtonBox.StandardButton.Ok if accept else QDialogButtonBox.StandardButton.Cancel
            QTest.mouseClick(dialog.buttons.button(button), Qt.MouseButton.LeftButton)
            responses.append('closed')
        def guard():
            dialog = self.window.findChild(PortsDialog)
            if dialog and dialog.isVisible():
                responses.append('timeout')
                dialog.reject()
        QTimer.singleShot(0, respond)
        QTimer.singleShot(1000, guard)
        QTest.mouseClick(self.window, Qt.MouseButton.LeftButton,
                         pos=self.window.port_config_rect.center().toPoint())
        self.app.processEvents()
        self.assertEqual(responses, ['closed'])

    def test_configure_button_applies_real_dialog_counts(self):
        self.configure_with_dialog(True)
        self.assertEqual(len(self.window.ports.ports), 4)
        self.assertEqual(self.window.ports.confirmed,set(self.window.ports.ports))
        self.assertEqual(len(self.window.port_hit_rects), 4)

    def test_cancel_configuration_preserves_counts_and_checks(self):
        self.window.ports.configure({'HDMI': 1})
        self.window.update(); self.app.processEvents()
        self.configure_with_dialog(False)
        self.assertEqual(self.window.ports.ports, [Port('HDMI', 1)])
        self.assertEqual(self.window.ports.confirmed, {Port('HDMI', 1)})

    def test_wrapped_ports_fit_and_hit_areas_do_not_overlap(self):
        self.window.ports.configure({'USB-A': 4, 'USB-C': 2, 'HDMI': 1, 'DisplayPort': 1,
                                     'RJ45': 1, 'Audio': 1, 'SD': 1})
        for laptop in (False, True):
            self.window.data = sections(laptop)
            for width, height in ((1024, 768), (1366, 768), (1920, 1080)):
                self.window.resize(width, height)
                self.window.update(); self.app.processEvents()
                self.assertEqual(len(self.window.port_hit_rects), 11)
                for i, (rect, port) in enumerate(self.window.port_hit_rects):
                    self.assertGreaterEqual(rect.left(), 0)
                    self.assertLessEqual(rect.right(), width)
                    self.assertLessEqual(rect.bottom(), height - 30)
                    for other, _ in self.window.port_hit_rects[i + 1:]:
                        self.assertFalse(rect.intersects(other))
                self.assertGreaterEqual(self.window.last_font_size, 16)

    def test_default_check_is_green_and_click_removes_green(self):
        self.window.ports.configure({'USB-A': 1})
        self.window.update(); self.app.processEvents()
        rect, port = self.window.port_hit_rects[0]
        before = self.window.grab().toImage()
        self.window.ports.toggle(port)
        self.window.update(); self.app.processEvents()
        after = self.window.grab().toImage()
        def greens(image):
            return sum(1 for x in range(int(rect.left()), int(rect.right()))
                       for y in range(int(rect.top()), int(rect.bottom()))
                       if image.pixelColor(x, y).green() > image.pixelColor(x, y).red() + 60)
        self.assertGreater(greens(before), greens(after))

from tests.qt_helpers import move_mouse
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import unittest
from PySide6.QtCore import Qt, QPoint, QRectF
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontMetricsF
from auditoria.demo import sections
from auditoria.model import license_rows
from auditoria.ui import AuditWindow, font
from auditoria.license_labels import LABEL_GROUPS

REG = 'ABCDE-12345-FGHIJ-67890-KLMNO'
OEM = 'PQRST-12345-UVWXY-67890-ZABCD'
COLLISION = 'PQRST-12345-UVWXY-67890-KLMNO'
GENERIC = 'VK7JG-NPHTM-C97JM-9MPGT-3V66T'


def data_for(reg=REG, oem=OEM, partial='KLMNO'):
    data = sections(False)
    data['licencia'].rows = license_rows('Windows 11 Pro', [{'LicenseStatus': 1,
        'PartialProductKey': partial, 'Description': 'OS, RETAIL channel'}], reg, oem)
    return data


class EligibilityTests(unittest.TestCase):
    def test_only_installed_registry_with_distinct_oem_can_be_edited(self):
        rows = data_for()['licencia'].rows
        self.assertEqual([(r.label, r.value) for r in rows if r.editable_label], [('CLAVE REGISTRO', REG)])

    def test_oem_matches_equal_keys_generic_and_ambiguity_not_editable(self):
        for reg, oem, partial in [(REG, OEM, 'ZABCD'), (REG, REG, 'KLMNO'),
                                  (REG, COLLISION, 'KLMNO'), (GENERIC, OEM, '3V66T'),
                                  (REG, OEM, 'ZZZZZ'), (REG, None, 'KLMNO')]:
            with self.subTest(reg=reg, oem=oem, partial=partial):
                self.assertFalse(any(r.editable_label for r in data_for(reg, oem, partial)['licencia'].rows))


class ManualLabelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = AuditWindow(data_for())
        self.window.resize(1366, 768)
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.close()
        self.app.processEvents()

    def hover(self):
        w = self.window
        move_mouse(w, QPoint(10, w.height() - 15))
        self.app.processEvents()
        move_mouse(w, w.registry_row_rect.center().toPoint())
        self.app.processEvents()
        self.assertTrue(w.label_editor.isVisible())
        return w.label_editor.combo

    def type_label(self, value):
        combo = self.hover()
        combo.lineEdit().setFocus()
        combo.lineEdit().selectAll()
        QTest.keyClicks(combo.lineEdit(), value)
        QTest.keyClick(combo.lineEdit(), Qt.Key.Key_Return)
        self.app.processEvents()

    def shown_registry(self):
        return next(r for r in self.window.visible(['licencia'])[0].rows if r.editable_label)

    def test_hover_opens_editable_catalogue(self):
        combo = self.hover()
        self.assertTrue(combo.isEditable())
        for group, labels in LABEL_GROUPS:
            header_index = combo.findText('— ' + group + ' —')
            self.assertGreaterEqual(header_index, 0)
            self.assertFalse(combo.model().item(header_index).isEnabled())
            for label in labels:
                self.assertGreaterEqual(combo.findText(label), 0)
        self.assertGreaterEqual(combo.findText('CMAR'), 0)

    def test_choose_cmar_in_popup_then_hide(self):
        combo = self.hover()
        combo.showPopup()
        self.app.processEvents()
        index = combo.model().index(combo.findText('CMAR'), 0)
        combo.view().scrollTo(index)
        self.app.processEvents()
        rect = combo.view().visualRect(index)
        QTest.mouseClick(combo.view().viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
        self.app.processEvents()
        self.assertEqual(self.shown_registry().label, 'CLAVE CMAR')
        self.assertFalse(self.window.label_editor.isVisible())
        move_mouse(self.window, self.window.registry_row_rect.center().toPoint())
        self.app.processEvents()
        self.assertFalse(self.window.label_editor.isVisible())

    def test_custom_label_changes_only_visible_caption(self):
        original = list(self.window.data['licencia'].rows)
        self.type_label('Proveedor Pulsia')
        self.assertEqual(self.shown_registry().label, 'CLAVE Proveedor Pulsia')
        self.assertEqual(self.shown_registry().value, REG)
        self.assertEqual(self.window.data['licencia'].rows, original)
        self.assertFalse(self.window.label_editor.isVisible())

    def test_custom_full_caption_not_given_two_clave_prefixes(self):
        self.type_label('CLAVE Contrato cliente')
        self.assertEqual(self.shown_registry().label, 'CLAVE Contrato cliente')

    def test_reset_restores_registry_caption(self):
        self.type_label('CMAR')
        self.assertEqual(self.shown_registry().label, 'CLAVE CMAR')
        self.type_label('REGISTRO')
        self.assertEqual(self.shown_registry().label, 'CLAVE REGISTRO')
        self.assertEqual(self.shown_registry().value, REG)

    def test_escape_cancels_edit_without_exiting_app(self):
        combo = self.hover()
        combo.lineEdit().setText('Uncommitted')
        QTest.keyClick(combo.lineEdit(), Qt.Key.Key_Escape)
        self.app.processEvents()
        self.assertTrue(self.window.isVisible())
        self.assertFalse(self.window.label_editor.isVisible())
        self.assertEqual(self.shown_registry().label, 'CLAVE REGISTRO')

    def test_leaving_without_editing_dismisses_selector(self):
        self.hover()
        self.window.setFocus()
        move_mouse(self.window, QPoint(10, self.window.height() - 15))
        QTest.qWait(300)
        self.app.processEvents()
        self.assertFalse(self.window.label_editor.isVisible())
        self.assertEqual(self.shown_registry().label, 'CLAVE REGISTRO')

    def test_long_caption_reflows_without_clipping(self):
        self.type_label('Referencia proveedor ' + 'X' * 40)
        w = self.window
        size, blocks, measures = w.best_layout(w.frame_geometry()[0])
        pad, icon, gap, _, _ = measures
        metrics = QFontMetricsF(font(size))
        for block in blocks:
            for section in block.sections:
                self.assertLessEqual(w.section_width(section,size) + 2 * pad,
                                     block.rect.width() + 0.1)

    def test_annotation_does_not_transfer_to_new_key(self):
        self.type_label('CMAR')
        self.window.data = data_for('ZZZZZ-12345-FGHIJ-67890-KLMNO')
        self.window.update()
        self.app.processEvents()
        self.assertEqual(self.shown_registry().label, 'CLAVE REGISTRO')

    def test_late_key_change_cannot_receive_open_editor_annotation(self):
        combo = self.hover()
        self.window.data = data_for('ZZZZZ-12345-FGHIJ-67890-KLMNO')
        combo.setEditText('CMAR')
        self.window.label_editor.commit_text()
        self.app.processEvents()
        self.assertEqual(self.shown_registry().label, 'CLAVE REGISTRO')

    def test_no_selector_for_oem_case(self):
        self.window.data = data_for(partial='ZABCD')
        self.window.update()
        self.app.processEvents()
        self.assertTrue(self.window.registry_row_rect.isEmpty())
        move_mouse(self.window, QPoint(300, 250))
        self.app.processEvents()
        self.assertFalse(self.window.label_editor.isVisible())

    def test_escape_from_open_catalogue_cancels_editor(self):
        combo = self.hover()
        combo.showPopup()
        self.app.processEvents()
        QTest.keyClick(combo.view(), Qt.Key.Key_Escape)
        self.app.processEvents()
        self.assertFalse(self.window.label_editor.isVisible())
        self.assertTrue(self.window.isVisible())

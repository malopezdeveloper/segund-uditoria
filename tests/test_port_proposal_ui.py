import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from PySide6.QtWidgets import QApplication
from auditoria.ui import AuditWindow
from auditoria.demo import sections
from auditoria.model import Section
from auditoria.ports import Port, PORT_TYPES
from auditoria.ports_dialog import PortsDialog
from auditoria.port_icons import port_icon


class ProposalInterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.window=AuditWindow(sections(False));self.window.resize(1366,768)
        self.window.show();self.app.processEvents()

    def tearDown(self):self.window.close();self.app.processEvents()

    def deliver(self,counts):
        class Fake:
            pending=set()
            def poll(self):return [Section('puertos','PUERTOS',metadata={'counts':counts,'sources':['Prueba']})]
        self.window.collector=Fake();self.window.poll();self.app.processEvents()

    def test_collector_proposal_is_diagnostic_and_does_not_populate_screen(self):
        self.deliver({'USB-C':2,'HDMI':1})
        self.assertEqual(len(self.window.port_hit_rects),0)
        self.assertEqual(self.window.ports.proposal['counts'],{'USB-C':2,'HDMI':1})
        self.assertEqual(self.window.ports.confirmed,set(self.window.ports.ports))
        self.assertEqual(self.window.ports.title,'Puertos Disponibles')

    def test_late_collector_update_preserves_manual_edits_and_tests(self):
        self.window.ports.configure({'USB-A':1})
        self.window.ports.toggle(Port('USB-A',1))
        self.deliver({'USB-C':4})
        self.assertEqual(self.window.ports.ports,[Port('USB-A',1)])
        self.assertFalse(self.window.ports.checked(Port('USB-A',1)))

    def test_search_filters_catalogue_without_removing_counts(self):
        dialog=PortsDialog(self.window.ports,self.window)
        dialog.inputs['HDMI'].setValue(2)
        dialog.search.setText('USB')
        for row in range(dialog.table.rowCount()):
            name=dialog.table.item(row,0).text()
            self.assertEqual(dialog.table.isRowHidden(row),'usb' not in name.casefold())
        self.assertEqual(dialog.counts['HDMI'],2)
        dialog.close()

    def test_custom_connector_added_once_and_can_be_applied(self):
        dialog=PortsDialog(self.window.ports,self.window)
        dialog.add_custom_name('Puerto de prueba');dialog.add_custom_name('puerto de prueba')
        self.assertEqual(dialog.custom_types,['Puerto de prueba'])
        self.assertEqual(dialog.counts['Puerto de prueba'],2)
        self.window.ports.configure(dialog.counts,custom_types=dialog.custom_types)
        self.window.update();self.app.processEvents()
        self.assertEqual([p.label for _,p in self.window.port_hit_rects],['Puerto de prueba 1','Puerto de prueba 2'])
        dialog.close()

    def test_all_catalogue_and_custom_ports_have_local_icons(self):
        self.assertGreater(len(PORT_TYPES),50)
        for kind in PORT_TYPES+('Puerto propio',):
            self.assertFalse(port_icon(kind).isNull(),kind)
        a=port_icon('USB-A').pixmap(32,32).toImage()
        c=port_icon('USB-C').pixmap(32,32).toImage()
        self.assertNotEqual(a,c)

    def test_timeout_keeps_insertion_test_available(self):
        class Fake:
            pending=set()
            def poll(self):return [Section('puertos','PUERTOS',status='error')]
        self.window.collector=Fake();self.window.poll();self.app.processEvents()
        self.assertIn('Probar puertos',self.window.empty_ports_text())
        self.assertFalse(self.window.port_config_rect.isEmpty())

    def test_priority_ports_are_first_in_catalogue_with_clear_names(self):
        dialog=PortsDialog(self.window.ports,self.window)
        self.assertEqual([dialog.table.item(i,0).text() for i in range(5)],
                         ['USB-A','USB-C','HDMI','Audio (jack)','RJ-45 (LAN)'])
        self.assertEqual(len(dialog.inputs),len(PORT_TYPES))
        dialog.close()

    def test_card_button_opens_same_insertion_test_as_footer(self):
        from unittest.mock import patch
        from PySide6.QtTest import QTest
        from PySide6.QtCore import Qt
        with patch.object(self.window.manual_tests,'start') as start:
            QTest.mouseClick(self.window,Qt.MouseButton.LeftButton,pos=self.window.port_config_rect.center().toPoint())
            start.assert_called_once_with('puertos')

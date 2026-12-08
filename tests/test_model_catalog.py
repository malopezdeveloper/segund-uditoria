import json
import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from auditoria.model_catalog import ModelCatalog,BUILTIN,read_document,machine_identity,template_summary

class ModelCatalogTests(unittest.TestCase):
    def test_seed_has_sources_categories_and_no_optional_as_standard(self):
        doc=read_document(BUILTIN)
        self.assertGreaterEqual(len(doc['models']),67);self.assertFalse(doc['coverage']['complete'])
        self.assertEqual({e['category'] for e in doc['models']},{'portatil','sobremesa','minipc'})
        asus=next(e for e in doc['models'] if e['id'].startswith('asus'))
        self.assertNotIn('USB-C',asus['counts']);self.assertTrue(asus['optional_ports'])
        for entry in doc['models']:
            self.assertTrue(entry['sources']);self.assertEqual(entry['confidence'],'manufacturer')
            self.assertNotIn('verified',entry);self.assertNotIn('serial',entry)

    def test_exact_brand_alias_generation_and_not_fuzzy(self):
        with TemporaryDirectory() as temp:
            catalog=ModelCatalog(user_path=Path(temp)/'user.json')
            found=catalog.find(machine_identity('Dell Inc.','Latitude 5420',category='portatil'))
            self.assertEqual(len(found),1);self.assertEqual(found[0]['counts']['USB-C'],2)
            self.assertEqual(catalog.find(machine_identity('Dell','Latitude E5420',category='portatil')),[])
            self.assertEqual(catalog.find(machine_identity('HP','Latitude 5420',category='portatil')),[])
            ambiguous=catalog.find(machine_identity('Dell','OptiPlex 3080',category='sobremesa'))
            self.assertEqual({e['variant'] for e in ambiguous},{'Micro','SFF','Tower'})

    def test_lenovo_smbios_product_version_does_not_guess_cpu_variant(self):
        with TemporaryDirectory() as temp:
            catalog=ModelCatalog(user_path=Path(temp)/'user.json')
            identity=machine_identity('LENOVO','20S01234','SKU',category='portatil',product_version='ThinkPad T14 Gen 1')
            options=catalog.find(identity)
            self.assertEqual(len(options),2)
            chosen=next(v for v in options if 'Intel' in v['variant'])
            catalog.save(identity,chosen['counts'],chosen['custom_types'],chosen['variant'],template=chosen)
            again=catalog.find(identity)
            self.assertEqual(len(again),3);self.assertTrue(any(v['sources']==chosen['sources'] for v in again))

    def test_user_roundtrip_sku_override_and_backup_without_test_results(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/'user.json';catalog=ModelCatalog(user_path=path)
            identity=machine_identity('HP','Equipo desconocido','SKU-1',category='minipc')
            self.assertEqual(catalog.find(identity),[])
            catalog.save(identity,{'USB-A':3,'Mi conector':1},['Mi conector'],'Variante A')
            self.assertEqual(catalog.find(identity)[0]['counts']['USB-A'],3)
            other=machine_identity('HP','Equipo desconocido','SKU-2',category='minipc')
            self.assertEqual(catalog.find(other),[])
            catalog.save(identity,{'HDMI':1})
            self.assertTrue(Path(str(path)+'.bak').exists())
            self.assertEqual(len(catalog.find(identity)),2);self.assertTrue(any(e['counts']=={'HDMI':1} for e in catalog.find(identity)))
            text=path.read_text();self.assertNotIn('verified',text);self.assertNotIn('serial',text)

    def test_corruption_and_invalid_counts_never_overwrite_existing_file(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/'user.json';catalog=ModelCatalog(user_path=path)
            identity=machine_identity('HP','Mi PC',category='sobremesa')
            path.write_text('{broken')
            with self.assertRaises(ValueError):catalog.save(identity,{'USB-A':2})
            self.assertEqual(path.read_text(),'{broken')
            path.unlink()
            for counts in ({'HDMI':True},{'USB-A':33},{'USB-C':-1}):
                with self.assertRaises(ValueError):catalog.save(identity,counts)
            self.assertFalse(path.exists())
            self.assertIsNone(machine_identity('System manufacturer','System Product Name'))

    def test_edit_builtin_and_add_version_preserve_all_other_models(self):
        with TemporaryDirectory() as temp:
            catalog=ModelCatalog(user_path=Path(temp)/'user.json')
            identity=machine_identity('Dell','Latitude 5420',category='portatil')
            base=catalog.find(identity)[0];total=len(catalog.entries())
            edited=catalog.edit(base,{'USB-A':3,'HDMI':1},variant='Configuración A')
            self.assertEqual(len(catalog.entries()),total)
            self.assertEqual(catalog.find(identity)[0]['counts']['USB-A'],3)
            self.assertEqual(edited['confidence'],'auditor')
            catalog.save(identity,{'USB-A':2},variant='Configuración B')
            self.assertEqual(len(catalog.entries()),total+1)
            self.assertEqual(len(catalog.find(identity)),2)
            self.assertNotIn('verified',catalog.user_path.read_text())

    def test_known_model_skips_port_controller_proposal(self):
        from auditoria.windows import port_inventory
        from unittest.mock import Mock
        wmi=Mock();wmi.query.return_value=[{'Manufacturer':'Dell','Model':'Latitude 5420','PCSystemType':2,'SystemSKUNumber':''}];wmi.optional.return_value=[]
        with TemporaryDirectory() as temp:
            catalog=ModelCatalog(user_path=Path(temp)/'user.json')
            with patch('auditoria.model_catalog.ModelCatalog',return_value=catalog),patch('auditoria.port_detection.collect_port_proposal') as detect:
                result=port_inventory(wmi)
                self.assertTrue(result[0].metadata['catalog_known']);detect.assert_not_called()
            wmi.query.return_value=[{'Manufacturer':'Pruebas','Model':'Sin registrar'}]
            with patch('auditoria.model_catalog.ModelCatalog',return_value=catalog),patch('auditoria.port_detection.collect_port_proposal',return_value={'counts':{'HDMI':1}}) as detect:
                result=port_inventory(wmi);detect.assert_called_once_with(wmi);self.assertEqual(result[0].metadata['counts'],{'HDMI':1})

class ModelCatalogUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])

    def test_unknown_dialog_saves_expectation_without_creating_verified_ports(self):
        from auditoria.demo import sections
        from auditoria.ui import AuditWindow
        from PySide6.QtWidgets import QDialogButtonBox
        from PySide6.QtTest import QTest
        from PySide6.QtCore import Qt
        with TemporaryDirectory() as temp:
            w=AuditWindow(sections(False));w.model_catalog=ModelCatalog(user_path=Path(temp)/'user.json');w.model_catalog_enabled=True;w.ports.detection_state="done"
            w.resize(1366,768);w.show();self.app.processEvents()
            try:
                w.ensure_model_catalog();self.app.processEvents()
                dialog=w.model_dialog;self.assertIsNotNone(dialog)
                dialog.inputs['HDMI'].setValue(1);dialog.inputs['USB-A'].setValue(2)
                QTest.mouseClick(dialog.buttons.button(QDialogButtonBox.StandardButton.Ok),Qt.MouseButton.LeftButton);self.app.processEvents()
                self.assertIsNone(w.model_dialog);self.assertEqual(w.model_entry['counts']['HDMI'],1)
                self.assertEqual(len(w.ports.ports),3);self.assertFalse(any(w.ports.checked(p) for p in w.ports.ports));self.assertIn('BASE (auditor)',w.expected_ports_text())
                self.assertTrue(w.best_layout(w.frame_geometry()[0])[0]>0)
                w.ensure_model_catalog();self.assertIsNone(w.model_dialog)
                from auditoria.audit_context import window_context
                self.assertEqual(len(window_context(w)['ports']),3);self.assertFalse(window_context(w)['port_discovery_only'])
                self.assertTrue(any(r['label']=='BASE DEL MODELO' for s in window_context(w)['sections'] for r in s['rows']))
            finally:w.close()

    def test_cancelling_unknown_does_not_persist_or_repeat_prompt(self):
        from auditoria.demo import sections
        from auditoria.ui import AuditWindow
        with TemporaryDirectory() as temp:
            w=AuditWindow(sections(False));path=Path(temp)/'user.json';w.model_catalog=ModelCatalog(user_path=path);w.model_catalog_enabled=True;w.ports.detection_state="done"
            try:
                w.ensure_model_catalog();self.assertIsNotNone(w.model_dialog);w.model_dialog.reject();self.app.processEvents()
                self.assertFalse(path.exists());self.assertIsNone(w.model_entry)
                w.ensure_model_catalog();self.assertIsNone(w.model_dialog)
                w.ensure_model_catalog(force=True);self.assertIsNotNone(w.model_dialog);w.model_dialog.reject();self.app.processEvents()
            finally:w.close()

    def test_known_template_layout_large_text_and_font_button_do_not_clip(self):
        from auditoria.demo import sections
        from auditoria.ui import AuditWindow
        for width,height in ((1024,768),(1366,768),(1920,1080)):
            w=AuditWindow(sections(True));w.resize(width,height)
            w.model_entry=read_document(BUILTIN)['models'][0];w.show();self.app.processEvents()
            try:
                for block in w.last_blocks:
                    self.assertLessEqual(block.rect.bottom(),w.frame_geometry()[0].bottom()+.1)
                for _ in range(5):w.increase_section_font('puertos')
                self.app.processEvents()
                for rect,row in w.last_text_rects:self.assertTrue(any(r.adjusted(-.1,-.1,.1,.1).contains(rect) for r in w.section_regions.values()))
                self.assertEqual(w.ports.ports,[])
            finally:w.close()

    def test_catalog_manager_lists_and_edits_builtin_without_duplicate_entry(self):
        from auditoria.ports_dialog import ModelsDialog,PortsDialog
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication
        with TemporaryDirectory() as temp:
            catalog=ModelCatalog(user_path=Path(temp)/'user.json');manager=ModelsDialog(catalog)
            try:
                total=manager.table.rowCount();self.assertGreaterEqual(total,67);manager.table.selectRow(0)
                chosen=manager.entries[0]
                def save():
                    dialog=manager.findChild(PortsDialog);dialog.inputs['HDMI'].setValue(2);dialog.accept()
                QTimer.singleShot(0,save);manager.edit_selected()
                self.assertEqual(manager.table.rowCount(),total)
                entry=next(e for e in catalog.entries() if e['id']==chosen['id']);self.assertEqual(entry['counts']['HDMI'],2)
            finally:manager.close()

    def test_unknown_uses_proposal_then_saves_pending_ports(self):
        from auditoria.demo import sections
        from auditoria.ui import AuditWindow
        with TemporaryDirectory() as temp:
            w=AuditWindow(sections(False));w.model_catalog=ModelCatalog(user_path=Path(temp)/'user.json');w.model_catalog_enabled=True
            w.ports.proposal={'counts':{'USB-A':3,'HDMI':1}};w.ports.detection_state='done'
            try:
                w.ensure_model_catalog();dialog=w.model_dialog
                self.assertEqual(dialog.inputs['USB-A'].value(),3);self.assertEqual(dialog.inputs['HDMI'].value(),1)
                dialog.accept();self.app.processEvents()
                self.assertEqual(len(w.ports.ports),4);self.assertFalse(any(w.ports.checked(p) for p in w.ports.ports))
                self.assertTrue(w.model_catalog.user_path.exists())
            finally:w.close()

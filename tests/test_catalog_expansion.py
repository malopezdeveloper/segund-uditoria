"""Regressions for requested workshop models and physical-connector variants."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from auditoria.model_catalog import ModelCatalog,BUILTIN,read_document,machine_identity

class WorkshopCatalogTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.catalog=ModelCatalog(user_path=Path(self.temp.name)/'user.json')

    def find(self,brand,model):return self.catalog.find(machine_identity(brand,model,category='portatil'))

    def test_requested_hp_generations_have_one_hdmi_and_no_fake_displayport(self):
        for model in ('830 G7','830 G8','840 G7','840 G8','840 G9','850 G7','850 G8'):
            with self.subTest(model=model):
                options=self.find('HP','HP EliteBook '+model+' Notebook PC')
                self.assertEqual(len(options),1)
                self.assertEqual(options[0]['counts']['USB-A'],2);self.assertEqual(options[0]['counts']['USB-C'],2)
                self.assertEqual(options[0]['counts']['HDMI'],1);self.assertNotIn('DisplayPort',options[0]['counts'])
        self.assertNotIn('Alimentación DC',self.find('HP','HP EliteBook 840 G9 Notebook PC')[0]['counts'])

    def test_requested_dell_models_preserve_families_and_cpu_variant(self):
        for model in ('5310','5410','5420','5510','7390','7420','3520'):
            with self.subTest(model=model):
                options=self.find('Dell Inc.','Latitude '+model);self.assertTrue(options)
                for e in options:self.assertEqual(e['counts']['HDMI'],1);self.assertNotIn('DisplayPort',e['counts'])
        a=self.find('Dell','Latitude 5310')[0];b=self.find('Dell','Latitude 5310 2-in-1')[0]
        self.assertEqual(a['counts']['RJ45'],1);self.assertNotIn('RJ45',b['counts'])
        options=self.find('Dell','Latitude 3520');self.assertEqual({e['counts'].get('USB-C',0) for e in options},{0,1})
        self.assertEqual(self.find('Dell','Precision 3520')[0]['counts']['VGA'],1)
        self.assertNotIn('VGA',options[0]['counts'])

    def test_t14_l14_generations_are_separate_and_include_intel_amd(self):
        for series in ('T14','L14'):
            self.assertEqual(self.find('Lenovo','ThinkPad '+series),[])
            for gen in range(1,7):
                with self.subTest(series=series,generation=gen):
                    options=self.find('LENOVO',f'ThinkPad {series} Gen {gen}')
                    self.assertEqual(len(options),2)
                    self.assertTrue(any('Intel' in e['variant'] for e in options));self.assertTrue(any('AMD' in e['variant'] for e in options))
                    self.assertTrue(all(e['counts']['HDMI']==1 for e in options))

    def test_expanded_catalog_is_valid_non_exhaustive_and_editable_by_id(self):
        doc=read_document(BUILTIN);self.assertGreaterEqual(len(doc['models']),283);self.assertFalse(doc['coverage']['complete'])
        for brand in ('HP','DELL','LENOVO'):
            self.assertEqual({e['category'] for e in doc['models'] if e['manufacturer']==brand},{'portatil','minipc','sobremesa'})
        for e in doc['models']:self.assertTrue(e['sources']);self.assertNotIn('verified',e)
        self.assertEqual(self.find('Dell','OptiPlex 7060'),[])
        self.assertEqual(self.find('Dell','OptiPlex 7080'),[])
        entry=self.find('HP','HP EliteBook 830 G8 Notebook PC')[0]
        self.catalog.edit(entry,{'USB-A':1,'HDMI':1})
        self.assertEqual(len(self.find('HP','HP EliteBook 830 G8 Notebook PC')),1)
        self.assertEqual(self.find('HP','HP EliteBook 830 G8 Notebook PC')[0]['counts']['USB-A'],1)

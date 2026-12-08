import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import ctypes
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from PySide6.QtWidgets import QApplication
from auditoria.display_ports import PathInfo,ModeInfo,TargetName,video_counts
from auditoria.port_detection import propose_ports
from auditoria.port_profiles import ProfileStore,identity,model_hints,with_model_hints
from auditoria.demo import sections
from auditoria.ui import AuditWindow
from auditoria.model import Section


def target(technology=5,adapter='GPU',number=1,connected=False,connector=None):
    return {'technology':technology,'adapter':adapter,'target':number,'connected':connected,
            'connector':connector,'name_valid':connector is not None}


class DisplayPortTests(unittest.TestCase):
    def test_native_struct_sizes_match_windows_abi(self):
        self.assertEqual(ctypes.sizeof(PathInfo),72)
        self.assertEqual(ctypes.sizeof(ModeInfo),64)
        self.assertEqual(ctypes.sizeof(TargetName),420)

    def test_native_query_requests_all_paths_and_reads_target_descriptors(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from auditoria.display_ports import native_targets,TargetName,U
        calls=[]
        def sizes(flags,np,nm):
            calls.append(flags);np._obj.value=2;nm._obj.value=0;return 0
        def query(flags,np,paths,nm,modes,topology):
            calls.append(flags)
            paths[0].target.adapter.low=1;paths[0].target.id=7;paths[0].target.technology=5
            paths[1].target.adapter.low=1;paths[1].target.id=8
            return 0
        def info(header):
            name=ctypes.cast(header,ctypes.POINTER(TargetName)).contents
            if name.header.id==7:
                name.technology=5;name.connector=0;return 0
            return 1168
        api=SimpleNamespace(GetDisplayConfigBufferSizes=sizes,QueryDisplayConfig=query,DisplayConfigGetDeviceInfo=info)
        with patch('auditoria.display_ports.sys.platform','win32'),patch.object(ctypes,'WinDLL',return_value=api,create=True):
            result=native_targets()
        self.assertEqual(calls,[1,1])
        self.assertEqual(video_counts(result),{})

    def test_disconnected_hdmi_and_deduplication(self):
        records=[target(number=1),target(number=1),target(number=2),target(technology=11)]
        self.assertEqual(video_counts(records),{})
        self.assertEqual(video_counts([target(connected=True,connector=0)]),{'HDMI':1})
        self.assertEqual(video_counts([target(10,number=1,connector=0,connected=True),target(10,number=2,connector=0,connected=True)]),{'DisplayPort':1})

    def test_unknown_inactive_zero_is_not_assumed_vga(self):
        self.assertEqual(video_counts([target(technology=0)]),{})
        self.assertEqual(video_counts([target(technology=0,connected=True)]),{'VGA':1})
        self.assertEqual(video_counts([target(technology=0,connector=0)]),{})

    def test_native_and_wmi_sources_not_added_twice(self):
        proposal=propose_ports([],[],[],[{'VideoOutputTechnology':5}],[],[target()])
        self.assertEqual(proposal['counts'],{})


class ProfileTests(unittest.TestCase):
    def test_exact_model_and_sku_and_no_checks_or_serial(self):
        with TemporaryDirectory() as temp:
            store=ProfileStore(Path(temp)/'perfiles_puertos.json')
            ident=identity('Dell Inc.','Latitude 5420','ABC')
            store.save(ident,{'HDMI':1,'USB-A':2})
            self.assertEqual(store.load(identity('DELL INC.','Latitude 5420','abc'))['counts']['HDMI'],1)
            self.assertIsNone(store.load(identity('Dell Inc.','Latitude 5420','DEF')))
            self.assertIsNone(store.load(identity('Dell Inc.','Latitude 5420','')))
            self.assertNotIn('checks',store.path.read_text())
            self.assertNotIn('serial',store.path.read_text())
            store.save(ident,{'HDMI':0,'VGA':1})
            self.assertEqual(len(store.read()['profiles']),1)
            self.assertTrue(Path(str(store.path)+'.bak').is_file())

    def test_corrupt_store_preserved_and_custom_ports_supported(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/'perfiles_puertos.json';store=ProfileStore(path)
            ident=identity('HP','Modelo','SKU')
            store.save(ident,{'Mi puerto':1},['Mi puerto'])
            self.assertEqual(store.load(ident)['custom_types'],['Mi puerto'])
            path.write_text('{broken')
            with self.assertRaises(ValueError):store.save(ident,{'HDMI':1})
            self.assertEqual(path.read_text(),'{broken')
            self.assertFalse(Path(str(path)+'.lock').exists())

    def test_no_generic_machine_profile_and_verified_hint_only_for_exact_model(self):
        self.assertIsNone(identity('System manufacturer','System Product Name'))
        self.assertEqual(model_hints(identity('Dell Inc.','Latitude 5420')),{'HDMI':1})
        self.assertEqual(model_hints(identity('Dell Inc.','Latitude 5421')), {})
        proposal={'counts':{'HDMI':1},'sources':[]}
        enriched=with_model_hints(with_model_hints(proposal,identity('Dell Inc.','Latitude 5420')),identity('Dell Inc.','Latitude 5420'))
        self.assertEqual(enriched['counts']['HDMI'],1)
        self.assertEqual(len(enriched['sources']),1)
        self.assertEqual(proposal['sources'],[])


class ProfileUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def test_saved_profile_and_late_proposal_never_populate_production_screen(self):
        with TemporaryDirectory() as temp:
            store=ProfileStore(Path(temp)/'profiles.json')
            data=sections(True);data['equipo'].metadata['sku']='SKU1'
            ident=identity('Dell Inc.','Latitude 5420','SKU1')
            store.save(ident,{'HDMI':1,'USB-A':2})
            window=AuditWindow(data,profile_store=store);window.demo=False
            window.apply_port_profile()
            self.assertFalse(window.profile_loaded)
            class Fake:
                pending=set()
                def poll(self):return [Section('puertos','PUERTOS',metadata={'counts':{'DisplayPort':5}})]
            window.collector=Fake();window.poll()
            self.assertEqual(window.ports.counts['HDMI'],0)
            self.assertEqual(window.ports.counts['DisplayPort'],0)
            self.assertEqual(len(window.ports.confirmed),0)
            window.close()

    def test_manual_changes_before_profile_arrival_preserved(self):
        with TemporaryDirectory() as temp:
            store=ProfileStore(Path(temp)/'profiles.json');store.save(identity('Dell Inc.','Latitude 5420'),{'HDMI':1})
            window=AuditWindow(sections(True),profile_store=store);window.demo=False
            window.ports.configure({'VGA':1});window.apply_port_profile()
            self.assertEqual(window.ports.counts['VGA'],1)
            self.assertFalse(window.profile_loaded);window.close()

from tests.qt_helpers import move_mouse
import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from copy import deepcopy
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt,QPoint
from PySide6.QtTest import QTest
from auditoria.device_types import infer_device,DEVICE_TYPES,device_icon
from auditoria.windows import webcams
from auditoria.demo import sections
from auditoria.ui import AuditWindow

class DeviceWebcamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])

    def test_device_inference(self):
        for pc,chassis,expected in [({},[{'ChassisTypes':[30]}],'tablet'),
                ({},[{'ChassisTypes':[11]}],'movil'),({'PCSystemType':2},[],'portatil'),
                ({'Model':'ThinkCentre Tiny'},[],'minipc'),({},[],'sobremesa')]:
            self.assertEqual(infer_device(pc,chassis),expected)

    def test_override_and_icon_click_preserve_collected_data(self):
        data=sections(True);before=deepcopy(data)
        w=AuditWindow(data);w.resize(1366,768);w.show();self.app.processEvents()
        for kind in DEVICE_TYPES:
            self.assertFalse(device_icon(kind).isNull())
            w.set_device_type(kind);self.assertEqual(w.current_device(),kind)
        self.assertEqual(data,before)
        with patch.object(w,'choose_device') as choose:
            QTest.mouseClick(w,Qt.MouseButton.LeftButton,pos=w.device_rect.center().toPoint())
            choose.assert_called_once()
        w.close()

    def test_webcam_deduplicates_and_excludes_scanner(self):
        class Provider:
            def query(self,q):
                camera={'Name':'Integrated Camera','PNPDeviceID':'cam1','PNPClass':'Camera','ConfigManagerErrorCode':0}
                return [camera,camera,{'Name':'Scanner','PNPClass':'Image'},
                        {'Name':'IR Camera','PNPDeviceID':'cam2','PNPClass':'Camera','ConfigManagerErrorCode':22}]
        result=webcams(Provider())[0]
        self.assertEqual(len(result.rows),2)
        self.assertIn('Detectada',result.rows[0].value)
        self.assertIn('Deshabilitada',result.rows[1].value)
        self.assertNotIn('PASS',str(result.rows))

    def test_absent_webcam_hidden(self):
        class Provider:
            def query(self,q):return []
        self.assertEqual(webcams(Provider())[0].status,'hidden')

    def test_camera_is_below_screen_and_network_hover_is_independent_of_success(self):
        w=AuditWindow(sections(True));w.resize(1366,768);w.show();self.app.processEvents()
        labels=[row.label for _,row in w.last_text_rects]
        self.assertGreater(labels.index('WEBCAM 1'),labels.index('PANTALLA 1'))
        w.internet.set_state('ok')
        move_mouse(w,w.internet_rect.center().toPoint());self.app.processEvents()
        self.assertTrue(w.internet_hover)
        self.assertEqual(w.internet.state,'ok')
        image=w.grab().toImage();rect=w.internet_rect
        # Success check remains green at the right even while the button glows red.
        green=sum(image.pixelColor(x,y).green()>image.pixelColor(x,y).red()+30
                  for x in range(int(rect.right()-20),int(rect.right()-2))
                  for y in range(int(rect.top()),int(rect.bottom())))
        self.assertGreater(green,0)
        move_mouse(w,QPoint(5,5));self.app.processEvents()
        self.assertFalse(w.internet_hover)
        w.close()

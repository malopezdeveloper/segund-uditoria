"""Acciones explícitas del técnico: ping asíncrono y apagado de Windows."""
import os
import logging
import re
import subprocess
from PySide6.QtCore import QObject, QProcess, QTimer, Signal


def echo_received(output, exit_code, normal_exit=True):
    # Windows puede devolver 0 para un mensaje de destino inaccesible.
    return normal_exit and exit_code == 0 and bool(re.search(rb'\bttl[= ]\d+',output,re.I))


def windows_tool(name):
    return os.path.join(os.environ.get('SystemRoot',r'C:\Windows'),'System32',name)


class InternetProbe(QObject):
    changed = Signal(str)

    def __init__(self,parent=None):
        super().__init__(parent)
        self.state='idle'
        self.process=QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.failed)
        self.deadline=QTimer(self);self.deadline.setSingleShot(True)
        self.deadline.setInterval(4000);self.deadline.timeout.connect(self.timed_out)

    def set_state(self,state):
        self.state=state;self.changed.emit(state)

    def start(self):
        if self.process.state()!=QProcess.ProcessState.NotRunning:return
        self.process.readAllStandardOutput()
        self.set_state('running')
        self.deadline.start()
        if os.name=='nt':
            self.process.start(windows_tool('PING.EXE'),['-n','1','-w','1500','8.8.8.8'])
        else:
            self.process.start('ping',['-n','-c','1','-W','2','8.8.8.8'])

    def finished(self,code,status):
        self.deadline.stop()
        if self.state!='running':return
        output=bytes(self.process.readAllStandardOutput())
        success=echo_received(output,code,status==QProcess.ExitStatus.NormalExit)
        logging.getLogger(__name__).info('Ping 8.8.8.8 finalizado: success=%s; exit=%s; status=%s',success,code,status)
        self.set_state('ok' if success else 'failed')

    def failed(self,error):
        self.deadline.stop()
        logging.getLogger(__name__).warning('No se pudo ejecutar ping: error=%s',error)
        if self.state=='running':self.set_state('failed')

    def timed_out(self):
        logging.getLogger(__name__).warning('Ping 8.8.8.8 agotó tiempo (4s)')
        self.set_state('failed');self.process.kill()

    def stop(self):
        self.deadline.stop()
        if self.process.state()!=QProcess.ProcessState.NotRunning:
            self.set_state('idle');self.process.kill()


def shutdown_windows():
    if os.name!='nt':raise OSError('El apagado sólo está disponible en Windows.')
    # No /f: no fuerza el cierre de aplicaciones con documentos sin guardar.
    subprocess.Popen([windows_tool('shutdown.exe'),'/s','/t','0'],
                     creationflags=subprocess.CREATE_NO_WINDOW)

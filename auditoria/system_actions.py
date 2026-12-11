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


class ActivationProbe(QObject):
    changed=Signal()
    observed=Signal(object)

    def __init__(self,parent,session_log):
        super().__init__(parent)
        self.session_log=session_log;self.running=False;self.buffer=b'';self.message='Comprobar activación'
        self.process=QProcess(self)
        self.process.readyReadStandardOutput.connect(self.read)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(lambda error:self.finish('Error · revisar log'))
        self.deadline=QTimer(self);self.deadline.setSingleShot(True);self.deadline.setInterval(75000)
        self.deadline.timeout.connect(self.timeout)

    def start(self):
        if self.running:return
        if os.name!='nt' or not self.session_log:
            self.finish('Sólo Windows · requiere log');return
        from .manual_tests import helper_path
        helper=helper_path().parent/'comprobar_activacion.ps1'
        if not helper.is_file():self.finish('Falta auxiliar · recompila');return
        self.buffer=b'';self.running=True;self.message='Comprobando…';self.changed.emit();self.deadline.start()
        self.process.start(windows_tool('WindowsPowerShell/v1.0/powershell.exe'),['-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(helper),'-LogPath',str(self.session_log.path),'-SessionId',self.session_log.session])

    def read(self):
        import base64,json
        self.buffer+=bytes(self.process.readAllStandardOutput())
        while b'\n' in self.buffer:
            line,self.buffer=self.buffer.split(b'\n',1)
            if line.startswith(b'AUDIT_ACTIVATION:'):
                try:
                    packet=json.loads(base64.b64decode(line.split(b':',1)[1]))
                    if type(packet.get('state')) is int and packet['state'] in range(7):self.observed.emit(packet['state'])
                except (ValueError,TypeError):logging.warning('Respuesta de activación no válida')

    def finish(self,message):
        self.deadline.stop();self.running=False;self.message=message;self.changed.emit()

    def finished(self,code,status):
        self.read()
        if not self.running:return
        self.finish('Volver a comprobar' if code==0 else 'Error · revisar log')

    def timeout(self):
        logging.warning('Comprobación activación agotó 75 segundos');self.process.kill();self.finish('Tiempo agotado · revisar log')

    def stop(self):
        self.deadline.stop()
        if self.process.state()!=QProcess.ProcessState.NotRunning:self.process.kill()
        self.running=False


def apply_activation(section,state):
    from dataclasses import replace
    states={0:'SIN LICENCIA',1:'ACTIVADO',2:'EN GRACIA',3:'EN GRACIA',4:'NO ORIGINAL',5:'SIN ACTIVAR',6:'EN GRACIA'}
    if not section or type(state) is not int or state not in states:return section
    rows=[replace(row,value=row.value.rsplit('|',1)[0].rstrip()+' | '+states[state],tone='good' if state==1 else 'warning') if row.label=='WINDOWS' and '|' in row.value else row for row in section.rows]
    return replace(section,rows=rows)

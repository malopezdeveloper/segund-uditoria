"""Launch isolated native tests without blocking hardware collection or painting."""
import logging
import os
from pathlib import Path
import sys
from PySide6.QtCore import QObject, QProcess, Signal
from .test_results import decode_result
from .snapshots import application_directory
from .audit_context import encode_context
from .port_verification import decode_port_packet,MAX_PACKET

MODES=(('pantalla','▣ Pantalla'),('audio','♫ Audio'),('teclado','⌨ Teclado'),
       ('webcam','◉ Webcam'),('microfono','● Micrófono'),('touchpad','Touchpad'),
       ('wifi','Wi-Fi'),('bluetooth','Bluetooth'),('puertos','Probar puertos'),('inventario','Dispositivos'),('avanzada','Auditoría avanzada'))


def helper_path():
    root=Path(sys._MEIPASS)/'manual_tests' if getattr(sys,'frozen',False) else application_directory()/'Scripts'
    return root/'pruebas_hardware.ps1'


def command(mode, log_path, session):
    if mode not in dict(MODES) and mode not in ('informe','portwatch'):raise ValueError('Prueba desconocida')
    executable=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32/WindowsPowerShell/v1.0/powershell.exe'
    return str(executable), ['-NoProfile','-STA','-WindowStyle','Hidden','-ExecutionPolicy','Bypass',
        '-File',str(helper_path()),'-Mode',mode,'-LogPath',str(log_path),'-SessionId',session]


class ManualTests(QObject):
    failed=Signal(str)
    changed=Signal()
    evaluated=Signal(str,str)
    ports_changed=Signal(object)
    ports_inventory_changed=Signal(object)
    ports_evaluated=Signal(str)
    def __init__(self,parent,session_log):
        super().__init__(parent)
        self.session_log=session_log
        self.process=None
        self.stopping=False
        self.context_provider=None
        self.report_directory=None
        self.mode=None
        self.results={}
        self.result_details={}
        self._output=bytearray()
        self._expected_ports={}

    @property
    def running(self):return self.process is not None

    def start(self,mode):
        if self.running:
            self.failed.emit('Cierra la prueba actual antes de abrir otra.');return
        if sys.platform!='win32':
            self.failed.emit('Las pruebas de hardware requieren Windows.');return
        if not self.session_log or not self.session_log.path:
            self.failed.emit('No se puede iniciar la prueba sin un log de diagnóstico. Revisa permisos.');return
        if not helper_path().is_file():
            logging.error('Falta el auxiliar de pruebas: %s',helper_path())
            self.failed.emit('Falta el auxiliar de pruebas. Copia Scripts completo o vuelve a compilar el EXE.');return
        self.stopping=False
        executable,args=command(mode,self.session_log.path,self.session_log.session)
        payload=None
        if mode in ('avanzada','puertos','informe','portwatch') and self.context_provider:
            try:
                context=self.context_provider();payload=encode_context(context)
                self._expected_ports={p["label"]:p["kind"] for p in context.get("ports",[])}
            except (ValueError,TypeError) as exc:
                logging.error('No se pudo preparar el resumen avanzado: %s',type(exc).__name__)
                self.failed.emit('No se pudo preparar el resumen de datos. Consulta el log.');return
            args.append('-SnapshotStdin')
        if mode=='informe':
            args += ['-ReportDirectory',str(self.report_directory or application_directory()/'snapshoot')]
        process=QProcess(self);self.process=process;self.mode=mode
        if payload is not None:
            def send_context():
                process.write(payload)
                process.closeWriteChannel()
            process.started.connect(send_context)
        self._output.clear()
        process.readyReadStandardOutput.connect(lambda:self._read_output(process))
        process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        process.errorOccurred.connect(lambda error:self._error(process,error))
        process.finished.connect(lambda code,status:self._finished(process,code,status))
        logging.info('Iniciando prueba manual: %s',mode)
        process.start(executable,args);self.changed.emit()

    def _read_output(self,process):
        self._output.extend(bytes(process.readAllStandardOutput()))
        while b'\n' in self._output:
            line,_,remaining=self._output.partition(b'\n');self._output=bytearray(remaining)
            try:
                result=decode_result(bytes(line))
                if result is not None:
                    self.result_details[result.test]=result
                    logging.info('Resultado %s: %s; origen=%s',result.test,result.verdict,result.method)
                    continue
                packet=decode_port_packet(bytes(line),self._expected_ports,with_verdict=True,with_inventory=True)
                if packet is not None:
                    rows,verdict,edited=packet
                    if edited and {label:p["kind"] for label,p in rows.items()}!=self._expected_ports:
                        self._expected_ports={label:p["kind"] for label,p in rows.items()};self.ports_inventory_changed.emit(rows)
                    self.ports_changed.emit(rows)
                    if verdict:self.ports_evaluated.emit(verdict)
            except (ValueError,TypeError,KeyError) as exc:logging.warning('Resultado de puertos rechazado: %s',type(exc).__name__)
        if len(self._output)>MAX_PACKET:self._output.clear();logging.warning('Salida de pruebas descartada por tamaño')

    def _error(self,process,error):
        logging.error('Prueba %s: %s',self.mode,process.errorString())
        if error==QProcess.ProcessError.FailedToStart:
            self.failed.emit('No se pudo iniciar la prueba. Consulta el log del equipo.')
            self._release(process)

    def _finished(self,process,code,status):
        if isinstance(process,QProcess):self._read_output(process)
        # Do not log stdout: it may include speech/camera or user-specific data.
        if code in (20,21) and status==QProcess.ExitStatus.NormalExit and not self.stopping:
            self.results[self.mode]='OK' if code==20 else 'F'
            logging.info('Resultado %s: %s; origen=%s',self.mode,self.results[self.mode],self.result_details[self.mode].method if self.mode in self.result_details else 'manual (auxiliar anterior)')
            self.evaluated.emit(self.mode,self.results[self.mode])
        elif (code or status==QProcess.ExitStatus.CrashExit) and not self.stopping:
            logging.error('Prueba %s terminó con código=%s estado=%s',self.mode,code,status)
            self.failed.emit('No se pudo completar el informe del equipo. Consulta el log de incidencias en snapshoot.' if self.mode=='informe' else 'La prueba no pudo finalizar. Consulta el log del equipo en snapshoot.')
        else:logging.info('Prueba manual cerrada: %s',self.mode)
        self._release(process)

    def _release(self,process):
        if self.process is process:
            self.process=None;self.mode=None
        process.deleteLater();self.changed.emit()

    def stop(self):
        self.stopping=True
        process=self.process
        if process and process.state()!=QProcess.ProcessState.NotRunning:
            logging.warning('Cierre de auditoría con prueba abierta: %s',self.mode)
            process.terminate()
            if not process.waitForFinished(700):process.kill();process.waitForFinished(700)

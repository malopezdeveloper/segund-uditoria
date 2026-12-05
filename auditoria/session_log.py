"""Per-machine session log; keep early failures when the serial arrives later."""
from contextlib import contextmanager
from datetime import datetime
import sys
import logging
import platform
from pathlib import Path
import tempfile
import threading
import uuid
from .diagnostics import SafeFormatter
from .snapshots import application_directory


def safe_serial(value):
    import re
    value=str(value or '').strip()
    if value.upper() in {'', 'N/D', 'CONSULTANDO…', 'CONSULTANDO...', 'NO DISPONIBLE'}:
        value='SN_NO_DISPONIBLE'
    value=re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_',value).strip(' .')[:100]
    return value or 'SN_NO_DISPONIBLE'


@contextmanager
def shared_log_gate():
    """Use the same Windows mutex as the PowerShell child and C# logger."""
    if sys.platform!='win32':
        yield
        return
    import ctypes as c
    from ctypes import wintypes as w
    api=c.WinDLL('kernel32',use_last_error=True)
    api.CreateMutexW.argtypes=[c.c_void_p,w.BOOL,w.LPCWSTR];api.CreateMutexW.restype=w.HANDLE
    api.WaitForSingleObject.argtypes=[w.HANDLE,w.DWORD];api.WaitForSingleObject.restype=w.DWORD
    api.ReleaseMutex.argtypes=[w.HANDLE];api.CloseHandle.argtypes=[w.HANDLE]
    handle=api.CreateMutexW(None,False,'SegundaAuditoriaDiagnosticLog')
    if not handle:raise c.WinError(c.get_last_error())
    held=False
    try:
        held=api.WaitForSingleObject(handle,2000) in (0,0x80)
        if not held:raise OSError('No se pudo adquirir el bloqueo del log en 2 segundos')
        yield
    finally:
        if held:api.ReleaseMutex(handle)
        api.CloseHandle(handle)


class SharedFileHandler(logging.FileHandler):
    def emit(self,record):
        try:
            with shared_log_gate():super().emit(record)
        except OSError:self.handleError(record)


class SessionLog:
    def __init__(self, directory=None):
        self.session=uuid.uuid4().hex[:12]
        self.stamp=datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'_'+self.session
        self.serial='SN_NO_DISPONIBLE'
        self.handler=None
        self.path=None
        self.lock=threading.RLock()
        failures=[]
        for root in (Path(directory) if directory is not None else application_directory(),
                     Path(tempfile.gettempdir())/'SegundaAuditoria'):
            try:
                self.directory=root/'snapshoot'
                self.directory.mkdir(parents=True,exist_ok=True)
                self.path=self.directory/f'{self.serial}_{self.stamp}.log'
                self.handler=SharedFileHandler(self.path,encoding='utf-8',delay=True)
                # Probe before delay=True so read-only USB errors are caught here.
                with self.path.open('a',encoding='utf-8'):pass
                self.handler.setFormatter(SafeFormatter('%(asctime)s %(levelname)s pid=%(process)d thread=%(threadName)s %(name)s: %(message)s'))
                logging.getLogger().addHandler(self.handler)
                logging.getLogger().setLevel(logging.INFO)
                logging.info('Inicio sesión=%s; sistema=%s; arquitectura=%s; Python=%s; log=%s',self.session,platform.platform(),platform.machine(),platform.python_version(),self.path)
                for failure in failures:logging.warning('Log junto a aplicación no escribible: %s',failure)
                break
            except OSError as exc:
                failures.append(str(exc));self.path=None
                if self.handler:self.handler.close()
                self.handler=None
        if self.path is None:logging.error('No se pudo crear log: %s',failures)

    def set_serial(self, serial):
        name=safe_serial(serial)
        if name==self.serial or not self.handler or not self.path:return
        if name=='SN_NO_DISPONIBLE' and self.serial!=name:return
        with self.lock:
            self.handler.acquire()
            try:
                target=self.directory/f'{name}_{self.stamp}.log'
                self.handler.close()
                with shared_log_gate():self.path.rename(target)
                self.path=target
                self.handler.baseFilename=str(target.resolve())
                self.serial=name
            except OSError:
                logging.getLogger(__name__).exception('No se pudo identificar el log con el SN')
            finally:self.handler.release()
        logging.info('Identificación de sesión SN=%s; log=%s',name,self.path)

    def close(self):
        if self.handler:
            logging.getLogger().removeHandler(self.handler)
            self.handler.close()

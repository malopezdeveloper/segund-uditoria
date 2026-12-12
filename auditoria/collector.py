"""Trabajo en hilos daemon: el proveedor WMI no bloquea la ventana ni su cierre."""
import logging
import sys
from .diagnostics import error_details
from queue import Queue
from threading import Thread
from time import monotonic
from .model import Row, Section
from .windows import COLLECTORS, session

TIMEOUT = 25.0
TITLES = {'equipo': 'EQUIPO', 'licencia': 'WINDOWS Y LICENCIA', 'ram': 'MEMORIA RAM',
          'discos': 'ALMACENAMIENTO', 'bateria': 'BATERÍA', 'pantalla': 'PANTALLA', 'puertos': 'PUERTOS', 'webcam':'WEBCAM'}


class Collector:
    def __init__(self,isolated=None):
        self.isolated=(sys.platform=='win32') if isolated is None else isolated
        self.readers={}
        self.queue = Queue()
        self.started = monotonic()
        self.pending = set(COLLECTORS)
        self.timed_out = set()
        self.threads = []
        self.last_sections = {}

    def start(self):
        self.started = monotonic()
        for name, function in COLLECTORS.items():
            if self.isolated:
                from .workers import ProcessReader
                reader=ProcessReader(name);self.readers[name]=reader
                try:reader.start()
                except Exception as exc:
                    self.queue.put(('error',name,error_details(exc)));self.queue.put(('done',name,None))
                continue
            thread = Thread(target=self._run, args=(name, function), daemon=True, name=f'WMI-{name}')
            self.threads.append(thread)
            thread.start()

    def _run(self, name, function):
        try:
            with session() as wmi:
                for section in function(wmi):
                    self.queue.put(('section', name, section))
        except Exception as exc:
            logging.getLogger(__name__).error('Recolector fallido: grupo=%s; %s',name,error_details(exc))
            self.queue.put(('section', name, Section(name, TITLES[name],
                           [Row(TITLES[name], 'NO DISPONIBLE', 'warning', 'warning')], 'error')))
            if name == 'equipo':
                self.queue.put(('section', name, Section('pantalla', 'PANTALLA', [], 'hidden')))
        finally:
            self.queue.put(('done', name, None))

    def poll(self) -> list[Section]:
        from queue import Empty
        changed = []
        for reader in self.readers.values():
            for event in reader.drain():self.queue.put(event)
        while True:
            try:
                kind, name, section = self.queue.get_nowait()
            except Empty:
                break
            if name in self.timed_out:
                continue
            if kind == 'done':
                self.pending.discard(name)
                if name in self.readers:self.readers[name].close()
            elif kind == 'error':
                changed.append(Section(name,TITLES[name],[Row(TITLES[name],'NO DISPONIBLE','warning','warning')],'error'))
                if name=='equipo':changed.append(Section('pantalla','PANTALLA',[],'hidden'))
            else:
                self.last_sections[name]=section
                changed.append(section)
        if monotonic() - self.started >= TIMEOUT:
            for name in sorted(self.pending):
                logging.getLogger(__name__).error('Recolector agotó tiempo: grupo=%s; límite=%ss',name,TIMEOUT)
                self.timed_out.add(name)
                if name in self.readers:self.readers[name].close()
                cached=self.last_sections.get(name)
                if name=='discos' and cached and cached.rows:
                    changed.append(Section(name,TITLES[name],cached.rows+[Row('SMART','N/D · tiempo agotado','disk','warning')],'error'))
                else:
                    changed.append(Section(name, TITLES[name], [Row(TITLES[name],
                                    'NO DISPONIBLE · tiempo agotado', 'warning', 'warning')], 'error'))
                if name == 'equipo':
                    changed.append(Section('pantalla', 'PANTALLA', [], 'hidden'))
            self.pending.clear()
        return changed


    def close(self):
        for reader in self.readers.values():reader.close()


class BatteryProbe:
    """Refresh telemetry independently; never overlap workers or block the window."""
    def __init__(self,reader=None,clock=monotonic,interval=2.0):
        self.queue=Queue();self.worker=None;self.next=0;self.started=0;self.warned=False
        self.reader=reader or self._read;self.clock=clock;self.interval=interval
        self.process_reader=None
        if reader is None and sys.platform=='win32':
            from .workers import ProcessReader
            self.process_reader=ProcessReader('bateria',clock=clock)

    @staticmethod
    def _read():
        from .windows import batteries
        with session() as provider:return batteries(provider)[0]

    def poll(self):
        if self.process_reader is not None:return self._poll_process()
        from queue import Empty
        result=None
        while True:
            try:result=self.queue.get_nowait()
            except Empty:break
        now=self.clock()
        if self.worker and self.worker.is_alive():
            if now-self.started>TIMEOUT and not self.warned:
                self.warned=True;logging.warning('Actualización de batería lenta; se mantiene lectura CA independiente')
                result=Section('bateria','BATERÍA',[Row('BATERÍA','Telemetría sin actualizar · controlador lento','battery','warning')],'error')
        elif now>=self.next:
            self.started=now;self.next=now+self.interval;self.warned=False
            self.worker=Thread(target=self._run,daemon=True,name='Bateria-en-vivo');self.worker.start()
        return result

    def _run(self):
        try:result=self.reader()
        except Exception as exc:
            logging.error('Actualización de batería fallida: %s',error_details(exc))
            result=Section('bateria','BATERÍA',[Row('BATERÍA','Telemetría no disponible · reintentando','battery','warning')],'error')
        self.queue.put(result)


    def _poll_process(self):
        reader=self.process_reader;result=None;now=self.clock()
        for kind,name,value in reader.drain():
            if kind=='section':result=value
            elif kind=='error':
                logging.error('Lectura batería: %s',value)
                result=Section('bateria','BATERÍA',[Row('BATERÍA','Telemetría no disponible · reintentando','battery','warning')],'error')
        if reader.busy and now-reader.started>=TIMEOUT:
            reader.close();self.next=now+self.interval
            logging.warning('Batería: proveedor detenido al agotar tiempo; se podrá reintentar')
            result=Section('bateria','BATERÍA',[Row('BATERÍA','Telemetría sin actualizar · reintentando','battery','warning')],'error')
        if not reader.busy and now>=self.next:
            reader.start();self.next=now+self.interval
        return result

    def close(self):
        if self.process_reader is not None:self.process_reader.close()

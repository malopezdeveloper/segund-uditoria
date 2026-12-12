"""Restartable Windows readers. A stuck provider is confined to its own process."""
import logging
import logging.handlers
import multiprocessing
from queue import Empty
from time import monotonic


def _serve(group, requests, output):
    root=logging.getLogger()
    root.handlers=[_WorkerLog(output,group)]
    root.setLevel(logging.INFO)
    while requests.get()=='read':
        try:
            from .windows import session, COLLECTORS
            with session() as provider:
                if group=='opcionales':
                    from .optional_hardware import detect
                    output.put(('value',group,detect(provider)))
                else:
                    for section in COLLECTORS[group](provider):output.put(('section',group,section))
        except Exception as exc:
            logging.exception('Proveedor %s falló',group)
            output.put(('error',group,type(exc).__name__+': '+str(exc)))
        finally:
            output.put(('done',group,None))


class _WorkerLog(logging.handlers.QueueHandler):
    def __init__(self,output,group):
        super().__init__(output);self.group=group

    def enqueue(self,record):self.queue.put(('log',self.group,record))


class ProcessReader:
    def __init__(self,group,context=None,clock=monotonic):
        self.group=group;self.context=context or multiprocessing.get_context('spawn')
        self.clock=clock;self.process=None;self.busy=False;self.started=0
        self.requests=None;self.output=None

    def start(self):
        if self.busy:return
        if self.process is None or not self.process.is_alive():
            self.close()
            self.requests=self.context.Queue();self.output=self.context.Queue()
            self.process=self.context.Process(target=_serve,args=(self.group,self.requests,self.output),daemon=True,name='Audit-'+self.group)
            self.process.start()
        self.started=self.clock();self.busy=True;self.requests.put('read')

    def drain(self):
        if self.output is None:return []
        events=[]
        while True:
            try:event=self.output.get_nowait()
            except Empty:break
            if event[0]=='log':logging.getLogger(event[2].name).handle(event[2])
            else:
                events.append(event)
                if event[0]=='done':self.busy=False
        if self.busy and self.process is not None and not self.process.is_alive():
            # Queue feeders may flush after process exit: allow caller to poll again
            # only for a normal exit; abnormal termination has no useful late result.
            if self.process.exitcode not in (None,0):
                self.busy=False;events.extend([('error',self.group,'Proceso del proveedor finalizado inesperadamente'),('done',self.group,None)])
        return events

    def close(self):
        process=self.process
        if process is not None:
            if process.is_alive():
                process.terminate();process.join(.1)
                if process.is_alive():process.kill();process.join(.1)
            else:process.join(0)
            if not process.is_alive():process.close()
        for channel in (self.requests,self.output):
            if channel is not None:
                channel.cancel_join_thread();channel.close()
        self.process=None;self.requests=None;self.output=None;self.busy=False

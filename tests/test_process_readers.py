import time
import unittest
from auditoria.workers import ProcessReader
from auditoria.collector import Collector,TIMEOUT
from auditoria.model import Section,Row


def hang(group,requests,output):
    requests.get();output.put(('section',group,Section(group,'test',[Row('SN','EARLY')])))
    time.sleep(60)


class ProcessReadersTests(unittest.TestCase):
    def test_timeout_terminates_provider_and_can_restart(self):
        import multiprocessing
        context=multiprocessing.get_context('spawn')
        class Factory:
            Queue=context.Queue
            def Process(self,**kwargs):
                kwargs['target']=hang
                return context.Process(**kwargs)
        reader=ProcessReader('discos',context=Factory())
        try:
            reader.start();old=reader.process
            deadline=time.monotonic()+8;events=[]
            while not events and time.monotonic()<deadline:
                events=reader.drain();time.sleep(.02)
            self.assertTrue(events)
            collector=Collector(isolated=True);collector.readers={'discos':reader};collector.pending={'discos'}
            collector.queue.put(events[0]);collector.started=time.monotonic()-TIMEOUT-1
            result=collector.poll()[0]
            self.assertIn('EARLY',result.rows[0].value)
            self.assertFalse(collector.pending);self.assertIsNone(reader.process)
            reader.start();self.assertIsNot(reader.process,old)
        finally:reader.close()

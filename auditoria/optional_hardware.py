"""Presence gates for optional tests. A generic mouse is not evidence of a touchpad."""
import logging
import re
from queue import Queue, Empty
from threading import Thread
from time import monotonic

TOUCHPAD_NAME=re.compile(r'touch\s*pad|track\s*pad|glide\s*point|panel\s+t[aá]ctil|pav[eé]\s+tactile',re.I)
TOUCHPAD_HID=re.compile(r'HID_DEVICE_UP:000D_U:0005(?:\b|$)',re.I)

def touchpad_record(row):
    if row.get('Present') is False or row.get('ConfigManagerErrorCode') in (24,45):return False
    if row.get('PointingType') in (6,7):return True
    if TOUCHPAD_NAME.search(str(row.get('Name') or row.get('Description') or '')):return True
    ids=[row.get('PNPDeviceID') or '']
    for key in ('HardwareID','CompatibleID'):
        value=row.get(key) or []
        ids.extend([value] if isinstance(value,str) else value)
    return any(TOUCHPAD_HID.search(str(value)) for value in ids)

def detect(provider):
    state={'touchpad':None,'battery':None,'external_power':None,'pending':False,'evidence':[],'errors':[],'keyboards':[],'microphones':[],'speakers':[],'touchpads':[]}
    good=0;found=False
    queries=("SELECT Name, Description, PointingType, PNPDeviceID, ConfigManagerErrorCode FROM Win32_PointingDevice",
             "SELECT Name, PNPClass, PNPDeviceID, HardwareID, CompatibleID, Present, ConfigManagerErrorCode FROM Win32_PnPEntity WHERE Present=True")
    for query in queries:
        try:
            rows=provider.query(query)
            for row in rows:
                name=' '.join(str(row.get('Name') or row.get('Description') or '').split())
                present=row.get('Present') is not False and row.get('ConfigManagerErrorCode') not in (24,45)
                category=str(row.get('PNPClass') or '').lower()
                if present and category=='keyboard' and name and name not in state['keyboards']:state['keyboards'].append(name)
                if present and category=='audioendpoint' and re.search(r'microphone|micr[oó]fono|microfon|mikrofon',name,re.I) and name not in state['microphones']:state['microphones'].append(name)
                if present and category=='audioendpoint' and re.search(r'altavoces|altavoz|speakers?|haut.parleurs?|lautsprecher|alto.falantes?',name,re.I) and name not in state['speakers']:state['speakers'].append(name)
                if touchpad_record(row):
                    found=True;state['evidence'].append('Touchpad: '+str(row.get('Name') or row.get('PNPDeviceID') or 'HID 0D/05'))
                    if name and name not in state['touchpads']:state['touchpads'].append(name)
                if row.get('Present') is not False and row.get('ConfigManagerErrorCode') not in (24,45) and re.search(r'ACPI\\ACPI0003(?:\\|$)',str(row.get('PNPDeviceID') or ''),re.I):
                    state['external_power']=True;state['evidence'].append('Adaptador CA publicado por ACPI')
            good+=1
        except Exception as exc:state['errors'].append(query+' | '+type(exc).__name__+': '+str(exc))
    state['touchpad']=True if found else False if good==len(queries) else None
    try:state['battery']=bool(provider.query('SELECT DeviceID FROM Win32_Battery'))
    except Exception as exc:state['errors'].append('Batería: '+type(exc).__name__+': '+str(exc))
    return state

def resolve(raw,device,battery_present=False,overrides=None):
    result=dict(raw or {});overrides=overrides or {}
    result.setdefault('touchpad',None);result.setdefault('battery',None);result.setdefault('external_power',None)
    if result['battery'] is None and battery_present:result['battery']=True
    if device=='sobremesa' and result['battery'] is not True:result['external_power']=False
    if result['external_power'] is None:
        if result['battery'] is True or device in ('portatil','minipc','tablet','movil'):result['external_power']=True;result['power_basis']='Tipo de equipo / batería; no identifica físicamente el cargador'
        elif device=='sobremesa' and result['battery'] is not True:result['external_power']=False
    result['power_override']=overrides.get('external_power')
    for key,value in overrides.items():
        if key in ('touchpad','battery','external_power') and type(value) is bool:
            result[key]=value;result['pending']=False
            result['evidence']=list(result.get('evidence') or [])+['Corrección del técnico: '+key+'='+str(value)]
    return result

class PresenceProbe:
    """One COM worker at a time; late/failed reads never block the UI or become a PASS."""
    def __init__(self):
        import sys
        self.queue=Queue();self.worker=None;self.next=0;self.started=0;self.warned=False;self.last=None
        self.process_reader=None
        if sys.platform=='win32':
            from .workers import ProcessReader
            self.process_reader=ProcessReader('opcionales')
    def refresh(self):self.next=0
    def poll(self):
        if self.process_reader is not None:return self._poll_process()
        result=None
        while True:
            try:result=self.queue.get_nowait()
            except Empty:break
        if self.worker and self.worker.is_alive():
            if monotonic()-self.started>20 and not self.warned:
                logging.warning('Detección de hardware opcional lenta; no se supone presencia ni ausencia');self.warned=True
        elif monotonic()>=self.next:
            self.started=monotonic();self.next=self.started+12;self.warned=False
            self.worker=Thread(target=self._run,daemon=True,name='Hardware-opcional');self.worker.start()
        return result
    def _run(self):
        try:
            from .windows import session
            with session() as provider:result=detect(provider)
        except Exception as exc:result={'touchpad':None,'battery':None,'external_power':None,'pending':False,'errors':[type(exc).__name__+': '+str(exc)]}
        signature=str(result)
        if signature!=self.last:
            logging.info('Hardware opcional: %s',result);self.last=signature
        self.queue.put(result)

    def _poll_process(self):
        reader=self.process_reader;result=None;now=monotonic()
        for kind,name,value in reader.drain():
            if kind=='value':result=value
            elif kind=='error':result={'touchpad':None,'battery':None,'external_power':None,'pending':False,'errors':[value]}
        if reader.busy and now-reader.started>=20:
            reader.close();self.next=now+12
            logging.warning('Hardware opcional: proveedor detenido al agotar tiempo')
        if not reader.busy and now>=self.next:reader.start();self.next=now+12
        return result

    def close(self):
        if self.process_reader is not None:self.process_reader.close()

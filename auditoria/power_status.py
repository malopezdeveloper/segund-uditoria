"""Read Windows power-line state without WMI; overlay live values and track observed charger transitions."""
import ctypes
import sys
import re
from dataclasses import replace
from functools import lru_cache
from .model import Row

class SystemPowerStatus(ctypes.Structure):
    _fields_=[('ACLineStatus',ctypes.c_ubyte),('BatteryFlag',ctypes.c_ubyte),
              ('BatteryLifePercent',ctypes.c_ubyte),('SystemStatusFlag',ctypes.c_ubyte),
              ('BatteryLifeTime',ctypes.c_uint32),('BatteryFullLifeTime',ctypes.c_uint32)]

@lru_cache(maxsize=1)
def _reader():
    function=ctypes.WinDLL('kernel32',use_last_error=True).GetSystemPowerStatus
    function.argtypes=[ctypes.POINTER(SystemPowerStatus)];function.restype=ctypes.c_int
    return function

def decode(status):
    flags=int(status.BatteryFlag)
    return {'online':True if status.ACLineStatus==1 else False if status.ACLineStatus==0 else None,
            'charging':None if flags==255 or flags&128 else bool(flags&8),
            'percent':int(status.BatteryLifePercent) if status.BatteryLifePercent<=100 else None,
            'present':None if flags==255 else not bool(flags&128)}

def read_power_status():
    if sys.platform!='win32':return None
    status=SystemPowerStatus()
    if not _reader()(ctypes.byref(status)):raise ctypes.WinError(ctypes.get_last_error())
    return decode(status)

def live_section(section,power):
    if not section or section.status in ('loading','hidden') or not section.rows or not power or power.get('present') is False:return section
    online=power.get('online')
    if online is None:return section
    single=sum(bool(re.match(r'^BATER[IÍ]A(?: \d+)?$',r.label)) for r in section.rows)==1
    power_text='Con cargador' if online else 'Sin cargador'
    rows=[];state_found=False
    for row in section.rows:
        value=row.value
        if re.match(r'^BAT \d+ ESTADO$',row.label):
            state_found=True;parts=value.split(' | ')
            if not online:parts[0]='Descargando'
            elif single and power.get('charging') is not None:parts[0]='Cargando' if power['charging'] else 'En reposo'
            elif parts[0]=='Descargando':parts[0]='Con alimentación externa'
            value=' | '.join([parts[0],power_text]+parts[2:])
        if single and re.match(r'^BATER[IÍ]A(?: \d+)?$',row.label) and power.get('percent') is not None:
            value=re.sub(r'Carga: [^|]+',f"Carga: {power['percent']} % ",value).strip()
        rows.append(replace(row,value=value))
    if not state_found:
        rows.append(Row('ALIMENTACIÓN',power_text,'battery'))
    return replace(section,rows=rows)


class ChargerCheck:
    """Only certify observed AC-state changes, never battery health or autonomy."""
    def __init__(self):
        self.seen=set()

    @property
    def complete(self):
        return self.seen=={True,False}

    def observe(self,power):
        if not power or power.get('present') is not True or type(power.get('online')) is not bool:
            return False
        before=self.complete
        self.seen.add(power['online'])
        return self.complete and not before

    def row(self):
        return Row('PRUEBA CARGADOR','✓ OK · conexión y desconexión detectadas' if self.complete else 'Pendiente · conecta y desconecta el cargador','battery','good' if self.complete else 'normal')

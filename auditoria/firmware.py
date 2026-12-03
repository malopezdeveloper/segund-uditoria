"""Recuperación OEM de sólo lectura: WMI y alternativa ACPI/MSDM nativa."""
from dataclasses import dataclass
import ctypes
import logging
import re
import struct
import sys
from .diagnostics import error_details

log=logging.getLogger(__name__)
KEY=re.compile(r'[A-Z0-9]{5}(?:-[A-Z0-9]{5}){4}')


@dataclass(frozen=True)
class OemResult:
    key: str | None
    source: str
    state: str
    wmi_state: str
    msdm_state: str
    description: str | None = None

    @property
    def unavailable_text(self):
        if self.state=='invalid':return 'NO RECUPERADA · DATOS NO VÁLIDOS'
        if self.state=='error':return 'NO RECUPERADA · ERROR DE LECTURA'
        return 'NO RECUPERADA'


def parse_msdm(raw):
    if len(raw)<56 or raw[:4]!=b'MSDM':raise ValueError('MSDM: cabecera ausente o truncada')
    length=struct.unpack_from('<I',raw,4)[0]
    if not 56<=length<=len(raw):raise ValueError('MSDM: longitud de tabla incoherente')
    if sum(raw[:length]) & 255:raise ValueError('MSDM: checksum de tabla incorrecto')
    version,reserved,kind,reserved2,size=struct.unpack_from('<IIIII',raw,36)
    if version!=1 or kind!=1:raise ValueError('MSDM: versión o tipo de datos no admitido')
    if size!=29 or 56+size>length:raise ValueError('MSDM: longitud de clave no válida')
    key=raw[56:56+size].decode('ascii',errors='strict').upper()
    if not KEY.fullmatch(key):raise ValueError('MSDM: formato de clave no válido')
    return key


def read_msdm_native():
    if sys.platform!='win32':raise OSError('Lectura MSDM nativa sólo disponible en Windows')
    from ctypes import wintypes
    api=ctypes.WinDLL('kernel32',use_last_error=True).GetSystemFirmwareTable
    api.argtypes=[wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
    api.restype=wintypes.UINT
    provider=0x41435049;table=int.from_bytes(b'MSDM','little')
    size=api(provider,table,None,0)
    if not size:raise ctypes.WinError(ctypes.get_last_error())
    if not 56<=size<=1024*1024:raise ValueError(f'MSDM: tamaño de respuesta fuera de rango ({size})')
    data=ctypes.create_string_buffer(size)
    read=api(provider,table,data,size)
    if not read:raise ctypes.WinError(ctypes.get_last_error())
    if read>size:raise ValueError('MSDM: el tamaño cambió durante la lectura')
    return data.raw[:read]


def recover_oem(wmi,native_reader=None):
    native_reader=native_reader or read_msdm_native
    wmi_state='empty';description=None
    # La descripción opcional no debe invalidar la consulta de la clave.
    for query in ('SELECT OA3xOriginalProductKey FROM SoftwareLicensingService',
                  'SELECT * FROM SoftwareLicensingService'):
        try:
            records=wmi.query(query)
            if not records:
                wmi_state='empty';log.warning('OEM WMI: consulta sin registros; método=%s',query)
                break
            candidate=str(records[0].get('OA3xOriginalProductKey') or '').strip().upper()
            if candidate and KEY.fullmatch(candidate):
                description=records[0].get('OA3xOriginalProductKeyDescription')
                if not description:
                    try:
                        details=wmi.query('SELECT OA3xOriginalProductKeyDescription FROM SoftwareLicensingService')
                        description=details[0].get('OA3xOriginalProductKeyDescription') if details else None
                    except Exception as exc:
                        log.warning('OEM descripción opcional: %s',error_details(exc))
                log.info('OEM recuperada; source=WMI; formato=correcto; valor=oculto')
                return OemResult(candidate,'WMI','ok','ok','not_needed',description)
            wmi_state='invalid' if candidate else 'empty'
            log.warning('OEM WMI: state=%s; se intenta ACPI/MSDM; valor=oculto',wmi_state)
            break
        except Exception as exc:
            wmi_state='error'
            log.warning('OEM WMI: error; método=%s; %s',query,error_details(exc))
    try:
        raw=native_reader()
        key=parse_msdm(raw)
        log.info('OEM recuperada; source=ACPI/MSDM; bytes=%s; checksum=correcto; wmi_state=%s; valor=oculto',len(raw),wmi_state)
        return OemResult(key,'ACPI/MSDM','ok',wmi_state,'ok')
    except (ValueError,UnicodeError) as exc:
        log.error('OEM ACPI/MSDM: datos inválidos; %s',error_details(exc))
        return OemResult(None,'none','invalid',wmi_state,'invalid')
    except Exception as exc:
        absent=getattr(exc,'winerror',None) in (2,1168)
        state='not_exposed' if absent else 'error'
        log.warning('OEM ACPI/MSDM: state=%s; %s',state,error_details(exc))
        return OemResult(None,'none','not_recovered' if absent and wmi_state=='empty' else 'error',wmi_state,state)

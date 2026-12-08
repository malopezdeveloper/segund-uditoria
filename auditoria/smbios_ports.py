"""Read-only SMBIOS Type 8, not GPU capabilities. See DSP0134 §7.9 and RSMB API."""
import ctypes
import logging
import re
import struct
import sys
from collections import Counter

MAX_BYTES=4*1024*1024
log=logging.getLogger(__name__)


def kind_for(name,external_type,port_type):
    name=' '.join((name or '').split()).upper()
    if external_type==0 or re.search(r'INTERNAL|HEADER|ONBOARD',name):return None
    # SMBIOS raw connector values are NOT the CIM ConnectorType enumeration.
    if external_type==0x23:return 'USB-C'
    for pattern,kind in ((r'MICRO.?HDMI','microHDMI'),(r'MINI.?HDMI','miniHDMI'),(r'HDMI','HDMI'),
                         (r'USB.?C|TYPE.?C','USB-C'),(r'MICRO.?USB','microUSB'),(r'MINI.?USB','miniUSB'),
                         (r'USB.?B|TYPE.?B','USB-B'),(r'MINI.?DISPLAYPORT|MINI.?DP','miniDP'),
                         (r'DISPLAYPORT|\bDP\b|^J?DP[ _-]*\d+$','DisplayPort'),(r'VGA','VGA'),(r'DVI','DVI'),
                         (r'RJ.?45|ETHERNET|\bLAN\b','RJ45'),(r'HEADPHONE|MICROPHONE|AUDIO|JACK','Audio')):
        if re.search(pattern,name):return kind
    if port_type==0x10 or external_type==0x12:return 'USB-A'  # Unknown USB format: existing editable default.
    if external_type==0x1F:return 'Audio'
    if external_type==0x0F:return 'PS/2'
    if external_type==0x0B:return 'RJ45'
    if external_type==0x0A:return 'RJ11'
    if port_type in (0x1C,0x22):return 'Vídeo (tipo N/D)'  # No dedicated HDMI/DP value in Type 8.
    if port_type==0x1D:return 'Audio'
    if port_type==0x11:return 'FireWire'
    if port_type in (6,7,8,9):return 'Serie RS232'
    return None


def parse_table(table):
    data=bytes(table)
    if len(data)>MAX_BYTES:raise ValueError('SMBIOS supera el límite de tamaño')
    records=[];errors=[];seen=set();offset=0
    while offset<len(data):
        if len(data)-offset<4:errors.append(f'Cabecera truncada offset={offset}');break
        kind,length,handle=struct.unpack_from('<BBH',data,offset)
        if length<4 or offset+length>len(data):errors.append(f'Longitud inválida offset={offset} type={kind}');break
        end=data.find(b'\0\0',offset+length)
        if end<0:errors.append(f'Cadenas sin terminar offset={offset} type={kind}');break
        strings=data[offset+length:end].split(b'\0') if end>offset+length else []
        if kind==127:break
        if kind==8:
            if length<9:errors.append(f'Tipo 8 corto handle={handle:04X}')
            elif handle in seen:errors.append(f'Tipo 8 duplicado handle={handle:04X}')
            else:
                seen.add(handle)
                def text(index):
                    if index==0:return ''
                    if index>len(strings):
                        errors.append(f'Índice de cadena inválido handle={handle:04X} index={index}');return ''
                    return ' '.join(strings[index-1].decode('utf-8','replace').split())[:256]
                internal=text(data[offset+4]);external=text(data[offset+6]);ext=data[offset+7];port=data[offset+8]
                records.append({'handle':handle,'internal':internal,'external':external,'external_type':ext,
                                'port_type':port,'kind':kind_for(external,ext,port)})
        offset=end+2
    return {'records':records,'errors':errors}


def parse_raw(raw):
    if len(raw)<8:raise ValueError('Cabecera RSMB truncada')
    length=struct.unpack_from('<I',raw,4)[0]
    if length>MAX_BYTES or length>len(raw)-8:raise ValueError('Longitud RSMB inválida')
    result=parse_table(raw[8:8+length]);result['version']=f'{raw[1]}.{raw[2]}';return result


def native_raw():
    if sys.platform!='win32':raise OSError('RSMB requiere Windows')
    api=ctypes.WinDLL('kernel32',use_last_error=True).GetSystemFirmwareTable
    api.argtypes=[ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p,ctypes.c_uint32];api.restype=ctypes.c_uint32
    for _ in range(3):
        size=api(0x52534D42,0,None,0)
        if not size:raise ctypes.WinError(ctypes.get_last_error())
        if size>MAX_BYTES+8:raise ValueError('RSMB supera el límite de tamaño')
        buffer=ctypes.create_string_buffer(size);written=api(0x52534D42,0,buffer,size)
        if written>size:continue
        if not written:raise ctypes.WinError(ctypes.get_last_error())
        return buffer.raw[:written]
    raise OSError('RSMB cambió repetidamente de tamaño')


def read_connectors(provider):
    try:
        result=parse_raw(native_raw());source='GetSystemFirmwareTable/RSMB'
    except (OSError,ValueError) as exc:
        log.warning('SMBIOS directo: %s: %s; se intenta tabla WMI sin procesar',type(exc).__name__,exc)
        try:
            rows=provider.query('SELECT SMBiosData, SmbiosMajorVersion, SmbiosMinorVersion FROM MSSmBios_RawSMBiosTables',r'root\wmi')
            if not rows:raise ValueError('MSSmBios_RawSMBiosTables sin registros')
            result=parse_table(rows[0].get('SMBiosData') or []);source='MSSmBios_RawSMBiosTables'
        except Exception as fallback:
            log.warning('SMBIOS no disponible: %s: %s',type(fallback).__name__,fallback)
            return {'records':[],'errors':[str(exc),str(fallback)],'source':'no disponible'}
    result['source']=source
    log.info('SMBIOS conectores: fuente=%s; versión=%s; tipo8=%s; incidencias=%s',source,result.get('version','N/D'),len(result['records']),result['errors'])
    for record in result['records']:log.info('SMBIOS tipo8: %s',record)
    if not result['records']:log.warning('Firmware sin estructuras tipo 8: no declara inventario de conectores')
    return result


def counts(records):
    return dict(Counter(record['kind'] for record in records if record.get('kind')))

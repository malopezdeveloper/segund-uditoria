"""Salidas de vídeo publicadas por CCD; propuesta, no prueba de tomas físicas."""
import ctypes as C
import logging
import sys
from collections import Counter
from .diagnostics import error_details

U=C.c_uint32;I=C.c_int32
class Luid(C.Structure):_fields_=[('low',U),('high',I)]
class Rational(C.Structure):_fields_=[('numerator',U),('denominator',U)]
class Source(C.Structure):_fields_=[('adapter',Luid),('id',U),('mode',U),('status',U)]
class Target(C.Structure):
    _fields_=[('adapter',Luid),('id',U),('mode',U),('technology',U),('rotation',U),('scaling',U),
              ('refresh',Rational),('scan',U),('available',I),('status',U)]
class PathInfo(C.Structure):_fields_=[('source',Source),('target',Target),('flags',U)]
class ModeInfo(C.Structure):_fields_=[('type',U),('id',U),('adapter',Luid),('data',C.c_uint64*6)]
class Header(C.Structure):_fields_=[('type',U),('size',U),('adapter',Luid),('id',U)]
class TargetName(C.Structure):
    _fields_=[('header',Header),('flags',U),('technology',U),('manufacturer',C.c_uint16),
              ('product',C.c_uint16),('connector',U),('friendly',C.c_uint16*64),('path',C.c_uint16*128)]


def native_targets():
    if sys.platform!='win32':raise OSError('CCD requiere Windows')
    api=C.WinDLL('user32',use_last_error=True)
    sizes=api.GetDisplayConfigBufferSizes;sizes.argtypes=[U,C.POINTER(U),C.POINTER(U)];sizes.restype=I
    query=api.QueryDisplayConfig;query.argtypes=[U,C.POINTER(U),C.POINTER(PathInfo),C.POINTER(U),C.POINTER(ModeInfo),C.c_void_p];query.restype=I
    info=api.DisplayConfigGetDeviceInfo;info.argtypes=[C.POINTER(Header)];info.restype=I
    for _ in range(4):
        np=U();nm=U();code=sizes(1,C.byref(np),C.byref(nm))
        if code:raise OSError(code,'GetDisplayConfigBufferSizes falló')
        if np.value>4096 or nm.value>8192:raise ValueError('CCD: tamaños fuera de rango')
        paths=(PathInfo*max(1,np.value))();modes=(ModeInfo*max(1,nm.value))()
        code=query(1,C.byref(np),paths,C.byref(nm),modes,None)
        if code==122:continue
        if code:raise OSError(code,'QueryDisplayConfig falló')
        result=[];errors=Counter()
        for path in paths[:np.value]:
            target=path.target;name=TargetName()
            name.header=Header(2,C.sizeof(TargetName),target.adapter,target.id)
            name_code=info(C.byref(name.header));valid=name_code==0
            if name_code:errors[int(name_code)]+=1
            technology=int(name.technology if valid else target.technology)
            result.append({'adapter':f'{target.adapter.high & 0xffffffff:08X}:{target.adapter.low:08X}',
                           'target':int(target.id),'technology':technology,
                           'connected':bool(target.available or path.flags & 1),
                           'connector':int(name.connector) if valid else None,'name_valid':valid})
        logging.getLogger(__name__).info('CCD: rutas=%s; targets=%s; errores TargetName=%s',np.value,len(result),dict(errors))
        return result
    raise OSError(122,'CCD cambió repetidamente durante la lectura')


def video_counts(records):
    kinds={0:'VGA',4:'DVI',5:'HDMI',10:'DisplayPort'}
    seen=set();counts=Counter()
    for record in records:
        technology=record.get('technology');kind=kinds.get(technology)
        if not kind or not record.get('connected'):continue
        # Los datos por defecto de rutas inactivas pueden parecer VGA: no inventar una toma.
        if technology==0 and not record.get('connected') and not record.get('name_valid'):continue
        if record.get('name_valid') and record.get('connector') is not None:
            identity=(record.get('adapter'),kind,'connector',record['connector'])
        else:identity=(record.get('adapter'),kind,'target',record.get('target'))
        if identity not in seen:seen.add(identity);counts[kind]+=1
    return dict(counts)

"""Read-only per-disk SMART/reliability; percentages require published endurance."""
import logging
import re
import math
from .model import match_disk
log=logging.getLogger(__name__)


def prediction_id(value):
    return re.sub(r'_\d+$','',str(value or '').strip().upper())


def summary(disk,physical,predictions,counters):
    p=match_disk(disk,physical)
    matches=[r for r in counters if p.get('DeviceId') is not None and str(r.get('DeviceId'))==str(p['DeviceId'])]
    c=matches[0] if len(matches)==1 else {}
    target=str(disk.get('PNPDeviceID') or '').strip().upper()
    predicted=[r for r in predictions if target and r.get('Active') is not False and
               (str(r.get('InstanceName') or '').strip().upper()==target or prediction_id(r.get('InstanceName'))==target)]
    state='SMART: N/D'
    warning=False
    if len(predicted)==1 and predicted[0].get('PredictFailure') is not None:
        warning=bool(predicted[0]['PredictFailure'])
        state='SMART: ALERTA' if warning else 'SMART: sin alerta predictiva'
    parts=[state]
    if p.get('HealthStatus') is not None:
        health={0:'correcto',1:'advertencia',2:'crítico',5:'desconocido'}.get(p['HealthStatus'],'desconocido')
        parts.append('Estado proveedor: '+health);warning |= p['HealthStatus'] in (1,2)
    for key,label,unit in [('Wear','Desgaste',' %'),('Temperature','Temp.',' °C'),('PowerOnHours','Horas',' h')]:
        value=c.get(key)
        if isinstance(value,(int,float)) and value>=0:
            if key=='Temperature' and (value==0 or value>=255):continue
            parts.append(f'{label}: {value:g}{unit}')
    errors=[c.get(k) for k in ('ReadErrorsUncorrected','WriteErrorsUncorrected')]
    if any(v is not None for v in errors):
        parts.append('Errores no corr. L/E: '+' / '.join(str(v) if v is not None else 'N/D' for v in errors))
        warning |= any(isinstance(v,(int,float)) and v>0 for v in errors)
    wear=c.get('Wear')
    if type(wear) in (int,float) and math.isfinite(wear) and wear>=0:
        parts.insert(0,f'Salud: {max(0,min(100,100-wear)):g} % · vida útil restante estimada')
        if wear>=100:warning=True
    elif warning:parts.insert(0,'Salud: ALERTA')
    elif state=='SMART: sin alerta predictiva' or p.get('HealthStatus')==0:
        parts.insert(0,'Salud: OK ✓ · sin alertas detectadas')
    else:parts.insert(0,'Salud: Sin comprobar')
    if warning:log.warning('Disco con incidencia SMART/fiabilidad: índice=%s; %s',disk.get('Index'),' | '.join(parts))
    elif state=='SMART: N/D':log.info('Predicción SMART no publicada: índice=%s; contadores=%s',disk.get('Index'),bool(c))
    return ' | '.join(parts),warning

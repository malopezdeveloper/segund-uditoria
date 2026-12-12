"""Current on-screen audit data passed privately to the advanced panel, never via disk/argv."""
import base64
import json
from .device_types import DEVICE_TYPES
from datetime import datetime

MAX_CONTEXT_BYTES=2*1024*1024


def encode_context(context):
    raw=json.dumps(context,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    if len(raw)>MAX_CONTEXT_BYTES:raise ValueError('El resumen de auditoría supera el tamaño permitido.')
    return base64.b64encode(raw)+b'\n'


def window_context(window):
    sections=[]
    # Apply the same presentation and manually edited licence labels as the main window.
    for key in ('equipo','licencia','ram','discos','bateria','pantalla','webcam','entrada'):
        for section in window.visible([key]):
            sections.append({'key':key,'title':section.title,'status':section.status,
                'rows':[{'label':r.label,'value':r.value,'tone':r.tone} for r in section.rows]})
    rows=[{'label':p.label,'value':'Marcado' if window.ports.checked(p) else 'Desmarcado','tone':'normal'} for p in window.ports.ports]
    if window.ports.verification is not None:
        for row in rows:
            verified=bool(window.ports.verification.get(row['label'],{}).get('verified',False))
            row['value']='✓ Conexión comprobada' if verified else 'Pendiente de prueba';row['tone']='good' if verified else 'normal'
    if window.model_entry:rows.append({'label':'BASE DEL MODELO','value':window.expected_ports_text(),'tone':'info'})
    rows.append({'label':'Checks','value':'Sólo tomas comprobadas; no acredita el total de conectores del chasis.','tone':'info'})
    rows.append({'label':'Internet (ping)','value':{'idle':'Sin comprobar','running':'Comprobando','ok':'Respuesta recibida','failed':'Sin respuesta'}.get(window.internet.state,'Sin comprobar'),'tone':'info'})
    sections.append({'key':'puertos','title':'PUERTOS Y CONEXIÓN','status':window.ports.detection_state,'rows':rows})
    return {'port_discovery_only':not bool(window.model_entry),'optional':window.optional_hardware(),'version':1,'serial':str(window.serial_number()),'device':DEVICE_TYPES.get(window.current_device(),str(window.current_device())),
        'captured':datetime.now().isoformat(timespec='seconds'),'sections':sections,
        'test_results':[result.document() for result in window.manual_tests.result_details.values()],
        'port_verdict':window.ports.audit_result,
        'ports':[{'label':p.label,'kind':p.kind,'verified':window.ports.checked(p),
                  'evidence':(window.ports.verification or {}).get(p.label,{}).get('evidence',''),
                  'stable_socket':bool((window.ports.verification or {}).get(p.label,{}).get('stable_socket',False)),
                  **{field:(window.ports.verification or {}).get(p.label,{}).get(field) for field in ('display','socket','location')}} for p in window.ports.ports]}

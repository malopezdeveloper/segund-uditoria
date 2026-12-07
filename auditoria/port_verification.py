"""Bounded, session-only native helper messages; never interpret ordinary stdout as results."""
import base64
import json

PREFIX=b'AUDIT_PORTS:'
MAX_PACKET=1024*1024

def decode_port_packet(line, expected, with_verdict=False):
    if not line.startswith(PREFIX):return None
    if len(line)>MAX_PACKET:raise ValueError('Resultado de puertos demasiado grande')
    packet=json.loads(base64.b64decode(line[len(PREFIX):].strip(),validate=True))
    if not isinstance(packet,dict):raise ValueError('Resultado de puertos mal formado')
    ports=packet.get('ports')
    if not isinstance(ports,list) or len(ports)!=len(expected):raise ValueError('Inventario de puertos diferente')
    result={}
    sockets=set()
    for port in ports:
        if not isinstance(port,dict):raise ValueError('Puerto mal formado')
        label=port.get('label');kind=port.get('kind');verified=port.get('verified');evidence=port.get('evidence') or ''
        if label not in expected or label in result or kind!=expected[label] or type(verified) is not bool or not isinstance(evidence,str) or len(evidence)>4096:raise ValueError('Identidad/estado de puerto no válido')
        result[label]={'label':label,'kind':kind,'verified':verified,'evidence':evidence}
        for field in ('display','socket','location'):
            value=port.get(field)
            if value is not None:
                if not isinstance(value,str) or len(value)>2048:raise ValueError('Metadatos de puerto no válidos')
                result[label][field]=value
        socket=port.get('socket')
        if verified and socket:
            if socket in sockets:raise ValueError('Toma física duplicada')
            sockets.add(socket)
    verdict=packet.get("verdict")
    if verdict not in (None,"OK","F"):raise ValueError("Valoración de puertos no válida")
    return (result,verdict) if with_verdict else result

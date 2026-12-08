"""Bounded, session-only native helper messages; never interpret ordinary stdout as results."""
import base64
import json

PREFIX=b'AUDIT_PORTS:'
MAX_PACKET=1024*1024

def decode_port_packet(line, expected, with_verdict=False, with_inventory=False):
    if not line.startswith(PREFIX):return None
    if len(line)>MAX_PACKET:raise ValueError('Resultado de puertos demasiado grande')
    packet=json.loads(base64.b64decode(line[len(PREFIX):].strip(),validate=True))
    if not isinstance(packet,dict):raise ValueError('Resultado de puertos mal formado')
    ports=packet.get('ports')
    edited=packet.get('inventory_edited',False)
    if type(edited) is not bool:raise ValueError('Corrección de inventario no válida')
    if edited and with_inventory:
        if not isinstance(ports,list) or len(ports)>2048:raise ValueError('Inventario demasiado grande')
        expected={};counts={}
        for p in ports:
            if not isinstance(p,dict):raise ValueError('Puerto no válido')
            kind=p.get('kind');label=p.get('label')
            if not isinstance(kind,str) or not kind.strip() or len(kind)>40:raise ValueError('Tipo no válido')
            counts[kind]=counts.get(kind,0)+1
            if counts[kind]>32 or label!=kind+' '+str(counts[kind]):raise ValueError('Identidad corregida no válida')
            expected[label]=kind
    if not isinstance(ports,list) or len(ports)!=len(expected):raise ValueError('Inventario de puertos diferente')
    discovery=packet.get('discovery_only',False)
    if type(discovery) is not bool:raise ValueError('Modo de descubrimiento no válido')
    result={}
    sockets=set();locations=set()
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
        stable=port.get('stable_socket',False)
        if type(stable) is not bool:raise ValueError('Identidad estable no válida')
        result[label]['stable_socket']=stable
        location=port.get('location')
        if verified and location:
            if location in locations:raise ValueError('Ubicación física duplicada')
            locations.add(location)
        socket=port.get('socket')
        if discovery and (not verified or not stable or not socket):raise ValueError('Sólo se admiten tomas comprobadas con identidad estable')
        if verified and socket:
            if socket in sockets:raise ValueError('Toma física duplicada')
            sockets.add(socket)
    verdict=packet.get("verdict")
    if verdict not in (None,"OK","F"):raise ValueError("Valoración de puertos no válida")
    if with_inventory:return result,verdict,edited
    return (result,verdict) if with_verdict else result

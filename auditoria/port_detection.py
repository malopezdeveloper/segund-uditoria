"""Esquema inicial conservador: propuesta editable, nunca confirmación de funcionamiento."""
from collections import Counter
import re
import logging
from .diagnostics import error_details
from .display_ports import native_targets,video_counts
from .usb_ports import usb_counts
from .network_ports import ethernet_count
from .smbios_ports import read_connectors, counts as firmware_counts
from .ports import MAX_PER_TYPE, default_usb_counts

USB_FAMILY = {'USB (tipo N/D)', 'USB-A', 'USB-C', 'USB-C/Thunderbolt', 'USB-B', 'miniUSB', 'microUSB'}


def connector_kind(record):
    name = str(record.get('ExternalReferenceDesignator') or '').strip().upper()
    if not name or name in {'NONE', 'N/A', 'NOT SPECIFIED', 'INTERNAL', 'UNKNOWN'}:
        return None
    if re.search(r'INTERNAL|HEADER|ONBOARD', name):
        return None
    if 'THUNDERBOLT' in name:
        return 'USB-C/Thunderbolt' if re.search(r'TYPE.?C|USB.?C', name) else 'Thunderbolt (tipo N/D)'
    for pattern, kind in [(r'MICRO.?HDMI', 'microHDMI'),
                          (r'MINI.?HDMI', 'miniHDMI'), (r'HDMI', 'HDMI'),
                          (r'MINI.?DISPLAYPORT|MINI.?DP', 'miniDP'), (r'DISPLAYPORT|\bDP\b', 'DisplayPort'),
                          (r'VGA', 'VGA'), (r'DVI', 'DVI'), (r'MICRO.?SD', 'microSD'),
                          (r'\bSD\b|SD CARD', 'SD'), (r'RJ.?45|ETHERNET|LAN', 'RJ45'),
                          (r'RJ.?11|MODEM', 'RJ11'), (r'PS.?2', 'PS/2'),
                          (r'SPDIF|S/PDIF', 'S/PDIF'), (r'AUDIO|HEADPHONE|MICROPHONE', 'Audio')]:
        if re.search(pattern, name):
            return kind
    types = record.get('ConnectorType') or []
    port_type = record.get('PortType')
    if 'USB' in name or port_type == 16 or 53 in types:
        if re.search(r'TYPE.?C|USB.?C', name): return 'USB-C'
        if re.search(r'TYPE.?A|USB.?A', name): return 'USB-A'
        if re.search(r'TYPE.?B|USB.?B', name): return 'USB-B'
        if 'MICRO' in name: return 'microUSB'
        if 'MINI' in name: return 'miniUSB'
        return 'USB (tipo N/D)'
    if 39 in types: return 'RJ45'
    if 38 in types: return 'RJ11'
    if 61 in types: return 'PS/2'
    if 88 in types or port_type == 29: return 'Audio'
    if port_type in (6, 7, 8, 9) or re.fullmatch(r'COM\d+', name): return 'Serie RS232'
    if port_type in (1, 2, 3, 4, 5): return 'Paralelo LPT'
    if port_type == 17: return 'FireWire'
    if port_type == 28: return 'Vídeo (tipo N/D)'
    return None


def propose_ports(connectors, usb_records, adapters, monitors, serial_ports, video_targets=(), legacy_adapters=(), pnp_devices=(), firmware_records=()):
    inventory = Counter()
    seen = set()
    for record in connectors:
        kind = connector_kind(record)
        identity = str(record.get('Tag') or record.get('ExternalReferenceDesignator') or '').casefold()
        if kind and identity and (kind, identity) not in seen:
            inventory[kind] += 1
            seen.add((kind, identity))
    # A complete Type 8 table takes precedence over its WMI projection.
    # This also prevents generic WMI video + named raw HDMI becoming two ports.
    if firmware_records:inventory=Counter(firmware_counts(firmware_records))
    counts = dict(inventory)
    native = usb_counts(usb_records)
    # Sources describe the same connectors: don't add SMBIOS + USB root-hub counts.
    total = max(sum(inventory[k] for k in USB_FAMILY), sum(native.values()))
    if total:
        for kind in USB_FAMILY:
            counts.pop(kind, None)
        c_count = min(total, max(native.get('USB-C', 0), inventory['USB-C'] + inventory['USB-C/Thunderbolt']))
        tb_count = min(inventory['USB-C/Thunderbolt'], c_count)
        if tb_count: counts['USB-C/Thunderbolt'] = tb_count
        if c_count > tb_count: counts['USB-C'] = c_count - tb_count
        remaining = total - c_count
        for kind in ('USB-A', 'USB-B', 'miniUSB', 'microUSB'):
            n = min(inventory[kind], remaining)
            if n: counts[kind] = n
            remaining -= n
        if remaining: counts['USB (tipo N/D)'] = remaining
    ethernet=ethernet_count(adapters,legacy_adapters,pnp_devices)
    if ethernet:
        unknown=max(0,ethernet-inventory['RJ45'])
        if unknown:counts['Ethernet (tipo N/D)']=unknown
    if video_targets:
        logging.getLogger(__name__).info('Vídeo excluido de inventario físico: rutas=%s; tecnologías=%s; firmware=%s',len(video_targets),dict(Counter(str(t.get('technology')) for t in video_targets)),dict(inventory))
    # CCD/WMI describes logical display routes (USB-C, docks and inactive targets),
    # never the physical chassis inventory. Keep it as diagnostic evidence only.
    serial = {str(p.get('DeviceID')) for p in serial_ports
              if p.get('DeviceID') and str(p.get('PNPDeviceID') or '').upper().startswith(('ACPI\\', 'PCI\\'))}
    if serial:
        counts['Serie RS232'] = max(counts.get('Serie RS232', 0), len(serial))
    sources = []
    if inventory: sources.append('Conectores publicados por el equipo (SMBIOS/WMI)')
    if firmware_records:sources.append('SMBIOS directo: estructuras tipo 8, sin perfiles de modelo')
    if usb_records: sources.append('Hubs raíz USB y propiedades de conectores')
    if ethernet: sources.append('Controladores Ethernet físicos')
    if monitors: sources.append('Conexiones de vídeo comunicadas por el controlador')
    if video_targets: sources.append('CCD: salidas publicadas por el controlador; revisar tomas físicas')
    if serial: sources.append('Controladores serie físicos; revisar si el conector está expuesto')
    return {'counts': default_usb_counts({k: min(n, MAX_PER_TYPE) for k, n in counts.items() if n}),
            'sources': sources, 'notes': ['Revisar el recuento: los datos pueden ser incompletos.',
                'Rutas CCD/WMI de vídeo excluidas del recuento físico; corregir tomas en Configurar.',
                'No se cuenta un controlador de audio como si fuera un jack.']}


def collect_port_proposal(wmi):
    from .usb_ports import root_usb_ports
    connectors = wmi.optional('SELECT Tag, ExternalReferenceDesignator, ConnectorType, PortType FROM Win32_PortConnector')
    firmware=read_connectors(wmi)
    # Native USB failure leaves the other sources available.
    try:
        usb = root_usb_ports()
    except (OSError, ValueError):
        usb = []
    adapters = wmi.optional('SELECT InterfaceGuid, InterfaceIndex, PnPDeviceID, HardwareInterface, Virtual, '
                           'ConnectorPresent, NdisPhysicalMedium, NdisMedium, InterfaceType, Name FROM MSFT_NetAdapter', r'root\StandardCimv2')
    legacy=wmi.optional('SELECT GUID, PNPDeviceID, PhysicalAdapter, AdapterTypeID, Name FROM Win32_NetworkAdapter')
    devices=wmi.optional("SELECT DeviceID, Name, CompatibleID FROM Win32_PnPEntity WHERE PNPClass='Net' OR ConfigManagerErrorCode=28")
    monitors = wmi.optional('SELECT InstanceName, VideoOutputTechnology FROM WmiMonitorConnectionParams', r'root\wmi')
    serial = wmi.optional('SELECT DeviceID, PNPDeviceID FROM Win32_SerialPort')
    try: targets=native_targets()
    except (OSError,ValueError) as exc:
        logging.getLogger(__name__).warning('CCD no disponible: %s',error_details(exc));targets=[]
    proposal=propose_ports(connectors, usb, adapters, monitors, serial,targets,legacy,devices,firmware['records'] if not firmware['errors'] else ())
    proposal['firmware']=firmware
    if firmware['errors']:proposal['notes'].append('SMBIOS directo incompleto/no disponible: se conserva WMI; detalles en el log.')
    if not firmware['records']:proposal['notes'].append('SMBIOS directo: firmware sin conectores tipo 8 o lectura no disponible; consultar log.')
    elif any(not record.get('kind') for record in firmware['records']):proposal['notes'].append('SMBIOS contiene conectores internos o sin tipo identificable; detalles en el log.')
    return proposal

"""Consultas Windows directas mediante COM/WMI. No ejecuta PowerShell.

Cada recolector vive en su propio hilo COM. Nunca se comparten objetos COM
entre hilos; sólo diccionarios y modelos inmutables de presentación.
"""
from __future__ import annotations
from contextlib import contextmanager
import logging
import re
import sys
from time import monotonic
from dataclasses import replace
from .diagnostics import error_details
from .firmware import recover_oem
from .smart import summary as smart_summary
from .model import (ND, Row, Section, clean, ram_rows, disk_rows, license_rows,
                    is_portable, battery_detail, battery_health, is_usb_disk)

log = logging.getLogger(__name__)


class Wmi:
    def __init__(self):
        import win32com.client
        self.locator = win32com.client.Dispatch('WbemScripting.SWbemLocator')
        self.connections = {}

    def query(self, query: str, namespace: str = r'root\cimv2') -> list[dict]:
        start=monotonic()
        try:
            return self._query(query,namespace)
        except Exception as exc:
            log.error('WMI falló: namespace=%s; query=%s; elapsed=%.3fs; %s',
                      namespace,query,monotonic()-start,error_details(exc))
            raise

    def _query(self, query: str, namespace: str = r'root\cimv2') -> list[dict]:
        if namespace not in self.connections:
            self.connections[namespace] = self.locator.ConnectServer('.', namespace)
        # Forward-only and semisynchronous: no Count access or full class enumeration in Python.
        objects = self.connections[namespace].ExecQuery(query, 'WQL', 48)
        rows = []
        for obj in objects:
            record = {}
            for prop in obj.Properties_:
                value = prop.Value
                record[prop.Name] = tuple(value) if isinstance(value, (tuple, list)) else value
            rows.append(record)
        return rows

    def optional(self, query: str, namespace: str = r'root\cimv2') -> list[dict]:
        try:
            return self.query(query, namespace)
        except Exception as exc:
            log.warning('Consulta opcional fallida: namespace=%s; query=%s; %s',namespace,query,error_details(exc))
            return []

    def close(self):
        self.connections.clear()
        self.locator = None


@contextmanager
def session():
    if sys.platform != 'win32':
        raise RuntimeError('La detección real requiere Windows. Usa --demo para previsualizar.')
    import pythoncom
    pythoncom.CoInitialize()
    wmi = None
    try:
        wmi = Wmi()
        yield wmi
    finally:
        if wmi:
            wmi.close()
        pythoncom.CoUninitialize()


def first(rows):
    return rows[0] if rows else {}


def equipment(wmi: Wmi) -> list[Section]:
    pc = first(wmi.query('SELECT Manufacturer, Model, PCSystemType FROM Win32_ComputerSystem'))
    bios = first(wmi.optional('SELECT SerialNumber FROM Win32_BIOS'))
    chassis = wmi.optional('SELECT ChassisTypes FROM Win32_SystemEnclosure')
    sku=first(wmi.optional('SELECT SystemSKUNumber FROM Win32_ComputerSystem')).get('SystemSKUNumber')
    product=first(wmi.optional('SELECT Version FROM Win32_ComputerSystemProduct'))
    rows = [Row('MARCA', clean(pc.get('Manufacturer')), 'computer'),
            Row('MODELO', clean(pc.get('Model')), 'computer'),
            Row('SN', clean(bios.get('SerialNumber')), 'barcode')]
    from .device_types import infer_device
    sections = [Section('equipo', 'EQUIPO', rows, metadata={'device_type':infer_device(pc,chassis),'sku':clean(sku,''),'product_version':clean(product.get('Version'),'')})]
    try:
        sections.append(screen_section())
    except Exception as exc:
        log.warning('Pantalla no disponible (%s)', type(exc).__name__)
        sections.append(Section('pantalla', 'PANTALLA',
                               [Row('PANTALLA', ND, 'screen', 'warning')], 'error'))
    return sections


def screen_section() -> Section:
    import win32api
    import win32con
    rows = []
    index = 0
    while True:
        try:
            device = win32api.EnumDisplayDevices(None, index)
        except win32api.error:
            break
        index += 1
        if not device.StateFlags & win32con.DISPLAY_DEVICE_ATTACHED_TO_DESKTOP:
            continue
        try:
            mode = win32api.EnumDisplaySettings(device.DeviceName, win32con.ENUM_CURRENT_SETTINGS)
            primary = ' | Principal' if device.StateFlags & win32con.DISPLAY_DEVICE_PRIMARY_DEVICE else ''
            rows.append(Row(f'PANTALLA {len(rows) + 1}', f'{mode.PelsWidth} × {mode.PelsHeight}{primary}', 'screen'))
        except win32api.error:
            rows.append(Row(f'PANTALLA {len(rows) + 1}', ND, 'screen', 'warning'))
    rows.sort(key=lambda row:'Principal' not in row.value)
    return Section('pantalla', 'PANTALLA', rows or [Row('PANTALLA', ND, 'screen', 'warning')])


def read_registry_key() -> str | None:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\SoftwareProtectionPlatform',
                            0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
            return winreg.QueryValueEx(key, 'BackupProductKeyDefault')[0]
    except OSError as exc:
        log.warning('Licencia Registro: lectura no disponible; %s',error_details(exc))
        return None


def licensing(wmi: Wmi) -> list[Section]:
    os_info = first(wmi.optional('SELECT Caption FROM Win32_OperatingSystem'))
    products = wmi.optional("SELECT Name, Description, PartialProductKey, LicenseStatus FROM SoftwareLicensingProduct "
                            "WHERE ApplicationID='55c92734-d682-4d71-983e-d6ec3f16059f' AND PartialProductKey IS NOT NULL")
    oem = recover_oem(wmi)
    rows = license_rows(os_info.get('Caption'), products, read_registry_key(),oem.key,oem.description)
    if not oem.key:
        rows=[replace(row,value=oem.unavailable_text,tone='warning') if row.label=='CLAVE OEM' else row for row in rows]
    log.info('Diagnóstico OEM: source=%s; state=%s; WMI=%s; MSDM=%s',oem.source,oem.state,oem.wmi_state,oem.msdm_state)
    return [Section('licencia', 'WINDOWS Y LICENCIA', rows,
                    metadata={'oem_source':oem.source,'oem_state':oem.state})]



def memory(wmi: Wmi) -> list[Section]:
    modules = wmi.query('SELECT Capacity, SMBIOSMemoryType, ConfiguredClockSpeed, Speed, Manufacturer, PartNumber, DeviceLocator FROM Win32_PhysicalMemory')
    fallback = None
    if not modules:
        fallback = first(wmi.optional('SELECT TotalPhysicalMemory FROM Win32_ComputerSystem')).get('TotalPhysicalMemory')
    return [Section('ram', 'MEMORIA RAM', ram_rows(modules, fallback))]


def disks(wmi: Wmi):
    # First publish disk identities. Optional media classification must not delay the basic list.
    raw = wmi.query('SELECT Index, Model, Size, SerialNumber, InterfaceType, PNPDeviceID, MediaType, Capabilities FROM Win32_DiskDrive')
    buses = wmi.optional('SELECT Number, BusType FROM MSFT_Disk',r'root\Microsoft\Windows\Storage')
    raw = [disk for disk in raw if not is_usb_disk(disk,buses=buses)]
    yield Section('discos', 'ALMACENAMIENTO', disk_rows(raw, []), 'loading')
    physical = wmi.optional('SELECT DeviceId, FriendlyName, SerialNumber, MediaType, BusType, HealthStatus FROM MSFT_PhysicalDisk',
                            r'root\Microsoft\Windows\Storage')
    raw = [disk for disk in raw if not is_usb_disk(disk,physical,buses)]
    yield Section('discos', 'ALMACENAMIENTO', disk_rows(raw, physical), 'loading')
    predictions=wmi.optional('SELECT InstanceName, Active, PredictFailure, Reason FROM MSStorageDriver_FailurePredictStatus',r'root\wmi')
    counters=wmi.optional('SELECT DeviceId, Temperature, Wear, PowerOnHours, ReadErrorsUncorrected, WriteErrorsUncorrected FROM MSFT_StorageReliabilityCounter',r'root\Microsoft\Windows\Storage')
    rows=[]
    for row,disk in zip(disk_rows(raw,physical),sorted(raw,key=lambda d:int(d.get('Index') or 0))):
        text,warning=smart_summary(disk,physical,predictions,counters)
        rows.append(row)
        rows.append(Row(row.label+' SMART',text,'disk','warning' if warning else 'normal'))
    yield Section('discos','ALMACENAMIENTO',rows or disk_rows(raw,physical))


def match_instance(rows: list[dict], name: str) -> dict:
    return first([r for r in rows if r.get('InstanceName') == name])


def batteries(wmi: Wmi) -> list[Section]:
    raw = wmi.query('SELECT Name, DeviceID, PNPDeviceID, EstimatedChargeRemaining FROM Win32_Battery')
    if not raw:
        return [Section('bateria', 'BATERÍA', [], 'hidden')]
    statuses = wmi.optional('SELECT * FROM BatteryStatus', r'root\wmi')
    statics = wmi.optional('SELECT * FROM BatteryStaticData', r'root\wmi')
    fulls = wmi.optional('SELECT * FROM BatteryFullChargedCapacity', r'root\wmi')
    cycles = wmi.optional('SELECT * FROM BatteryCycleCount', r'root\wmi')
    rows = []
    used = set()
    def identity(value):
        # ACPI battery instance names frequently add an _0 suffix to PNPDeviceID.
        return re.sub(r'_\d+$', '', clean(value, '').upper()).replace('/', '\\')
    for i, battery in enumerate(raw, 1):
        level = battery.get('EstimatedChargeRemaining')
        level = f'{level} %' if isinstance(level, (int, float)) and 0 <= level <= 100 else ND
        rows.append(Row(f'BATERÍA {i}', f'Carga: {level}', 'battery'))
        ids = {identity(battery.get(k)) for k in ('PNPDeviceID', 'DeviceID')} - {''}
        matches = [j for j, st in enumerate(statuses) if identity(st.get('InstanceName')) in ids and j not in used]
        if not matches and len(raw) == len(statuses) == 1:
            matches = [0]
        if len(matches) == 1:
            j = matches[0]
            used.add(j)
            status = statuses[j]
            name = status.get('InstanceName')
            rows += battery_detail(status, match_instance(statics, name), match_instance(fulls, name),
                                   match_instance(cycles, name), i)
        else:
            # Health doesn't require the current charge/discharge telemetry.
            designs = [r for r in statics if identity(r.get('InstanceName')) in ids]
            maxima = [r for r in fulls if identity(r.get('InstanceName')) in ids]
            if not designs and not maxima and len(raw) == len(statics) == len(fulls) == 1:
                if statics[0].get('InstanceName') and statics[0].get('InstanceName') == fulls[0].get('InstanceName'):
                    designs, maxima = statics, fulls
            health = 'N/D'
            if len(designs) == len(maxima) == 1 and designs[0].get('InstanceName') == maxima[0].get('InstanceName'):
                health = battery_health(designs[0].get('DesignedCapacity'), maxima[0].get('FullChargedCapacity'))
            rows.append(Row(f'BAT {i} SALUD ESTIMADA', health, 'battery'))
    # Never join charge percentages to the wrong physical battery just by list order.
    unmatched = [(j, st) for j, st in enumerate(statuses) if j not in used]
    if unmatched:
        rows.append(Row('TELEMETRÍA', 'Sin asociación con nivel de carga', 'battery', 'warning'))
    for i, (_, status) in enumerate(unmatched, 1):
        name = status.get('InstanceName')
        details = battery_detail(status, match_instance(statics, name), match_instance(fulls, name),
                                 match_instance(cycles, name), i)
        rows += [Row(r.label.replace(f'BAT {i}', f'TELEMETRÍA {i}', 1), r.value, r.icon, r.tone) for r in details]
    if not statuses:
        rows.append(Row('BATERÍA', 'Telemetría adicional no disponible', 'battery'))
    return [Section('bateria', 'BATERÍA', rows)]


def port_inventory(wmi):
    from .port_detection import collect_port_proposal
    from .model_catalog import ModelCatalog,machine_identity
    pc=first(wmi.query('SELECT Manufacturer, Model, PCSystemType, SystemSKUNumber FROM Win32_ComputerSystem'))
    product=first(wmi.optional('SELECT Version FROM Win32_ComputerSystemProduct'))
    try:
        ident=machine_identity(pc.get('Manufacturer'),pc.get('Model'),pc.get('SystemSKUNumber'),'portatil' if pc.get('PCSystemType')==2 else 'sobremesa',product.get('Version',''))
        if ModelCatalog().find(ident):
            return [Section('puertos','PUERTOS',metadata={'counts':{},'sources':['Catálogo JSON; sin inventario de controladores'],'catalog_known':True})]
    except (OSError,ValueError) as exc:log.warning('Catálogo no disponible para omitir detección: %s',error_details(exc))
    proposal = collect_port_proposal(wmi)
    return [Section('puertos', 'PUERTOS', metadata=proposal)]


def webcams(wmi):
    devices=wmi.query("SELECT Name, PNPDeviceID, PNPClass, Service, ConfigManagerErrorCode FROM Win32_PnPEntity WHERE (PNPClass='Camera' OR PNPClass='Image') AND Present=True")
    rows=[];seen=set()
    for device in devices:
        name=clean(device.get('Name'))
        if str(device.get('PNPClass','')).casefold()!='camera' and not (
                str(device.get('Service','')).casefold()=='usbvideo' or re.search(r'camera|webcam|cámara',name,re.I)):
            continue
        identity=device.get('PNPDeviceID') or name
        if identity in seen:continue
        seen.add(identity)
        code=device.get('ConfigManagerErrorCode')
        state='Detectada' if code==0 else 'Deshabilitada' if code==22 else f'Error de dispositivo: {code}' if code is not None else 'Estado N/D'
        rows.append(Row(f'WEBCAM {len(rows)+1}',f'{name} | {state}','camera','normal' if code==0 else 'warning'))
    return [Section('webcam','WEBCAM',rows,'ready' if rows else 'hidden')]


COLLECTORS = {'equipo': equipment, 'licencia': licensing, 'ram': memory,
              'discos': disks, 'bateria': batteries, 'puertos': port_inventory, 'webcam': webcams}

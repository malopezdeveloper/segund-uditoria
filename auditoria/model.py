"""Datos y reglas de presentación. No importa Windows ni la interfaz."""
from dataclasses import dataclass, field
import re
import logging
from typing import Any
from .generic_keys import generic_kind

ND = 'NO DISPONIBLE'


def clean(value: Any, default: str = ND) -> str:
    if value is None:
        return default
    return ' '.join(str(value).replace('\x00', '').split()) or default


def number(value: Any) -> float | None:
    try:
        result = float(value)
        return result if 0 <= result < 2**31 - 1 else None
    except (TypeError, ValueError, OverflowError):
        return None


def fmt(value: float, decimals: int = 1) -> str:
    return f'{value:.{decimals}f}'.rstrip('0').rstrip('.') if decimals else f'{value:.0f}'


@dataclass(frozen=True)
class Row:
    label: str
    value: str
    icon: str = 'info'
    tone: str = 'normal'
    editable_label: bool = False

    @property
    def text(self) -> str:
        return f'{self.label}: {self.value}' if self.label else self.value


@dataclass
class Section:
    key: str
    title: str
    rows: list[Row] = field(default_factory=list)
    status: str = 'ready'  # ready, loading, error, hidden
    metadata: dict = field(default_factory=dict)


def normalize_key(value: Any) -> str | None:
    key = re.sub(r'\s', '', str(value or '')).upper()
    return key if re.fullmatch(r'[A-Z0-9]{5}(?:-[A-Z0-9]{5}){4}', key) else None


def normalize_partial(value: Any) -> str | None:
    partial = clean(value, '').upper()
    return partial if re.fullmatch(r'[A-Z0-9]{5}', partial) else None


def installed_partial(products: list[dict]) -> tuple[str | None, bool]:
    # Prefer the currently licensed record; an inactive older edition cannot select a key.
    active = [p for p in products if p.get('LicenseStatus') == 1]
    candidates = active or products
    partials = [normalize_partial(p.get('PartialProductKey')) for p in candidates]
    if partials and all(partials) and len(set(partials)) == 1:
        return partials[0], False
    return None, len(candidates) > 1


def key_rows(registry: Any, firmware: Any, oem_description: Any = None,
             partial: Any = None, ambiguous: bool = False) -> list[Row]:
    reg, oem = normalize_key(registry), normalize_key(firmware)
    partial = normalize_partial(partial)
    match_reg = bool(partial and reg and reg[-5:] == partial)
    match_oem = bool(partial and oem and oem[-5:] == partial)
    different = bool(reg and oem and reg != oem)

    def stored(label, key, tone='normal', editable=False):
        kind = generic_kind(key)
        return Row(label, f'GENÉRICA · {kind}' if kind else key or ND, 'key', tone, editable)

    def with_oem(rows):
        if oem and oem_description:
            rows.append(Row('OEM', clean(oem_description), 'key'))
        return rows

    prefix = []
    if ambiguous:
        prefix = [Row('CLAVE INSTALADA', 'VARIAS CLAVES · comparación ambigua', 'warning', 'warning')]
        # Never allow a caller's partial to override an explicitly ambiguous selection.
        match_reg = match_oem = False
    elif partial:
        # Hide even the generic suffix when the complete stored generic is recognized.
        known_generic = (match_reg and generic_kind(reg)) or (match_oem and generic_kind(oem))
        tail = '' if known_generic else partial + ' | '
        if match_reg and match_oem and different:
            message = 'AMBIGUA · Registro / OEM (5)'
        elif match_oem:
            message = 'Coincide (5): REGISTRO / OEM' if match_reg else 'Coincide (5): OEM'
        elif match_reg:
            message = 'Coincide (5): REGISTRO GENÉRICO' if known_generic else 'Coincide (5): REGISTRO'
        else:
            message = 'Sin coincidencia (5)'
        prefix = [Row('CLAVE INSTALADA', tail + message, 'key',
                      'warning' if different and match_oem and match_reg else 'normal')]

    # A unique OEM match needs only the stored OEM row; preserve ambiguous suffix collisions.
    if match_oem and not (match_reg and different):
        prefix = []

    if reg and oem and reg == oem:
        return prefix + [stored('CLAVE REGISTRO = OEM', reg, 'normal' if generic_kind(reg) else 'good')]
    if match_oem and not match_reg:
        # The requested compact OEM-only view is based on a partial match, not proof of activation origin.
        return with_oem(prefix + [stored('CLAVE OEM', oem)])
    if different and not prefix:
        prefix.append(Row('CLAVES', 'DISTINTAS', 'warning', 'warning'))
    tone = 'warning' if different else 'normal'
    editable = bool(different and match_reg and not match_oem and not ambiguous and not generic_kind(reg))
    return with_oem(prefix + [stored('CLAVE REGISTRO', reg, tone, editable), stored('CLAVE OEM', oem, tone)])


STATES = {0: 'SIN LICENCIA', 1: 'ACTIVADO', 2: 'EN GRACIA', 3: 'EN GRACIA',
          4: 'NO ORIGINAL', 5: 'SIN ACTIVAR', 6: 'EN GRACIA'}


def license_rows(edition: Any, products: list[dict], registry: Any,
                 firmware: Any, description: Any = None) -> list[Row]:
    edition = re.sub(r'^Microsoft\s+', '', clean(edition))
    edition = re.sub(r'^Windows\s+', '', edition)
    products = sorted(products, key=lambda p: (p.get('LicenseStatus') != 1, str(p.get('Name'))))
    reg, oem = normalize_key(registry), normalize_key(firmware)
    partial, ambiguous = installed_partial(products)
    generic = generic_kind(reg)
    collision = bool(reg and oem and reg != oem and reg[-5:] == oem[-5:])
    compact_generic = bool(generic and partial and reg[-5:] == partial and not ambiguous and not collision)
    rows = []
    for i, product in enumerate(products, 1):
        channel = clean(product.get('ProductKeyChannel'), '')
        if not channel:
            match = re.search(r',\s*(.*?)\s+channel', clean(product.get('Description'), ''), re.I)
            channel = match[1] if match else 'TIPO N/D'
        state = STATES.get(product.get('LicenseStatus'), 'ESTADO N/D')
        # Multiple installed licensing records stay separate; never claim their state is the OEM state.
        label = 'WINDOWS' if len(products) == 1 else f'WINDOWS {i}'
        product_name = edition if len(products) == 1 else clean(product.get('Name'), edition)
        # A generic setup key may report RETAIL; don't present it as a purchased Retail licence.
        generic_record = compact_generic and normalize_partial(product.get('PartialProductKey')) == partial
        summary = f'{product_name} | {state}' if generic_record else f'{product_name} | {channel} | {state}'
        rows.append(Row(label, summary, 'windows',
                        'good' if state == 'ACTIVADO' else 'warning'))
    if not rows:
        rows.append(Row('WINDOWS', f'{edition} | LICENCIA N/D', 'windows', 'warning'))
    if compact_generic:
        kind = 'GENÉRICA DE INSTALACIÓN' if generic == 'INSTALACIÓN' else 'GENÉRICA KMS'
        rows.append(Row('CLAVE REGISTRO = OEM' if oem == reg else 'CLAVE INSTALADA', kind, 'key'))
        # Don't repeat the generic Registry value or its partial-match explanation.
        if oem != reg:
            oem_kind = generic_kind(oem)
            rows.append(Row('CLAVE OEM', f'GENÉRICA · {oem_kind}' if oem_kind else oem or ND, 'key'))
            if oem and description:
                rows.append(Row('OEM', clean(description), 'key'))
    else:
        if not partial and not ambiguous:
            rows.append(Row('CLAVE INSTALADA (últimos 5)', ND, 'key'))
        rows.extend(key_rows(registry, firmware, description, partial, ambiguous))
    return rows


RAM_TYPES = {20: 'DDR', 21: 'DDR2', 24: 'DDR3', 26: 'DDR4', 27: 'LPDDR',
             28: 'LPDDR2', 29: 'LPDDR3', 30: 'LPDDR4', 34: 'DDR5', 35: 'LPDDR5'}


def ram_rows(modules: list[dict], fallback_total: Any = None) -> list[Row]:
    total = sum(int(m.get('Capacity') or 0) for m in modules)
    if not total:
        total = int(fallback_total or 0)
    rows = [Row('RAM TOTAL', f'{fmt(total / 2**30)} GB' if total else ND, 'ram')]
    for i, m in enumerate(modules, 1):
        capacity = int(m.get('Capacity') or 0)
        speed = m.get('ConfiguredClockSpeed') or m.get('Speed')
        fields = [f'{fmt(capacity / 2**30)} GB' if capacity else ND,
                  RAM_TYPES.get(m.get('SMBIOSMemoryType'), 'TIPO N/D'),
                  f'{speed} MHz' if speed else 'VELOCIDAD N/D']
        identity = ' '.join(clean(m.get(k), '') for k in ('Manufacturer', 'PartNumber')).strip()
        if identity:
            fields.append(identity)
        rows.append(Row(f'RAM {i}', ' | '.join(fields), 'ram'))
    return rows


def match_disk(disk: dict, physical: list[dict]) -> dict:
    serial = clean(disk.get('SerialNumber'), '').casefold()
    matches = [p for p in physical if serial and clean(p.get('SerialNumber'), '').casefold() == serial]
    if len(matches) == 1:
        return matches[0]
    matches = [p for p in physical if str(p.get('DeviceId')) == str(disk.get('Index'))
               and clean(p.get('FriendlyName'), '').casefold() == clean(disk.get('Model'), '').casefold()]
    return matches[0] if len(matches) == 1 else {}


def is_usb_disk(disk: dict, physical: list[dict] = (), buses: list[dict] = ()) -> bool:
    if 'REMOVABLE' in str(disk.get('MediaType','')).upper() or 7 in (disk.get('Capabilities') or []):return True
    if str(disk.get('InterfaceType','')).strip().upper() in {'USB','1394'}:
        return True
    pnp=str(disk.get('PNPDeviceID','')).strip().upper()
    if pnp.startswith(('USBSTOR\\','USB\\')):
        return True
    if disk.get('Index') is not None:
        matched=[item for item in buses if item.get('Number') is not None
                 and str(item['Number'])==str(disk['Index'])]
        if len(matched)==1 and str(matched[0].get('BusType','')).strip().upper() in {'4','1394','7','USB','12','SD','9','ISCSI'}:
            return True
    return str(match_disk(disk,physical).get('BusType','')).strip().upper() in {'4','1394','7','USB','12','SD','9','ISCSI'}


def disk_rows(disks: list[dict], physical: list[dict]) -> list[Row]:
    rows = []
    for i, d in enumerate(sorted(disks, key=lambda x: int(x.get('Index') or 0)), 1):
        media = str(match_disk(d, physical).get('MediaType', '')).upper()
        kind = {'3': 'HDD', 'HDD': 'HDD', '4': 'SSD', 'SSD': 'SSD', '5': 'SCM', 'SCM': 'SCM'}.get(media)
        # Only trust an explicit SSD/NVMe model string as fallback; don't guess all SCSI devices are SSD.
        if not kind:
            name = clean(d.get('Model'), '').upper()
            kind = 'SSD' if re.search(r'\b(SSD|NVME)\b', name) else 'TIPO N/D'
        capacity = int(d.get('Size') or 0)
        size = f'{capacity / 1e9:.0f} GB' if capacity else ND
        rows.append(Row(f'DISCO {i}', f'{kind} | {clean(d.get("Model"))} | {size} | SN: {clean(d.get("SerialNumber"))}', 'disk'))
    return rows or [Row('DISCOS', ND, 'disk', 'warning')]


def is_portable(pc: dict, chassis: list[dict]) -> bool:
    return pc.get('PCSystemType') == 2 or any(
        kind in {8, 9, 10, 11, 14, 30, 31, 32}
        for c in chassis for kind in (c.get('ChassisTypes') or []))


def battery_health(design_capacity: Any, full_capacity: Any) -> str:
    """Ratio entre capacidades de la misma batería, independiente de su carga actual."""
    design, maximum = number(design_capacity), number(full_capacity)
    if not design or not maximum:
        return 'N/D'
    calculated=100 * maximum / design
    if calculated > 100:
        logging.getLogger(__name__).warning(
            'Salud de batería limitada: calculada=%.6f%%; mostrada=100%%; diseño=%s; máxima=%s',
            calculated,design,maximum)
    return f'{fmt(min(100.0,calculated))} %'


def battery_detail(status: dict, static: dict, full: dict, cycles: dict, index: int) -> list[Row]:
    prefix = f'BAT {index}'
    state = 'Cargando' if status.get('Charging') else 'Descargando' if status.get('Discharging') else 'En reposo'
    power = 'Con cargador' if status.get('PowerOnline') is True else 'Sin cargador' if status.get('PowerOnline') is False else 'Cargador N/D'
    design, maximum = number(static.get('DesignedCapacity')), number(full.get('FullChargedCapacity'))
    health = 'Salud estimada: ' + battery_health(design, maximum)
    rows = [Row(f'{prefix} ESTADO', f'{state} | {power} | {health}', 'battery')]
    absolute = static.get('Capabilities') is not None and not (int(static.get('Capabilities') or 0) & 0x40000000)
    remaining, voltage = number(status.get('RemainingCapacity')), number(status.get('Voltage'))
    if absolute:
        parts = [f'{label}: {fmt(value, 0) if value is not None else "N/D"}' for label, value in
                 [('Actual', remaining), ('Máx', maximum), ('Diseño', design)]]
        rows.append(Row(f'{prefix} CAPACIDAD', ' | '.join(parts) + ' mWh', 'battery'))
    parts = []
    if voltage:
        parts.append(f'{fmt(voltage / 1000, 2)} V')
    rate = number(status.get('ChargeRate') if status.get('Charging') else
                  status.get('DischargeRate') if status.get('Discharging') else None)
    if absolute and rate:
        parts.append(f'{fmt(rate / 1000, 2)} W')
        if voltage:
            parts.append(f'{fmt(1000 * rate / voltage, 0)} mA aprox.')
    cycle_count = cycles.get('CycleCount')
    if cycle_count is not None:
        parts.append(f'Ciclos: {cycle_count}')
    if parts:
        rows.append(Row(f'{prefix} DATOS', ' | '.join(parts), 'battery'))
    return rows

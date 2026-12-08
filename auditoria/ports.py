"""Lista de conectores declarada y comprobada por el auditor, sólo en esta sesión."""
from dataclasses import dataclass

PORT_GROUPS = (
    ('USB y Thunderbolt', ('USB-A', 'USB-C', 'USB-C/Thunderbolt', 'USB (tipo N/D)',
                          'USB-B', 'miniUSB', 'microUSB', 'Thunderbolt miniDP', 'Thunderbolt (tipo N/D)')),
    ('Vídeo', ('HDMI', 'miniHDMI', 'microHDMI', 'DisplayPort', 'miniDP', 'VGA', 'DVI',
               'Vídeo (tipo N/D)', 'S-Video', 'Vídeo compuesto RCA')),
    ('Red y comunicaciones', ('RJ45', 'Ethernet (tipo N/D)', 'RJ11', 'RJ12', 'SFP', 'SFP+', 'QSFP', 'Fibra LC', 'Fibra SC', 'BNC')),
    ('Audio', ('Audio', 'Audio combo', 'Auriculares', 'Micrófono', 'Entrada de línea',
               'Salida de línea', 'S/PDIF', 'Audio RCA', 'XLR', 'MIDI')),
    ('Tarjetas', ('SD', 'microSD', 'CompactFlash', 'SmartCard', 'ExpressCard', 'PCMCIA')),
    ('Otros conectores', ('Serie RS232', 'Paralelo LPT', 'PS/2', 'FireWire', 'eSATA',
                         'Dock propietario', 'Alimentación DC', 'MagSafe')),
)
PRIORITY_PORTS = ('USB-A', 'USB-C', 'HDMI', 'Audio', 'RJ45')
PORT_TYPES = PRIORITY_PORTS + tuple(kind for _, kinds in PORT_GROUPS for kind in kinds if kind not in PRIORITY_PORTS)
PORT_LABELS = {'Audio': 'Audio (jack)', 'RJ45': 'RJ-45 (LAN)'}
MAX_PER_TYPE = 32


def default_usb_counts(counts):
    """Los USB sin formato conocido se proponen como USB-A, editables."""
    result=dict(counts)
    unknown=result.pop('USB (tipo N/D)',0)
    if unknown:
        result['USB-A']=min(MAX_PER_TYPE,result.get('USB-A',0)+unknown)
    return result


def clean_port_name(value):
    return ' '.join(str(value).replace('\x00', '').split())[:40].strip()


def port_family(kind):
    key = kind.casefold()
    if key == 'thunderbolt minidp': return 'displayport'
    if key.startswith('usb-c'): return 'usb_c'
    if 'usb' in key: return 'usb_a'
    if 'hdmi' in key: return 'hdmi'
    if key in {'displayport', 'minidp'}: return 'displayport'
    if key == 'vga': return 'vga'
    if key == 'dvi': return 'dvi'
    if key.startswith(('rj', 'ethernet')): return 'network'
    if key in {'sfp', 'sfp+', 'qsfp', 'fibra lc', 'fibra sc'}: return 'fiber'
    if kind in dict(PORT_GROUPS)['Audio']: return 'audio'
    if kind in dict(PORT_GROUPS)['Tarjetas']: return 'card'
    if key.startswith(('serie', 'paralelo')): return 'serial'
    if key in {'alimentación dc', 'magsafe'}: return 'power'
    if key == 'ps/2': return 'round'
    return 'plug'



@dataclass(frozen=True)
class Port:
    kind: str
    number: int

    @property
    def label(self):
        return f'{self.kind} {self.number}'


class PortChecklist:
    def __init__(self):
        # Never invent a physical connector from WMI or a template for an unknown model.
        self.counts = {kind: 0 for kind in PORT_TYPES}
        self.confirmed: set[Port] = set()
        self.custom_types = []
        self.verification = None
        self.audit_result = None
        self.reviewed = False
        self.checks_edited = False
        self.proposal = None
        self.detection_state = 'idle'

    @property
    def ports(self) -> list[Port]:
        return [Port(kind, number) for kind in self.available_types
                for number in range(1, self.counts[kind] + 1)]

    @property
    def available_types(self):
        return PORT_TYPES + tuple(self.custom_types)

    def configure(self, counts: dict[str, int], reset=False, custom_types=None, manual=True):
        custom = self.custom_types if custom_types is None else list(dict.fromkeys(clean_port_name(v) for v in custom_types))
        if any(not kind or kind in PORT_TYPES for kind in custom):
            raise ValueError('Nombre personalizado no válido o repetido en el catálogo')
        available = PORT_TYPES + tuple(custom)
        if set(counts) - set(available):
            raise ValueError('Tipo de puerto no admitido')
        updated = {kind: counts.get(kind, 0) for kind in available}
        if any(type(n) is not int or not 0 <= n <= MAX_PER_TYPE for n in updated.values()):
            raise ValueError(f'La cantidad debe estar entre 0 y {MAX_PER_TYPE}')
        self.audit_result=None
        previous = set(self.ports)
        self.custom_types = list(custom)
        self.counts = updated
        existing = set(self.ports)
        self.confirmed = set() if reset else (self.confirmed & existing)
        if reset:
            self.checks_edited = True
        if manual:
            self.reviewed = True

    def apply_proposal(self, proposal):
        self.proposal = proposal
        self.detection_state = 'done'
        # A late driver response must never undo a technician's edit or completed test.
        if self.reviewed or self.checks_edited:
            return False
        self.configure(default_usb_counts(proposal.get('counts', {})), manual=False)
        return True

    @property
    def title(self):
        return 'Puertos Disponibles'+(' · ✓ OK' if self.audit_result=='OK' else ' · ✕ F' if self.audit_result=='F' else '')

    def toggle(self, port: Port):
        if self.verification is not None and port in self.ports:
            self.audit_result=None
            current=self.verification.get(port.label,{})
            self.verification[port.label]={**current,"label":port.label,"kind":port.kind,"verified":not current.get("verified",False),"evidence":"Valoración manual desde pantalla principal"}
            self.checks_edited=True
            self.audit_result="OK" if self.ports and all(self.checked(p) for p in self.ports) else None
            return
        if port not in self.ports:
            raise ValueError('El puerto no pertenece al equipo configurado')
        self.checks_edited = True
        if port in self.confirmed:
            self.confirmed.remove(port)
        else:
            self.confirmed.add(port)
        self.audit_result="OK" if self.ports and all(self.checked(p) for p in self.ports) else None

    def display(self, port: Port) -> str:
        return (self.verification or {}).get(port.label,{}).get('display') or port.kind

    def checked(self, port: Port) -> bool:
        if self.verification is not None:return bool(self.verification.get(port.label,{}).get("verified",False))
        return port in self.confirmed

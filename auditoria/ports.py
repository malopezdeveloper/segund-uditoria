"""Lista de conectores declarada y comprobada por el auditor, sólo en esta sesión."""
from dataclasses import dataclass

PORT_TYPES = ('USB-A', 'USB-C', 'USB-C/Thunderbolt', 'HDMI', 'DisplayPort', 'miniDP',
              'VGA', 'DVI', 'RJ45', 'Audio', 'SD', 'microSD', 'Serie RS232')
MAX_PER_TYPE = 8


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

    @property
    def ports(self) -> list[Port]:
        return [Port(kind, number) for kind in PORT_TYPES
                for number in range(1, self.counts[kind] + 1)]

    def configure(self, counts: dict[str, int], reset=False):
        if set(counts) - set(PORT_TYPES):
            raise ValueError('Tipo de puerto no admitido')
        updated = {kind: counts.get(kind, 0) for kind in PORT_TYPES}
        if any(type(n) is not int or not 0 <= n <= MAX_PER_TYPE for n in updated.values()):
            raise ValueError(f'La cantidad debe estar entre 0 y {MAX_PER_TYPE}')
        self.counts = updated
        existing = set(self.ports)
        self.confirmed = set() if reset else self.confirmed & existing

    def toggle(self, port: Port):
        if port not in self.ports:
            raise ValueError('El puerto no pertenece al equipo configurado')
        if port in self.confirmed:
            self.confirmed.remove(port)
        else:
            self.confirmed.add(port)

    def checked(self, port: Port) -> bool:
        return port in self.confirmed

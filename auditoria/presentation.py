"""Presentación compacta; los datos recogidos se mantienen intactos."""
from dataclasses import replace
import re
from .model import fmt


def compact_capacities(value):
    match = re.fullmatch(r'Actual: (.*?) \| Máx: (.*?) \| Diseño: (.*?) mWh', value)
    if not match:
        return value
    values = []
    for number in match.groups():
        try:
            values.append(fmt(float(number) / 1000, 3) + ' Wh')
        except ValueError:
            values.append('N/D')
    return f'Restante: {values[0]} | Máxima: {values[1]} | Diseño: {values[2]}'


def present_rows(section):
    rows = list(section.rows)
    if section.key == 'equipo':
        # The exact same SN is prominently displayed in both frame bands.
        return [r for r in rows if r.label != 'SN']
    if section.key != 'bateria':
        return rows
    charge_rows = {r.label.split()[-1]: r for r in rows if re.fullmatch(r'BATERÍA \d+', r.label)}
    health = {}
    for row in rows:
        match = re.fullmatch(r'BAT (\d+) ESTADO', row.label)
        if match and ' | Salud estimada: ' in row.value:
            health[match[1]] = row.value.split(' | Salud estimada: ', 1)[1]
    result = []
    single = len(charge_rows) == 1
    for row in rows:
        match = re.fullmatch(r'BATERÍA (\d+)', row.label)
        if match:
            value = row.value.removeprefix('Carga: ')
            if match[1] in health:
                value += ' | Salud estimada: ' + health[match[1]]
            result.append(replace(row, label='CARGA' if single else row.label + ' CARGA', value=value))
            continue
        match = re.fullmatch(r'BAT (\d+) (ESTADO|CAPACIDAD|DATOS)', row.label)
        if match:
            kind = match[2]
            label = 'MEDIDAS' if kind == 'DATOS' else kind
            if not single:
                label = f'BAT {match[1]} {label}'
            value = row.value
            if kind == 'ESTADO':
                value = value.split(' | Salud estimada: ', 1)[0]
            elif kind == 'CAPACIDAD':
                value = compact_capacities(value)
            result.append(replace(row, label=label, value=value))
        else:
            result.append(row)
    return result

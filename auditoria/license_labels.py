"""Etiquetas manuales: no describen ni modifican automáticamente el canal Windows.

Canales, programas de adquisición y métodos de activación se agrupan por separado.
"""

LABEL_GROUPS = (
    ('OEM', ('OEM', 'OEM_DM / OA3', 'OEM System Builder', 'OEM-COA', 'OEM-SLP',
             'OEM_COA_NSLP', 'OEM_COA_SLP')),
    ('Venta individual', ('Retail', 'Retail FPP', 'Retail ESD')),
    ('Reacondicionamiento', ('MAR', 'CMAR', 'MAR Citizenship')),
    ('Volumen', ('MAK', 'KMS cliente / GVLK', 'KMS host / CSVLK', 'ADBA')),
    ('Digital y suscripción', ('Licencia digital', 'Suscripción Enterprise E3/E5',
                              'Suscripción Education A3/A5')),
    ('Otros programas', ('Evaluación', 'Visual Studio / MSDN', 'Azure Dev Tools for Teaching')),
    ('Sin determinar', ('Sin determinar',)),
)
MAX_LABEL_LENGTH = 60


def normalize_label(value: str) -> str:
    # One concept on one line. Keep the auditor's spelling and capitalization.
    return ' '.join(value.replace('\x00', '').split()).rstrip(': ')[:MAX_LABEL_LENGTH].strip()


def label_caption(value: str) -> str:
    value = normalize_label(value)
    if not value or value.casefold() == 'registro':
        return 'CLAVE REGISTRO'
    return value if value.casefold().startswith('clave ') else f'CLAVE {value}'

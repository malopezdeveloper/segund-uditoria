"""Catálogo local y conservador. Sólo la clave COMPLETA identifica una genérica.

No se consulta ningún servicio externo ni se instala ninguna clave.
Los sufijos sirven para comparar con la instalada, nunca para clasificar por sí solos.
"""

# Claves predeterminadas de instalación habituales en Windows 10/11.
INSTALLATION_KEYS = frozenset({
    'VK7JG-NPHTM-C97JM-9MPGT-3V66T',  # Pro
    'YTMG3-N6DKC-DKB77-7M9GH-8HVX7',  # Home
})

# GVLK de clientes Windows 10/11 y LTSC/LTSB. Catálogo revisado: 2026-12-01.
# Fuente: https://learn.microsoft.com/windows-server/get-started/kms-client-activation-keys
# Son claves públicas de cliente; NO son claves privadas de host KMS ni MAK.
KMS_KEYS = frozenset({
    'W269N-WFGWX-YVC9B-4J6C9-T83GX',
    'MH37W-N47XK-V7XM9-C7227-GCQG9',
    'NRG8B-VKK3Q-CXVCJ-9G2XF-6Q84J',
    '9FNHH-K3HBT-3W4TD-6383H-6XYWF',
    '6TP4R-GNPTD-KYYHQ-7B7DP-J447Y',
    'YVWGF-BXNMC-HTQYQ-CPQ99-66QFC',
    'NW6C2-QMPVW-D7KKK-3GKT6-VCFB2',
    '2WH4N-8QGBV-H22JP-CT43Q-MDWWJ',
    'NPPR9-FWDCX-D2C8J-H872K-2YT43',
    'DPH2V-TTNVB-4X9Q3-TJR4H-KHJW4',
    'YYVX9-NTFWV-6MDM3-9PT4T-4M68B',
    '44RPN-FTY23-9VTTB-MP9BX-T84FV',
    'M7XTQ-FN8P6-TTKYV-9D4CC-J462D',
    '92NFX-8DJQP-P6BBQ-THF9C-7CG2H',
    'KBN8V-HFGQ4-MGXVD-347P6-PDQGT',
    'DCPHK-NFMTC-H88MJ-PFHPY-QJ4BJ',
    'QFFDN-GRT3P-VKWWX-X7T3R-8B639',
    'WNMTR-4C88C-JK8YV-HQ7T2-76DF9',
    '2F77B-TNFGY-69QQF-B8YKP-D69TJ',
})


def generic_kind(full_key: str | None) -> str | None:
    if full_key in INSTALLATION_KEYS:
        return 'INSTALACIÓN'
    if full_key in KMS_KEYS:
        return 'KMS'
    return None

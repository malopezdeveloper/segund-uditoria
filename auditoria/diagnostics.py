"""Diagnóstico técnico con ocultación de claves completas, incluidas excepciones."""
import logging
import re

KEY_PATTERN=re.compile(r'(?i)\b[A-Z0-9]{5}(?:-[A-Z0-9]{5}){4}\b')


def redact(value):
    return KEY_PATTERN.sub('[CLAVE OCULTA]',str(value))


def error_details(exc):
    values=[type(exc).__name__,redact(str(exc))]
    for name in ('hresult','winerror','errno'):
        value=getattr(exc,name,None)
        if isinstance(value,int):values.append(f'{name}={value} (0x{value & 0xffffffff:08X})')
    if getattr(exc,'args',None) and isinstance(exc.args[0],int):
        values.append(f'code=0x{exc.args[0] & 0xffffffff:08X}')
    return ' | '.join(values)


class SafeFormatter(logging.Formatter):
    def format(self,record):
        return redact(super().format(record))

"""Versioned audit evidence, separate from the text and colour shown by a view."""
from dataclasses import dataclass,asdict
import base64
import json
import re

PREFIX=b'AUDIT_RESULT:'

@dataclass(frozen=True)
class TestResult:
    test:str
    verdict:str
    method:str
    evidence:str
    recorded_utc:str
    version:int=1

    def document(self):return asdict(self)


def decode_result(line):
    line=line.rstrip(b'\r\n')
    if not line.startswith(PREFIX):return None
    if len(line)>16384:raise ValueError('Resultado demasiado grande')
    doc=json.loads(base64.b64decode(line[len(PREFIX):],validate=True))
    if not isinstance(doc,dict) or doc.get('version')!=1:raise ValueError('Versión no admitida')
    if not isinstance(doc.get('test'),str) or not re.fullmatch(r'[\w /áéíóúÁÉÍÓÚ·-]{1,80}',doc['test']):raise ValueError('Prueba no válida')
    if doc.get('verdict') not in ('OK','F') or doc.get('method') not in ('manual','automatic'):raise ValueError('Valoración no válida')
    for key,limit in (('evidence',2000),('recorded_utc',64)):
        if not isinstance(doc.get(key),str) or len(doc[key])>limit:raise ValueError('Evidencia no válida')
    return TestResult(**{key:doc[key] for key in ('test','verdict','method','evidence','recorded_utc')})

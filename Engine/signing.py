"""Firma Authenticode local después de PyInstaller y antes del ZIP."""
import hashlib
import json
import os
from pathlib import Path
import subprocess


def sign_executable(exe, engine, runner=None):
    runner = runner or subprocess.run
    exe, engine = Path(exe), Path(engine)
    report = exe.parent / 'signature-info.json'
    report.unlink(missing_ok=True)
    powershell = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    command = [str(powershell), '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
               '-File', str(engine / 'firmar.ps1'), '-ExePath', str(exe),
               '-IdentityDir', str(engine / 'signing'), '-ReportPath', str(report)]
    result = runner(command, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if result.returncode:
        raise RuntimeError('No se pudo firmar el EXE. ' + (result.stderr or result.stdout).strip())
    if not report.is_file():
        raise RuntimeError('La firma no generó el informe de verificación.')
    info = json.loads(report.read_text(encoding='utf-8-sig'))
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    if (info.get('type') != 'self-signed' or info.get('verification') not in {'Valid', 'NotTrusted'}
            or str(info.get('sha256', '')).lower() != digest):
        raise RuntimeError('El informe de firma no corresponde al EXE generado o contiene un error.')
    return info

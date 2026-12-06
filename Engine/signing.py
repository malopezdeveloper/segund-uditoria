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
    status=info.get('verification')
    accepted=status in {'Valid','NotTrusted'}
    if 'native_verification' in info:
        common=(info.get('identity_verified') is True and info.get('self_signed') is True
                and info.get('acceptance')=='local-self-signed-policy')
        root_only=(info.get('native_verification')=='0x800B0109'
                   and info.get('only_untrusted_root') is True
                   and info.get('chain_status')==['UntrustedRoot'])
        accepted=common and ((status=='Valid' and info.get('native_verification')=='0x00000000')
                             or (status in {'NotTrusted','UnknownError'} and root_only))
    elif status=='UnknownError':
        accepted=False
    if (info.get('type') != 'self-signed' or not accepted
            or str(info.get('sha256', '')).lower() != digest):
        raise RuntimeError('El informe de firma no corresponde al EXE generado o contiene un error.')
    return info

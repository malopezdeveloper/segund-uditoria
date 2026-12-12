"""Genera el EXE Windows y deja un registro de la compilación en Engine."""
from pathlib import Path
import argparse
from datetime import datetime
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
import zipfile

try:
    from .signing import sign_executable
except ImportError:
    from signing import sign_executable

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / 'Engine'


def main():
    parser = argparse.ArgumentParser(description='Generar SegundaAuditoria.exe en Windows.')
    parser.add_argument('--onefile', action='store_true', help='Un solo EXE; puede tardar más al iniciar.')
    args = parser.parse_args()
    if os.name != 'nt':
        parser.error('El EXE debe generarse en Windows. Ejecuta Engine/compilar.cmd allí.')
    if platform.machine().lower() not in {'amd64', 'x86_64'}:
        parser.error('La compilación preparada requiere Windows x64 y Python x64.')
    destination = ENGINE / 'dist' / ('archivo_unico' if args.onefile else 'portable')
    work = ENGINE / 'build' / ('onefile' if args.onefile else 'onedir')
    work.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--noupx',
               '--onefile' if args.onefile else '--onedir', '--windowed', '--name', 'SegundaAuditoria',
               '--distpath', str(destination), '--workpath', str(work), '--specpath', str(work),
               '--paths', str(ROOT), '--hidden-import', 'win32timezone',
               '--hidden-import', 'win32com.client', '--hidden-import', 'pythoncom',
               '--hidden-import', 'pywintypes']
    native=work/'native'/'AuditHardware.dll'
    native.parent.mkdir(parents=True,exist_ok=True)
    native_build=subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(ENGINE/'compilar_motor.ps1'),'-OutputPath',str(native)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
    if native_build.stdout:print(native_build.stdout)
    if native_build.returncode:
        (ENGINE/'compilacion.log').write_text(native_build.stdout or 'No se pudo compilar el motor nativo.',encoding='utf-8')
        return native_build.returncode

    manifest=json.loads((ROOT/'Scripts/motor_fuentes.json').read_text(encoding='utf-8-sig'))
    assets=['pruebas_hardware.ps1','comprobar_activacion.ps1','cargar_motor.ps1','motor_fuentes.json','diagnostico.ps1','catalogos.json','modelos_puertos.json']+manifest['sources']
    for name in assets:
        command += ['--add-data',str(ROOT/'Scripts'/name)+os.pathsep+'manual_tests']
    for path in (native,Path(str(native)+'.json')):
        command += ['--add-data',str(path)+os.pathsep+'manual_tests']
    command.append(str(ROOT/'main.py'))
    log_path = ENGINE / 'compilacion.log'
    with log_path.open('w', encoding='utf-8') as log:
        process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, encoding='utf-8', errors='replace')
        for line in process.stdout:
            print(line, end='')
            log.write(line)
        code = process.wait()
    if code:
        print(f'Falló la compilación. Consulta {log_path}', file=sys.stderr)
        return code
    exe = destination / ('SegundaAuditoria.exe' if args.onefile else 'SegundaAuditoria/SegundaAuditoria.exe')
    if not exe.is_file():
        print('PyInstaller terminó sin generar el EXE esperado.', file=sys.stderr)
        return 1
    print('Firma automática local: se crea en la primera compilación y se reutiliza después.')
    print('No requiere certificados comprados, cuenta externa ni configuración de firma.')
    try:
        signature = sign_executable(exe, ENGINE)
    except (OSError, RuntimeError, ValueError) as exc:
        with log_path.open('a', encoding='utf-8') as log:
            log.write(f'\nError de firma: {exc}\n')
        print(f'La firma ha fallado: {exc}\nNo se ha generado un nuevo paquete USB.', file=sys.stderr)
        return 1
    if signature.get('native_verification')=='0x800B0109':
        print('Firma local aplicada: raíz autofirmada sin confianza pública de Windows. Se continúa con el paquete USB.')
    versions = {name: importlib.metadata.version(name) for name in
                ('PyInstaller', 'PySide6-Essentials', 'pywin32')}
    info = {'fecha': datetime.now().isoformat(timespec='seconds'), 'python': sys.version,
            'platform': platform.platform(), 'dependencias': versions, 'onefile': args.onefile, 'firma': signature}
    info_path = destination / 'build-info.json'
    info_path.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding='utf-8')
    archive = destination / 'SegundaAuditoria_USB.zip'
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as output:
        if args.onefile:
            output.write(exe, exe.name)
            output.write(exe.parent / 'signature-info.json', 'signature-info.json')
        else:
            for path in sorted(exe.parent.rglob('*')):
                if path.is_file():
                    output.write(path, path.relative_to(destination))
        output.write(info_path, 'build-info.json')
    print('Firma local autofirmada: no garantiza confianza de Windows ni evita SmartScreen.')
    print(f'\nEXE generado: {exe}\nPaquete para USB: {archive}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

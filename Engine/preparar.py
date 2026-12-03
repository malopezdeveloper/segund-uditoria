"""Prepara un entorno aislado para ejecutar o compilar; sólo en el PC de desarrollo."""
from pathlib import Path
import argparse
import hashlib
import os
import struct
import subprocess
import sys
import venv
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / 'Engine'
ENV = ENGINE / '.venv'


def run(command):
    subprocess.run([str(x) for x in command], cwd=ROOT, check=True)


def environment_ready(python):
    if not python.is_file():return False
    try:
        result=subprocess.run([str(python),'-c',
            "import sys,struct,platform,sysconfig; sys.exit(0 if (3,10)<=sys.version_info[:2]<(3,15) and struct.calcsize('P')==8 and platform.python_implementation()=='CPython' and platform.machine().lower() in ('amd64','x86_64') and not sysconfig.get_config_var('Py_GIL_DISABLED') else 1)"],
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return result.returncode==0
    except OSError:
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['run', 'build'])
    parser.add_argument('--demo', action='store_true')
    parser.add_argument('--onefile', action='store_true')
    args = parser.parse_args()
    if os.name != 'nt':
        parser.error('La preparación y la compilación del EXE se ejecutan en Windows.')
    if not (3, 10) <= sys.version_info[:2] < (3, 15) or struct.calcsize('P') != 8:
        parser.error('Usa Python de 64 bits, versiones 3.10 a 3.14; se recomienda 3.12.')
    python = ENV / 'Scripts' / 'python.exe'
    if not environment_ready(python):
        if ENV.exists():
            backup=ENV.with_name('.venv.incompatible-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
            ENV.rename(backup)
            print(f'El entorno anterior no funciona. Se conserva en {backup.name}.',flush=True)
        print('Creando entorno de desarrollo en Engine/.venv...', flush=True)
        venv.EnvBuilder(with_pip=True).create(ENV)
    requirement = ROOT / 'requirements.txt' if args.mode == 'run' else ENGINE / 'requirements-build.txt'
    files = [ROOT / 'requirements.txt'] + ([ENGINE / 'requirements-build.txt'] if args.mode == 'build' else [])
    signature = hashlib.sha256(b''.join(p.read_bytes() for p in files)).hexdigest()
    stamp = ENV / f'{args.mode}-requirements.sha256'
    modules = ['PySide6.QtWidgets', 'win32api', 'win32com.client', 'pythoncom']
    if args.mode == 'build':
        modules.append('PyInstaller')
    check = subprocess.run([str(python), '-c', ';'.join(f'import {m}' for m in modules)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if check.returncode or not stamp.exists() or stamp.read_text() != signature:
        print('Instalando dependencias. Se necesita Internet la primera vez...', flush=True)
        run([python, '-m', 'pip', 'install', '-r', requirement])
        stamp.write_text(signature)
    if args.mode == 'build':
        command = [python, ENGINE / 'build.py']
        if args.onefile:
            command.append('--onefile')
        run(command)
    else:
        command = [python, ROOT / 'main.py']
        if args.demo:
            command.extend(['--demo', '--portatil'])
        run(command)


if __name__ == '__main__':
    try:
        main()
    except (subprocess.CalledProcessError, OSError) as exc:
        print(f'No se ha podido completar la operación: {exc}', file=sys.stderr)
        raise SystemExit(1)

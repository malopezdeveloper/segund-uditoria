"""Prepara un entorno aislado para ejecutar o compilar; sólo en el PC de desarrollo."""
from pathlib import Path
import argparse
import hashlib
import os
import struct
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / 'Engine'
ENV = ENGINE / '.venv'


def run(command):
    subprocess.run([str(x) for x in command], cwd=ROOT, check=True)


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
    if not python.exists():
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

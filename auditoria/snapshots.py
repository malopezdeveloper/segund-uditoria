"""Capturas PNG junto al EXE real o a main.py, nunca en el temporal de PyInstaller."""
from datetime import datetime
from pathlib import Path
import re
import sys


def application_directory():
    if getattr(sys,'frozen',False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def snapshot_name(serial, when=None):
    name=re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', str(serial or '')).strip(' .')[:100].rstrip(' .')
    if not name or name.upper() in {'N/D','N_D','CONSULTANDO…','NO DISPONIBLE'}:
        name='SN_NO_DISPONIBLE'
    stamp=(when or datetime.now()).strftime('%Y-%m-%d_%H-%M-%S_%f')[:-3]
    return f'{name}_{stamp}.png'


def save_snapshot(pixmap, serial, directory=None, when=None):
    from PySide6.QtCore import QBuffer,QByteArray,QIODevice
    if pixmap.isNull():raise OSError('La captura está vacía.')
    data=QByteArray();buffer=QBuffer(data)
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):raise OSError('No se pudo preparar la captura PNG.')
    try:
        if not pixmap.save(buffer,'PNG'):raise OSError('No se pudo generar la captura PNG.')
    finally:buffer.close()
    folder=Path(directory) if directory is not None else application_directory()/'snapshoot'
    folder.mkdir(parents=True,exist_ok=True)
    name=snapshot_name(serial,when)
    for number in range(10000):
        path=folder/(name if number==0 else f'{Path(name).stem}_{number}.png')
        try:stream=path.open('xb')
        except FileExistsError:continue
        try:
            with stream:stream.write(bytes(data))
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return path
    raise OSError('No se pudo obtener un nombre libre para la captura.')

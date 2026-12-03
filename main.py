"""Entrada de aplicación y de PyInstaller."""
from pathlib import Path
import argparse
import logging
from logging.handlers import RotatingFileHandler
import sys
import tempfile
import platform
import uuid
from auditoria.diagnostics import SafeFormatter,error_details


def configure_logging():
    root = Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).parent
    failures=[]
    for directory in (root, Path(tempfile.gettempdir()) / 'SegundaAuditoria'):
        try:
            directory.mkdir(parents=True, exist_ok=True)
            handler = RotatingFileHandler(directory / 'SegundaAuditoria.log', maxBytes=1_000_000,
                                          backupCount=2, encoding='utf-8')
            handler.setFormatter(SafeFormatter('%(asctime)s %(levelname)s pid=%(process)d thread=%(threadName)s %(name)s: %(message)s'))
            logging.basicConfig(level=logging.INFO, handlers=[handler])
            logging.getLogger(__name__).info('Inicio sesión=%s; sistema=%s; arquitectura=%s; python=%s; log=%s',uuid.uuid4().hex[:12],platform.platform(),platform.machine(),platform.python_version(),directory / 'SegundaAuditoria.log')
            for reason in failures:
                logging.getLogger(__name__).warning('Log principal no escribible; se usa temporal: %s',reason)
            return directory / 'SegundaAuditoria.log'
        except OSError as exc:
            failures.append(error_details(exc))
            continue
    fallback=logging.StreamHandler()
    fallback.setFormatter(SafeFormatter('%(asctime)s %(levelname)s %(message)s'))
    logging.basicConfig(level=logging.WARNING,handlers=[fallback])


def main(argv=None):
    parser = argparse.ArgumentParser(description='Características del equipo: consulta local para foto de salida.')
    parser.add_argument('--demo', action='store_true', help='Vista con datos ficticios; no audita el equipo.')
    parser.add_argument('--portatil', action='store_true', help='Añadir batería y pantalla en la demostración.')
    parser.add_argument('--screenshot', type=Path, help='Guardar previsualización (sólo junto con --demo).')
    parser.add_argument('--size', default='1366x768', help='Tamaño de previsualización de la demostración.')
    args = parser.parse_args(argv)
    if args.screenshot and not args.demo:
        parser.error('--screenshot requiere --demo; la imagen de ejemplo siempre queda marcada.')
    if args.portatil and not args.demo:
        parser.error('--portatil sólo se utiliza junto con --demo.')
    log_path=configure_logging()
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QMessageBox
    from auditoria.ui import AuditWindow
    app = QApplication.instance() or QApplication(sys.argv[:1])
    if log_path is None:
        QMessageBox.warning(None,'Registro de diagnóstico no disponible','No se pudo crear el log junto a la aplicación ni en la carpeta temporal. Revisa los permisos de escritura.')
    app.setApplicationName('Características del equipo')
    app.setOrganizationName('Pulsia')
    if sys.platform != 'win32' and not args.demo:
        QMessageBox.information(None, 'Características del equipo',
                                'La lectura de hardware requiere Windows. Usa --demo para previsualizar.')
        return 1
    from auditoria.demo import sections
    window = AuditWindow(sections(args.portatil) if args.demo else None)
    window.resize(*map(int, args.size.lower().split('x')))
    if args.screenshot:
        window.show()
        def save():
            args.screenshot.parent.mkdir(parents=True, exist_ok=True)
            if not window.grab().save(str(args.screenshot)):
                logging.error('No se pudo guardar la previsualización')
                app.exit(1)
            else:
                app.quit()
        QTimer.singleShot(400, save)
    else:
        window.showFullScreen()
    def exception_hook(exc_type, exc_value, traceback):
        logging.getLogger(__name__).error('Error de aplicación', exc_info=(exc_type, exc_value, traceback))
        QMessageBox.critical(window, 'Características del equipo', 'Se ha producido un error. Consulta SegundaAuditoria.log.')
    sys.excepthook = exception_hook
    return app.exec()


if __name__ == '__main__':
    raise SystemExit(main())

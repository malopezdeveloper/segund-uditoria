"""Entrada de aplicación y de PyInstaller."""
from pathlib import Path
import argparse
import logging
import sys


def configure_logging():
    from auditoria.session_log import SessionLog
    return SessionLog()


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
    session_log=configure_logging()
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QMessageBox
    from auditoria.ui import AuditWindow
    app = QApplication.instance() or QApplication(sys.argv[:1])
    if session_log.path is None:
        QMessageBox.warning(None,'Registro de diagnóstico no disponible','No se pudo crear el log junto a la aplicación ni en la carpeta temporal. Revisa los permisos de escritura.')
    app.setApplicationName('Características del equipo')
    app.setOrganizationName('Pulsia')
    if sys.platform != 'win32' and not args.demo:
        QMessageBox.information(None, 'Características del equipo',
                                'La lectura de hardware requiere Windows. Usa --demo para previsualizar.')
        return 1
    from auditoria.demo import sections
    window = AuditWindow(sections(args.portatil) if args.demo else None, session_log=session_log)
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
        QMessageBox.critical(window, 'Características del equipo', 'Se ha producido un error. Consulta el log del equipo en snapshoot.')
    sys.excepthook = exception_hook
    try:
        return app.exec()
    finally:
        session_log.close()


if __name__ == '__main__':
    from multiprocessing import freeze_support
    freeze_support()
    raise SystemExit(main())

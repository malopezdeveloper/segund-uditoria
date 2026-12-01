# Engine

- `compilar.cmd`: prepara dependencias y genera un paquete portable con EXE.
- `compilar.cmd --onefile`: genera un único EXE.
- `demo.cmd`: prueba de la ventana con datos ficticios.
- `preparar.py`: entorno aislado para ejecución y compilación.
- `build.py`: invocación de PyInstaller, log, versiones y ZIP para USB.

Se necesita Windows x64, Python x64 (se recomienda 3.12) e Internet para instalar las dependencias en el equipo de desarrollo. No hace falta Visual Studio ni un compilador C externo para este proyecto. Los PCs de auditoría sólo necesitan el paquete generado.

El entorno `.venv`, `build`, `dist` y los registros quedan excluidos de Git. El ZIP de la modalidad portable incluye el EXE y sus bibliotecas; no copies únicamente el EXE fuera de su carpeta.

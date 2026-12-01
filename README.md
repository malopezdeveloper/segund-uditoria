# Información del equipo — SN

Script portable de consulta para Windows 10/11 con Windows PowerShell 5.1. No instala programas ni cambia la configuración del equipo.

## Uso

Descarga el repositorio desde **Code → Download ZIP**, extrae los archivos y ejecuta `sn.cmd`. Mantén `sn.cmd` y `sn.ps1` en la misma carpeta.

- Pantalla completa y dos columnas, con tamaño de letra ajustado al contenido.
- **Esc**: salir. **F11**: alternar entre pantalla completa y ventana.
- Consultas en segundo plano: cada apartado aparece cuando sus datos están disponibles.

## Información mostrada

- Fabricante, modelo y número de serie proporcionados por la BIOS.
- Windows instalado, clave del Registro (`BackupProductKeyDefault`), clave OEM del firmware, canal y activación de Windows.
- Comparación de claves completas: una sola clave cuando coinciden; aviso resaltado y datos separados cuando difieren. Si falta alguna, se indica que no se pueden comparar.
- RAM total y módulos numerados, una línea por módulo con separadores `|`.
- Discos físicos numerados: tipo disponible, modelo, capacidad, interfaz y número de serie, una línea por disco.
- Resolución del escritorio en portátiles, incluidos los monitores externos conectados.
- Batería solo cuando se detecta: carga, estado, capacidad, salud, voltaje, ciclos y estimaciones de corriente cuando el firmware suministra los datos necesarios.

## Límites

La clave del Registro puede ser genérica o anterior. El estado de activación mostrado corresponde a la licencia instalada en Windows; no valida por separado las claves almacenadas. Los datos no proporcionados por Windows o por el firmware se indican como no disponibles. Con muchos dispositivos o líneas largas, la letra se reduce para mantener el contenido en una pantalla.

La sintaxis se ha comprobado con un analizador de PowerShell. La interfaz y las consultas de hardware están pendientes de validación en equipos Windows reales.

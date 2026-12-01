# Información del equipo — segunda auditoría

Vista de consulta para fotografiar la pantalla en la auditoría de salida, antes de la evaluación en calidad. Compatible con Windows 10/11 y Windows PowerShell 5.1. No instala programas ni cambia la configuración del equipo.

## Uso

Descarga desde **Code → Download ZIP**, extrae los archivos y ejecuta `sn.cmd`. Mantén `sn.cmd` y `sn.ps1` juntos.

- Pantalla completa, letra en negrita y tamaño automático para que todo quepa.
- Datos generales en columnas cuando hay batería o pantalla; RAM y discos a todo el ancho para facilitar su lectura.
- Una línea por concepto, módulo de RAM y disco, con numeración y separadores `|`.
- **Esc**: salir. **F11**: alternar entre pantalla completa y ventana.
- Consultas independientes en segundo plano. Espera a que desaparezcan los avisos de consulta antes de fotografiar.

## Datos

Marca, modelo y SN; Windows, canal y activación; claves del Registro y OEM; RAM instalada; discos con modelo, capacidad y SN; resolución en portátiles; batería si se detecta, con carga, salud, capacidad y datos eléctricos disponibles.

Las claves iguales se muestran una vez. Si difieren, las dos aparecen resaltadas. La ausencia de una clave se indica como NO DISPONIBLE. Windows sin activar también se resalta.

## Límites

La clave del Registro (`BackupProductKeyDefault`) puede ser genérica o anterior. El canal y la activación pertenecen a la licencia instalada en Windows, no validan por separado las claves almacenadas. Los datos dependen de lo que suministren Windows y el firmware. Los mA son estimaciones derivadas de potencia y voltaje.

Con muchos dispositivos o líneas largas, el tamaño de letra se reduce. La sintaxis de la interfaz y las seis consultas se ha comprobado con un analizador de PowerShell; el funcionamiento visual y las consultas de hardware necesitan validación en Windows real.

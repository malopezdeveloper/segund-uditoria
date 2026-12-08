# Engine

- `compilar.cmd`: prepara dependencias y genera un paquete portable con EXE.
- `compilar.cmd --onefile`: genera un único EXE.
- `demo.cmd`: prueba de la ventana con datos ficticios.
- `preparar.py`: entorno aislado para ejecución y compilación.
- `build.py`: invocación de PyInstaller, log, versiones y ZIP para USB.

Se necesita Windows x64, Python x64 (se recomienda 3.12) e Internet para instalar las dependencias en el equipo de desarrollo. No hace falta Visual Studio ni un compilador C externo para este proyecto. Los PCs de auditoría sólo necesitan el paquete generado.

El entorno `.venv`, `build`, `dist` y los registros quedan excluidos de Git. El ZIP de la modalidad portable incluye el EXE y sus bibliotecas; no copies únicamente el EXE fuera de su carpeta.

## Firma que genera el compilador

La única modalidad incluida es **autofirmada local**, generada automáticamente. No necesitas aportar certificados, archivos PFX, claves, cuentas ni servicios. No hay un selector de firmas comerciales.


`compilar.cmd` y `compilar.cmd --onefile` firman el EXE principal automáticamente **después de compilar y antes de crear el ZIP**. Se usa Authenticode con SHA-256 y un certificado RSA de 3072 bits, autofirmado, válido durante tres años, con el nombre genérico **Caracteristicas del equipo - Firma local**. No requiere instalar el SDK ni modificar el almacén de confianza.

La primera compilación crea el certificado de firma en **Certificados del usuario actual → Personal** (`Cert:\CurrentUser\My`). La clave privada es no exportable y queda protegida por Windows. `Engine/signing/identity.json` conserva la huella para reutilizar la misma identidad en las siguientes compilaciones de ese usuario y PC; `public.cer` sólo contiene el certificado público. La carpeta queda excluida de Git y del ZIP USB. No copies ni publiques claves privadas.

El compilador comprueba la firma y guarda la huella, caducidad, resultado y SHA-256 del EXE en `signature-info.json` y `build-info.json`. Si falla la firma, se detiene y no crea un ZIP nuevo. Los paquetes antiguos no se actualizan: revisa fecha e informe antes de distribuirlos. Se firma el EXE principal; no se modifican las firmas de DLL de terceros.

**Autofirmado no significa editor validado ni aplicación aprobada por Microsoft.** Es normal que aparezca `NotTrusted`; no se instala automáticamente el certificado como raíz de confianza, no se desactiva Defender y no se garantiza eliminar los avisos o bloqueos de SmartScreen/Smart App Control. Para distribución con confianza pública hace falta un servicio o certificado de firma reconocido.

Conserva el perfil de Windows del equipo de compilación y `Engine/signing/identity.json`. Si cambias de PC/usuario o caduca el certificado, la firma fallará; retirar expresamente `identity.json` permite crear una identidad nueva en la siguiente compilación (con otra huella). No se regenera silenciosamente una identidad que falta en el almacén. La firma no tiene sello de tiempo externo; su validación depende de la vigencia del certificado.

La firma real debe probarse en Windows; las pruebas automatizadas de Python verifican el flujo, el informe y la correspondencia con el EXE usando procesos simulados.

## Selección del intérprete

Los CMD usan `lanzar.ps1` y `python_runtime.ps1` para comprobar los intérpretes **realmente ejecutables**, sin instalar runtimes. Se admite CPython x64 estándar (con GIL) 3.10–3.14. Se prefiere `AUDITORIA_PYTHON` si lo defines, luego un `.venv` válido, después versiones explícitas de `py` (3.12, 3.13, 3.14, 3.11, 3.10) y finalmente Python de PATH, evitando los alias que abren Store. No se usa un `py -3` predeterminado que pueda apuntar a una instalación ausente. La instalación automática del gestor se desactiva sólo durante cada comprobación.

Si sólo tienes el gestor `py`, instala un runtime con **`py install 3.12`** y vuelve a ejecutar `compilar.cmd`; también puedes instalar Python x64 desde python.org. Se imprime la versión y ruta seleccionadas. Si `.venv` no puede arrancar o no es compatible, se conserva como `.venv.incompatible-<fecha>` y se crea otro con el intérprete seleccionado.

Descarga el repositorio completo para tener los nuevos lanzadores. Las pruebas de detección y selección se pueden ejecutar con `powershell -NoProfile -File Engine/probar_runtime.ps1 -PythonPath C:\ruta\python.exe`. La ejecución de los CMD y la creación real del EXE requieren Windows.

## Auxiliares para pruebas manuales

La compilación incluye `pruebas_hardware.ps1`, `hardware_tests.cs`, `advanced_tests.cs`, `audit_context.cs`, `component_info.cs` y `diagnostico.ps1` como datos internos tanto en `--onedir` como en `--onefile`. Sólo se ejecutan al pulsar una prueba. En modo archivo único se leen desde el paquete temporal, pero los logs y fotos siempre se guardan junto al EXE real, en `snapshoot`.

Los equipos auditados requieren Windows PowerShell 5.1 y los componentes de Windows para WinForms, voz y DirectShow. No se añaden OpenCV, Qt Multimedia ni runtimes Python al PC cliente. `probar_hardware.ps1` comprueba compilación y separación estéreo en Windows sin utilizar dispositivos. La cámara, sonido y conectores reales requieren prueba física.

El auxiliar empaquetado incluye también el inventario de dispositivos (SetupAPI + WMI), accesible con el botón Dispositivos bajo el SN. No requiere dependencias adicionales. `probar_hardware.ps1` valida sus reglas de presencia, unión de datos y búsqueda sin consultar hardware.

El auxiliar nativo se compila con ambos archivos C# en una misma llamada a Add-Type. El paquete permite grabación temporal de micrófono y Auditoría avanzada sin dependencias externas adicionales. `probar_hardware.ps1` también valida RAM de muestra y escritura/lectura temporal de 64 MiB dentro de un directorio temporal de prueba que se elimina. No ejecuta micrófono, carga CPU/GPU ni reinicios. Las pruebas físicas deben validarse en Windows.

Auditoría avanzada recibe la instantánea de pantalla por entrada estándar, sin archivos temporales. Add-Type compila los tres C# y referencia System.Runtime.Serialization/System.Xml de .NET Framework. No se añade una dependencia de terceros.

`component_info.cs` añade las fichas por componente y el informe completo de hardware al guardar una foto. El paquete incluye los cuatro C#; la generación del informe se ejecuta en un proceso separado y escribe junto al EXE real.

`probar_interfaz_avanzada.ps1` abre ventanas WinForms de validación con datos simulados y guarda capturas de la distribución; no ejecuta consultas ni pruebas de hardware. Requiere Windows PowerShell -STA.

## Corrección de firma con UnknownError / raíz no confiable

PyInstaller puede terminar correctamente y fallar después el empaquetado porque Windows clasifica la raíz autofirmada como `UnknownError` en lugar de `NotTrusted`. El compilador consulta ahora **WinVerifyTrust** y la cadena del certificado: sólo acepta ese caso para la identidad local esperada, autofirmada, vigente, con uso de firma de código, código nativo **0x800B0109 (CERT_E_UNTRUSTEDROOT)** y una cadena cuyo único problema sea UntrustedRoot. No se acepta UnknownError de forma general.

El verificador nativo mantiene el archivo abierto sin permitir escritura durante la verificación y el cálculo SHA-256. El informe conserva el estado original de PowerShell, código nativo, comprobación de identidad, condición de raíz no confiable y hash. Python vuelve a comprobar la política y el hash del EXE antes de empaquetar. HashMismatch, caducidad, otra identidad, otros errores de confianza o evidencias incompletas siguen bloqueando el ZIP.

No se instala el certificado como raíz confiable, no se modifica Defender ni se promete evitar SmartScreen. La aceptación es exclusivamente para crear el paquete con la firma autofirmada que ya solicitaste. También se fija UTF-8 en la salida del firmador para evitar mensajes con acentos dañados.

Actualiza **Engine completo**, incluidos `authenticode_verify.cs` y `signature_policy.ps1`, conserva la carpeta local `Engine/signing` y vuelve a ejecutar `compilar.cmd`. No hace falta borrar la identidad ni instalar certificados raíz. Se reutiliza el certificado existente del perfil de Windows.

Validación: cinco pruebas Python (con casos adicionales para el error mostrado, errores de digest, identidad, cadena mixta y evidencias faltantes) y comprobaciones de política/sintaxis PowerShell. El C# nativo compila contra .NET Framework 4.8. No se ha ejecutado WinVerifyTrust ni firmado un EXE real desde Linux. Para validar el flujo en Windows: `powershell -NoProfile -File Engine/probar_firma.ps1 -Windows`. Esa prueba reutiliza la identidad existente, firma sólo un EXE mínimo generado en una carpeta temporal, altera una copia para exigir su rechazo y limpia sus archivos. No añade confianza ni modifica EXE del sistema.

Referencias de la comprobación: [WinVerifyTrust](https://learn.microsoft.com/en-us/windows/win32/api/wintrust/nf-wintrust-winverifytrust) y [códigos de confianza de Windows](https://learn.microsoft.com/en-us/windows/win32/seccrypto/certificate-and-trust-return-values).

La auditoría avanzada resumida y la verificación de conectores añaden `Scripts/audit_ports.cs`, `Scripts/component_summary.cs` y reutilizan `Scripts/display_native.cs`. `build.py` los incorpora en el auxiliar del EXE. Actualiza Scripts y Engine completos antes de recompilar; copiar sólo el `.py` no actualiza un ejecutable ya construido. `probar_hardware.ps1` incluye regresiones de correlación/inserciones sin tocar hardware; `probar_interfaz_avanzada.ps1` valida las 20 fichas de la nueva distribución en Windows.

El recorrido guiado y el teclado clásico añaden `Scripts/keyboard_layout.cs` al auxiliar compartido. El compilador lo incorpora automáticamente. Actualiza el conjunto completo de Scripts antes de recompilar. Las pruebas de interfaz Windows validan ahora 21 apartados y el avance por valoración; no ejecutan pruebas físicas en modo de validación.

La lista única de puertos añade `Scripts/usb_socket.cs`. Todos los puntos de compilación y el paquete del EXE lo incluyen. Los identificadores físicos se conservan dentro del protocolo de sesión y no se numeran en la interfaz. Copiar solamente el EXE antiguo o un único archivo de Scripts no aplica este cambio.

Las pruebas condicionales incorporan `Scripts/optional_hardware.cs`. El recolector PowerShell compila este módulo ligero para detectar hardware opcional; el auxiliar de pruebas lo comparte para filtrar menú y recorrido. Se incluyen regresiones de sobremesa, touchpad externo, mini PC sin batería y portátil. Las pruebas gráficas conservan el catálogo completo con datos simulados para validar todas las fichas; no consultan hardware real.

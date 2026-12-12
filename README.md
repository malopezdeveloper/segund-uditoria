# Características del equipo · Python

Aplicación Windows para fotografiar la información del equipo durante la auditoría de salida, antes de calidad. Pantalla completa, iconos vectoriales, texto grande en negrita y una línea por concepto o dispositivo. No cambia la configuración ni instala licencias.

## Pruebas visibles en modo foto

En Python y PowerShell se conservan los botones inferiores izquierdos de pantalla, audio, teclado, webcam, micrófono, touchpad (si existe), Wi-Fi, Bluetooth y auditoría avanzada. Se pueden abrir las pruebas y al cerrarlas se vuelve a la pantalla principal en modo foto. La captura PNG incluye esos botones y sus resultados visibles. Los controles de edición, los botones +, actualización, apagado y las acciones centrales/derechas permanecen ocultos. F8 o Escape permiten salir del modo foto.

## Actualizar toda la información

El botón **↻ Actualizar**, arriba a la derecha junto al icono del equipo, vuelve a consultar equipo, licencia/activación, RAM, discos/SMART, batería, webcam y detección de puertos. También renueva entradas/periféricos y resolución. Muestra **Actualizando…** mientras recopila; conserva los datos anteriores hasta recibir los nuevos. No borra checks de puertos, valoraciones, selección de modelo, etiquetas de licencia ni tamaños de letra. No duplica trabajadores que sigan consultando hardware. En modo foto se oculta; la demostración no consulta el equipo anfitrión. Disponible en Python y PowerShell; el EXE requiere recompilar.

## Cargador y batería en vivo

En Python y PowerShell la pantalla principal consulta el estado de alimentación de Windows aproximadamente cada **medio segundo**. Al conectar/desconectar cambia **Con cargador / Sin cargador**; conectado con batería llena muestra reposo, sin confundir conexión con carga activa. La carga global se actualiza sólo si hay una batería; no se asigna el porcentaje agregado a varios packs. La telemetría de capacidad, consumo y salud se vuelve a consultar en segundo plano cada **dos segundos**, sin trabajadores solapados ni bloquear la ventana. El tiempo real observado depende también del controlador de Windows.

Los cambios de alimentación y los errores se registran en el log. La presencia de un adaptador ACPI no acredita que el cargador siga conectado. No se crean resultados de prueba ni se modifica la salud por conectar/desconectar. Sin batería se mantiene la ocultación habitual. El modo demostración conserva sus valores ficticios y no consulta la alimentación del equipo anfitrión.

## Resumen principal de pantalla y entradas

En Python y PowerShell, el bloque izquierdo muestra equipo, licencia, resolución y **RAM siempre a la izquierda**. **Audio y entradas siempre a la derecha**, junto a batería/webcam: micrófono, altavoces, teclado y touchpad sólo cuando está detectado o indicado por el técnico. Una línea por entrada y un máximo de dos para las pantallas; con más monitores se resume el total.

## Catálogo portable de modelos y configuraciones base

Se incluye `Scripts/modelos_puertos.json` como catálogo de referencia **sin SQL ni servidor**. El catálogo ampliado el 10/12/2026 contiene **283 fichas de modelos/variantes de 8 marcas** (Acer, Apple, ASUS, Dell, Dynabook/Toshiba, HP, Lenovo y Microsoft), con modelos seleccionados del periodo posterior a 2016, fuentes específicas del fabricante y fecha de revisión. **No es una lista exhaustiva** de todos los modelos vendidos en diez años; `coverage.complete=false` lo deja explícito. No se crean fichas por semejanza de nombre ni copiando las especificaciones de otra generación. Los puertos de vídeo sobre USB-C no se añaden como conectores independientes. Los opcionales se guardan aparte y no se suman a la base.

La ampliación reúne **219 fichas Lenovo, 30 HP y 25 Dell** (las otras 9 son de otras marcas). Incluye los HP 830 G7/G8, 840 G7/G8/G9 y 850 G7/G8; Dell Latitude 5310, 5410, 5420, 5510, 7390, 7420 y 3520; ThinkPad T14/L14 Gen 1–6, Intel/AMD. También amplía ThinkPad X/E/P, ThinkBook, ThinkCentre Tiny/SFF/Tower, ThinkStation, HP ProBook/EliteDesk/ProDesk/Elite Mini y Dell OptiPlex. Las fichas son configuraciones de puertos, no combinaciones de RAM/SSD. No representan todos los modelos comerciales de HP/Dell/Lenovo.

Cada ficha conserva fuente, revisión y opcionales. Se consultaron tablas PSREF, QuickSpecs originales y manuales/guías visuales del fabricante; algunos documentos originales de HP/Dell están alojados en distribuidores, indicados en `sources`. No se copian configuraciones entre generaciones por similitud. El HP 840 G9 carga por USB-C y no recibe un DC adicional; Latitude 5310 y 5310 2-in-1 no comparten RJ45; Latitude y Precision 3520 están separados; VGA/serie del ProBook 650 G4/G5 son alternativas. Los nombres genéricos OptiPlex 7060/7080 no se asignan automáticamente a Micro al faltar todos los formatos en esta ampliación. El auditor puede registrar la unidad concreta.

El archivo está incluido tanto en el EXE (recompilar) como en PowerShell (`Scripts/modelos_puertos.json`). Se mantienen los checks pendientes y las correcciones/versiones de `modelos_puertos_usuario.json`; el catálogo no guarda pruebas superadas.

La búsqueda normaliza fabricante y nombre exacto de modelo, y también consulta la versión de producto SMBIOS cuando el nombre es un código de máquina. **Si existe en el JSON, no se realiza el inventario inicial de puertos mediante controladores.** Si hay varias versiones (Intel/AMD, Micro/SFF/Tower o versiones creadas por el auditor), pregunta cuál aplicar a esa unidad; la elección no oculta las otras versiones en equipos futuros.

Si el modelo no está registrado, se consulta la detección disponible y aparece la propuesta editable. El auditor corrige cantidades/tipos y pulsa **Guardar modelo**: se registra automáticamente para futuras unidades. Cancelar/Ahora no no guarda datos ni insiste en la misma sesión. Los nombres genéricos del firmware no se guardan como modelo compartido.

El botón **Modelos** permite editar el modelo actual o abrir **Todos los modelos / crear versiones**, con búsqueda por marca/modelo/versión. Todos los modelos son editables, incluidos los del fabricante: las correcciones se guardan como sustituciones locales por ID, sin duplicar la ficha ni alterar el catálogo distribuido. Crear otra versión conserva la original y requiere un nombre diferente.

Las altas, versiones y correcciones se guardan en **`modelos_puertos_usuario.json`**, junto al EXE/main.py; PowerShell usa el directorio superior de `Scripts` para compartir el mismo archivo. No contiene SN de unidades ni resultados de pruebas. Usa bloqueo de escritura, sustitución atómica y copia `.bak`; un JSON dañado se conserva y se registra el error. Conserva este archivo al actualizar el USB. Las altas de una unidad con SKU publicado se limitan a ese SKU; las fichas del catálogo sin SKU se aplican al modelo completo.

## Puertos del modelo y comprobación de cada unidad

La pantalla principal muestra las cantidades del modelo con **checks inicialmente pendientes**, sin verde preestablecido. El auditor puede marcar/desmarcar cada toma manualmente. Guardar o editar las cantidades del modelo no aprueba los conectores nuevos. Los resultados se conservan únicamente durante la sesión de esa unidad.

Con un modelo cargado se supervisan conexiones reales en segundo plano tanto en la pantalla principal como en **Probar puertos**. Esta supervisión es distinta del inventario inicial: consulta conexiones activas para comprobar las tomas declaradas. Una conexión con identidad física estable y tipo conocido marca un hueco disponible de ese tipo, sin superar la cantidad del modelo. Ejemplo: tres USB-A físicos distintos completan tres checks; repetir inserciones o cambiar de dispositivo en el mismo puerto no consume otro hueco. Se conserva el verde al desconectar. Si el auditor retira una confirmación, no se vuelve a marcar hasta observar la desconexión y una nueva inserción. La supervisión principal se pausa durante pruebas y ediciones para evitar escrituras concurrentes.

La clave procede de la topología del conector USB (incluyendo información de puertos compañeros cuando está disponible), del conector de vídeo publicado por el controlador o del adaptador LAN físico; **no del SN, nombre ni número de funciones del periférico**. Los dispositivos tras un hub se agrupan bajo la toma del equipo. No se asigna automáticamente un USB de formato desconocido a una toma A o C arbitraria. Si falta identidad estable o el controlador no distingue la toma (ciertos jacks y rutas DisplayPort sobre USB-C), se requiere confirmación manual; queda registrado en el log.

Sin un modelo aplicable, **Probar puertos** conserva el modo de descubrimiento por inserciones: primera lista vacía, conexiones iniciales como referencia, y nuevas tomas estables añadidas tras desconectar/reconectar. Las cantidades de referencia nunca se convierten por sí mismas en aprobados. El formulario mantiene ✓/✕ del técnico y permite editar la lista cuando hay inventario de modelo. Cambiar esa lista durante la prueba sólo cambia la unidad actual; usa **Modelos** para guardar cambios compartidos o nuevas versiones.

Validación de este flujo: **237 pruebas Python**, **107 comprobaciones PowerShell** y compilación del auxiliar C# con pruebas de identidad/capacidad de tomas contra .NET Framework 4.8. Las inserciones físicas y WinForms requieren validación en Windows. Recompila el EXE con `Engine/compilar.cmd` y conserva `modelos_puertos_usuario.json`.

Almacenamiento excluye unidades USB/UASP identificadas por bus, memorias extraíbles, tarjetas SD y almacenamiento externo identificado (1394/iSCSI). Un SSD interno NVMe/SATA permanece visible; «flash» no significa excluir SSD internos.

Los nombres de entradas proceden del inventario PnP presente, consultado en segundo plano y actualizado periódicamente. Micrófono y altavoces se identifican por sus endpoints de audio y nombres publicados; no se presupone que una salida de altavoces sea integrada ni que emita sonido correctamente; un controlador de audio por sí solo no lo acredita. «No identificado» indica que Windows no lo ha identificado, no una prueba fallida ni ausencia confirmada. «Detectado» acredita presencia, no funcionamiento; se mantienen las pruebas manuales. Los nombres completos se conservan en el contexto del informe aunque la línea visible se abrevie.

## Diagnóstico de firmware: SMBIOS directo

Python y PowerShell consultan `GetSystemFirmwareTable(RSMB)` y decodifican las estructuras **SMBIOS Tipo 8**, con alternativa `MSSmBios_RawSMBiosTables` si falla la API. En el diagnóstico, una tabla Tipo 8 completa tiene prioridad sobre su proyección `Win32_PortConnector`; no se suman ambas. Si la tabla está dañada o no publica Tipo 8, se conserva la alternativa WMI y el resto de fuentes disponibles.

La lectura distingue conector externo, referencia interna, nombre del conector y tipo de puerto; ignora los declarados internos/sin conector externo. Usa códigos SMBIOS originales, distintos de algunos códigos CIM. HDMI/DisplayPort se identifican cuando están nombrados explícitamente; el código genérico de vídeo no basta y se muestra como **Vídeo (tipo N/D)**. No hay perfiles nuevos por modelo ni recuento a partir de rutas de la GPU.

El log del SN en `snapshoot` registra método, versión cuando está disponible, cada Tipo 8 (handle, referencias y códigos), estructuras inválidas, duplicados y ausencia de declaración. No guarda el volcado completo del firmware. Es una declaración del fabricante, **no una prueba de funcionamiento**; si el firmware omite HDMI, esta lectura no puede recuperarlo ni demostrar que no exista. Estos datos no se añaden al listado de tomas comprobadas.

## Probar la aplicación Python

En el **PC de desarrollo**, instala Python **3.12 de 64 bits**. Descarga el repositorio completo desde **Code → Download ZIP**, extráelo y ejecuta:

```text
iniciar.cmd
```

La primera vez se crea un entorno en `Engine/.venv` y se descargan las dependencias (necesita Internet). En siguientes ejecuciones se reutiliza el entorno. No modifica la instalación global de Python. También admite Python x64 de 3.10 a 3.14, según la disponibilidad de las dependencias.

Para revisar el diseño con **datos ficticios**, ejecuta `Engine/demo.cmd`. La ventana se marca permanentemente como **DEMO · DATOS FICTICIOS**.

- **Esc**: salir (en modo foto, primero vuelve a la vista normal).
- **+** en cada sección (equipo, licencia, batería, pantalla, RAM, discos y puertos): aumenta su letra de forma independiente. Su tarjeta puede crecer y las demás se recolocan; el límite mantiene todos los datos en una sola pantalla, sin reducir la letra de las otras secciones. Si se reduce la ventana, los aumentos se limitan al espacio disponible. Los cambios duran esta sesión.
- El botón **Modo foto** parpadea suavemente para localizarlo.
- **F8** o **Modo foto**: ocultar controles de edición y botones + para fotografiar; las pruebas de la izquierda siguen visibles y utilizables. F8 vuelve a mostrar los demás controles.
- **F11**: alternar entre pantalla completa y ventana.
- El icono de la esquina superior derecha representa el dispositivo detectado. Púlsalo para elegir **portátil, sobremesa, mini PC, tablet o móvil**; es una corrección visual durante la sesión. Los avisos de consulta y de incidencias siguen visibles cuando corresponde, pero se elimina el texto «Datos recopilados». El aviso DEMO se conserva.

Los lanzadores detectan un CPython x64 estándar ya instalado entre 3.10 y 3.14; 3.12 es una recomendación, no una dependencia obligatoria del CMD. Si tienes únicamente Python Install Manager (`py`) sin intérprete, ejecuta `py install 3.12` o instala Python x64 desde python.org. Después vuelve a abrir el compilador. No se instalan runtimes automáticamente. Un `.venv` roto se conserva como copia y se recrea con un intérprete válido.

## Generar el EXE

En un equipo **Windows x64**, haz doble clic en:

```text
Engine/compilar.cmd
```

Crea el entorno si falta, instala PyInstaller, compila y genera:

```text
Engine/dist/portable/SegundaAuditoria/SegundaAuditoria.exe
Engine/dist/portable/SegundaAuditoria_USB.zip
```

Copia la **carpeta completa `SegundaAuditoria`**, incluido `_internal`, al USB. Los PCs auditados **no necesitan Python ni instalación**. Esta modalidad prioriza el arranque rápido.

Si prefieres un único archivo, ejecuta desde CMD:

```bat
Engine\compilar.cmd --onefile
```

El resultado estará en `Engine/dist/archivo_unico/SegundaAuditoria.exe`. Este formato se descomprime al arrancar y puede iniciar más despacio. Cada modalidad tiene su propio ZIP. El registro de compilación queda en `Engine/compilacion.log`; `build-info.json` registra las versiones de Python y dependencias usadas. El EXE se genera en Windows: este repositorio contiene el código y el generador, no un binario precompilado.

## Pantalla y datos

- **Equipo**: marca, modelo y SN suministrados por la BIOS.
- **Windows**: edición, canal y activación instalada en una línea. Se comparan los últimos cinco caracteres de la instalada (el dato que muestra `slmgr`) con las claves del Registro y del firmware. Claves ausentes: `NO DISPONIBLE`.

- **RAM**: total y módulos numerados, tipo, velocidad y fabricante/modelo, una línea por módulo.
- **Discos**: numerados con tipo, modelo, capacidad y SN. Aparecen primero los datos básicos y después se completa la clasificación SSD/HDD cuando está disponible.
- **Pantalla**: sólo si Windows identifica el equipo como portátil; resolución actual de cada monitor conectado.
- **Batería**: sólo cuando se detecta; carga, cargador, salud estimada, capacidades, voltaje, potencia, mA estimados y ciclos cuando el firmware informa de ellos.

### Selección de claves para la foto

| Resultado | Claves que aparecen |
| --- | --- |
| La instalada coincide parcialmente sólo con OEM | Sólo OEM, sin la línea de clave instalada |
| Coincide parcialmente sólo con Registro | Registro y OEM disponibles |
| Registro y OEM son exactamente iguales | Una sola clave con ambos orígenes |
| Registro y OEM son distintas pero comparten el sufijo instalado | Ambas; coincidencia ambigua |
| No hay coincidencia, falta el sufijo o hay varios registros activos incompatibles | Claves disponibles sin atribuirles la activación |

El subtítulo de la ventana es **DEPARTAMENTO DE AUDITORÍA**. Cuando hay coincidencia no ambigua con OEM, se omite la línea `CLAVE INSTALADA`; se conservan la clave OEM y su descripción disponible. Si Registro y OEM son iguales, se muestra una sola clave con ambos orígenes.

En los demás casos, la línea `CLAVE INSTALADA` indica **Coincide (5)**, **Sin coincidencia (5)** o **ambigua**. No representa una comprobación de la clave completa. La app obtiene ese dato directamente de `SoftwareLicensingProduct.PartialProductKey`, sin ejecutar ni analizar la salida traducida de `slmgr`.

Si la clave genérica completa del Registro coincide en sus últimos cinco caracteres con la instalada y no existe ambigüedad, se resume en `CLAVE INSTALADA: GENÉRICA DE INSTALACIÓN` o `GENÉRICA KMS`, sin repetir la línea del Registro. En ese caso se omite el canal de Windows para no confundir RETAIL con una licencia individual comprada. El estado de activación se mantiene sin cambios.

En los demás casos, las claves genéricas conocidas del Registro se sustituyen por `GENÉRICA · INSTALACIÓN` o `GENÉRICA · KMS`: no se imprimen sus caracteres. Su detección exige comparar la **clave completa** con `auditoria/generic_keys.py`; compartir los últimos cinco caracteres no basta. El catálogo inicial incluye las predeterminadas Home/Pro y GVLK de clientes Windows 10/11 y LTSC/LTSB. Una clave ausente del catálogo no se declara individual, válida ni no genérica. [Catálogo de GVLK de Microsoft](https://learn.microsoft.com/windows-server/get-started/kms-client-activation-keys).


### Etiqueta manual de la clave del Registro

Cuando **la clave instalada coincide parcialmente con Registro, Registro y OEM son distintas y no hay ambigüedad**, pasa el ratón sobre la línea **CLAVE REGISTRO**. Se mostrará un selector editable:

1. Elige un tipo de la lista, o escribe una designación libre y pulsa **Enter**.
2. La línea cambia, por ejemplo, a `CLAVE CMAR: XXXXX…`.
3. El selector desaparece al confirmar, dejando la pantalla lista para la foto.
4. Para volver al texto original, pasa el ratón de nuevo y elige **REGISTRO (restablecer)**.
5. **Esc** cancela la edición; fuera del selector, Esc sigue cerrando la aplicación.

La lista incluye OEM y variantes, Retail/FPP/ESD, MAR/CMAR/Citizenship, MAK, KMS cliente/GVLK, KMS host/CSVLK, ADBA, licencia digital, suscripciones Enterprise y Education, evaluación, Visual Studio/MSDN y Azure Dev Tools for Teaching. Están agrupadas porque algunas son canales y otras programas de adquisición o métodos de activación. Puedes escribir otro texto de hasta 60 caracteres.

**La etiqueta es una anotación manual del auditor:** no modifica la clave, la activación, el canal detectado ni los datos originales. Sólo dura durante esa ejecución; no se guarda para otro PC. No se ofrece para claves genéricas, para la OEM, para claves iguales, sin OEM disponible ni cuando la comparación es ambigua. El texto sigue ajustándose al espacio para la foto.

Referencias del catálogo: [canales y activación por volumen](https://learn.microsoft.com/windows/deployment/volume-activation/plan-for-volume-activation-client), [Microsoft MAR](https://devicepartner.microsoft.com/en-us/communications/comm-resource-center-microsoft-authorized-refurbisher), [CMAR, denominación del proveedor Infotheek](https://infotheek.com/en/microsoft-cmar-licences/), [suscripciones Windows](https://learn.microsoft.com/windows/deployment/windows-subscription-activation) y [claves de suscripciones Visual Studio](https://learn.microsoft.com/visualstudio/subscriptions/find-keys).

### Puertos · sólo tomas comprobadas

La tarjeta empieza vacía. **Probar puertos** abre la lista y registra nuevas inserciones con identidad de conector estable, tal como se describe al comienzo de este documento. No se cargan cantidades desde firmware ni perfiles y los checks no son cantidades o estados editables: representan las tomas comprobadas durante esta sesión. El formulario mantiene los botones ✓ / ✕ para la valoración del técnico.

**Conexión a internet**, a la derecha del recuadro de puertos, lanza un ping a **8.8.8.8** al pulsarlo. El botón brilla en rojo al pasar el ratón. Tras recibir respuesta aparece un check verde junto al texto y el icono se ilumina en verde; queda en naranja si no responde o falla la consulta. La operación es asíncrona y puede repetirse. El indicador se conserva en modo foto. Comprueba conectividad ICMP con esa dirección; no comprueba DNS ni navegación web y un bloqueo de ICMP puede impedir la respuesta aunque exista acceso a Internet.

El botón con el símbolo de apagado está a la derecha del SN inferior. Tiene relieve, textura y un halo rojo al pasar el ratón. Pide confirmación antes de solicitar el apagado de Windows y no fuerza el cierre de aplicaciones. Se oculta en modo foto.

La tarjeta envuelve las tomas comprobadas en varias líneas y ajusta su letra para la foto. No acredita que se hayan localizado todos los conectores físicos. La detección real requiere validación en Windows.

Referencias: [conectores WMI](https://learn.microsoft.com/windows/win32/cimwin32prov/win32-portconnector), [propiedades de conectores USB](https://learn.microsoft.com/windows-hardware/drivers/ddi/usbioctl/ns-usbioctl-_usb_port_connector_properties), [capacidades del puerto USB](https://learn.microsoft.com/windows-hardware/drivers/ddi/usbioctl/ns-usbioctl-_usb_port_properties) y [NetAdapter](https://learn.microsoft.com/windows/win32/fwp/wmi/netadaptercimprov/msft-netadapter).

Las consultas se ejecutan directamente mediante COM/WMI, en hilos independientes, **sin lanzar PowerShell**. Una consulta lenta no bloquea la interfaz. Hay un límite visual de 25 segundos; un proveedor bloqueado no impide cerrar la aplicación. La lectura corresponde a una instantánea: vuelve a abrir la app para reflejar cambios de hardware o cargador.

La distribución de tarjetas cambia automáticamente para obtener el mayor tamaño de letra que permita mostrar todas las líneas sin partirlas. RAM y discos aprovechan el ancho completo. La batería y pantalla se colocan junto al equipo cuando hay espacio, y la licencia puede ocupar una tarjeta de ancho completo. Con más dispositivos o números de serie largos, la letra se reduce.

El **SN aparece centrado arriba y abajo**, en negrita y con tamaño independiente del resto del texto. Las etiquetas son discretas y los valores destacan; RAM y discos mantienen una línea por dispositivo con columnas alineadas y separadores. La carga y la salud de batería comparten una línea. El modo foto conserva todos los datos, el SN, la fecha y el aviso de demostración, y oculta los botones, atajos y cursor.

Debajo de la pantalla se muestra una línea por webcam detectada: nombre y estado de dispositivo comunicado por Windows (detectada, deshabilitada o error). No abre la cámara ni certifica que capte imagen. Si no se detecta ninguna, se oculta; si falla la consulta, se indica que no está disponible. Las webcams externas también pueden aparecer en sobremesas.

Sin aportar certificados ni cuentas, el compilador genera y añade una **firma Authenticode local autofirmada** al EXE principal antes de empaquetarlo. Reutiliza el certificado del usuario de Windows que compila, sin publicar la clave privada ni añadir confianza en los PCs auditados. Esta firma genérica no equivale a una firma comercial reconocida ni garantiza evitar SmartScreen. Consulta [Engine/README.md](Engine/README.md) para identidad, caducidad y verificación.

## Capturas al activar modo foto

Al entrar en **Modo foto** (botón o F8) se ocultan los controles de edición, conservando las pruebas de abajo a la izquierda, y después se guarda automáticamente una imagen PNG de la ventana de auditoría. En pantalla completa corresponde a la pantalla de la aplicación; no captura otras ventanas ni monitores.

La carpeta **`snapshoot`** se crea sólo si no existe, **junto al EXE real**, no en el temporal de PyInstaller. Ejecutando el código Python, queda junto a `main.py`. Ejemplo: `E:\SegundaAuditoria.exe` guarda en `E:\snapshoot\SN_2026-12-01_23-20-45_123.png`. La fecha y hora son las de la foto, con milisegundos; si ya existe un nombre, añade un sufijo sin sobrescribir. Los caracteres del SN incompatibles con Windows se sustituyen por `_`.

Cada nueva entrada en modo foto guarda otra imagen. Salir del modo no guarda, y cancelar inmediatamente la entrada evita la captura pendiente. Un fallo de escritura se avisa; no se guarda en una ubicación alternativa. La carpeta queda excluida de Git. PowerShell aplica el mismo comportamiento junto a `Scripts/sn.ps1`; hay que copiar su carpeta completa, incluido `capturas.ps1`.

## Recuperación OEM y diagnósticos

La clave OEM se consulta de forma independiente de su descripción. Si esa consulta falla, se reintenta con la clase de licencias completa. Si la clave sigue vacía, es inválida o no puede leerse, se intenta la tabla ACPI **MSDM** mediante `GetSystemFirmwareTable`, sin modificar el firmware. Se validan cabecera, tamaño, checksum, tipo y formato de datos antes de usarla; no se buscan claves por coincidencias arbitrarias en memoria.

La pantalla distingue **NO RECUPERADA**, **NO RECUPERADA · ERROR DE LECTURA** y **NO RECUPERADA · DATOS NO VÁLIDOS**. Un dato vacío no se presenta como prueba de inexistencia física. Recuperar una clave tampoco valida por separado su activación ni demuestra el origen de la activación instalada. No se usa la del Registro como sustituto de la OEM.

Para revisar incidencias, conserva los logs:

| Versión | Log junto a la aplicación |
| --- | --- |
| Python / EXE | `snapshoot/SN_fecha_hora_sesion.log` |
| PowerShell | `snapshoot/SN_fecha_hora_sesion.log` |

Registran sesión, fecha, proceso/hilo cuando corresponde, versión de entorno, etapa, consulta/proveedor, error/HRESULT o código Win32 cuando está disponible, estado vacío/error/tabla inválida, método de recuperación y tiempos agotados. También registran fallos de captura, ping y apagado. **No se vuelcan claves completas ni el contenido binario de MSDM**; se ocultan claves en mensajes y excepciones. El filtro no sustituye una revisión de datos personales antes de compartir el log.

Si la ubicación principal no permite escribir, se usa `%TEMP%\SegundaAuditoria\snapshoot` y se deja constancia del cambio. Si tampoco es posible allí, aparece un aviso. Cada sesión conserva su propio archivo sin rotación; los logs quedan excluidos de Git. Los escritores de ambas versiones y sus auxiliares coordinan el acceso mediante un mutex Windows.

Validados 176 tests de Python y 71 comprobaciones PowerShell con datos de firmware y errores simulados. La lectura nativa real de MSDM y las políticas del firmware deben comprobarse en Windows; una tabla no expuesta no prueba por sí sola que nunca existiera una clave en la placa.

## Estructura

| Ruta | Contenido |
| --- | --- |
| `main.py` | Entrada de la aplicación |
| `auditoria/` | Interfaz PySide6, reglas y detección Windows |
| `Engine/` | Preparación del entorno y compilación del EXE |
| `Scripts/sn.cmd`, `Scripts/sn.ps1` | Versión PowerShell actual con interfaz WinForms |
| `tests/` | Pruebas de comparación de licencias, formatos, errores y ajuste visual |

La versión PowerShell se sigue ejecutando desde `Scripts/sn.cmd`, con `sn.ps1` en esa misma carpeta.

## Validación y límites

Las claves del Registro (`BackupProductKeyDefault`) pueden ser genéricas o anteriores. El canal y la activación pertenecen a la **licencia instalada** y no validan por separado la clave OEM o la del Registro. No se instala ni se modifica ninguna clave. Un valor desconocido no se sustituye por un PASS.

Una coincidencia de cinco caracteres no prueba que la clave almacenada haya originado la activación. Windows puede mostrar una clave genérica aunque la activación use una licencia digital o la OEM.

**Salud estimada** = capacidad máxima de carga actual ÷ capacidad de diseño × 100. No usa el porcentaje de carga ni la capacidad restante. Sólo aparece si se detecta batería; si faltan capacidades fiables se muestra `N/D`. Se intenta obtener incluso si no está disponible la telemetría de carga/descarga.

Los datos dependen de Windows y del firmware. No se deduce SSD/HDD sólo a partir de SCSI o de un tamaño. Las capacidades absolutas de batería se presentan en Wh con hasta tres decimales (1 Wh = 1000 mWh); no se inventan unidades absolutas para valores relativos. Los mA se estiman a partir de potencia y voltaje. En equipos con varias baterías, los detalles de telemetría se mantienen separados si no existe una identidad inequívoca.

Los errores de aplicación se registran por sesión y SN en `snapshoot/SN_fecha_hora_sesion.log`, junto al EXE (o en la carpeta temporal si no se puede escribir allí). No se vuelcan claves ni inventarios en los registros. La UI y los formatos se prueban con datos ficticios; la detección real, velocidad y compilación deben validarse en Windows. No se ha generado ni probado un EXE Windows desde Linux.

### Pruebas de desarrollo

```bat
Engine\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Prueba visual sin hardware real:

```bat
Engine\.venv\Scripts\python.exe main.py --demo --portatil
```

PySide6-Essentials usa módulos de Qt distribuidos bajo LGPL/GPL/comercial: conserva las bibliotecas y avisos de licencia incluidos al distribuir el paquete.

### Almacenamiento USB excluido

Ambas versiones omiten los pendrives y HDD/SSD conectados por USB en ALMACENAMIENTO, incluido el USB de auditoría. Se comprueba InterfaceType, identificador PNP USB y BusType de los proveedores de almacenamiento, también para unidades UASP que Windows presenta como SCSI. No se filtra por el nombre comercial ni por capacidad; las conexiones desconocidas se conservan. Los discos restantes se renumeran desde DISCO 1. Esto no elimina los conectores USB de la lista de puertos y no cambia la ubicación de las capturas.

### Límite de salud de batería

La salud estimada presentada nunca supera el **100 %** en ninguna versión. Si máxima/diseño da un resultado superior, se muestra 100 % y el log registra el porcentaje calculado y las capacidades que lo originaron. Las capacidades originales se mantienen sin modificar; los valores no disponibles siguen como N/D.

## Fuentes de vídeo y perfiles conservados

CCD, SMBIOS y los perfiles se conservan para diagnóstico y lectura de informes anteriores. Ya no proponen ni cargan cantidades en la pantalla principal. En la prueba por inserciones, una conexión de vídeo necesita identidad de conector publicada por el controlador; no se usa el ID del monitor como toma física. Las rutas DP ambiguas respecto a USB-C quedan sin contabilizar. No se añaden puertos desde especificaciones de un modelo.

## Pruebas manuales de salida

Los botones **Pantalla, Audio, Teclado y Webcam** están abajo a la izquierda; **Wi-Fi y Bluetooth**, abajo a la derecha. Todos se ocultan en modo foto. Se abre una prueba cada vez en un proceso independiente, de modo que un controlador lento no bloquee el dibujo ni la recogida de datos de auditoría. Cierra la prueba actual antes de abrir otra.

| Botón | Funcionamiento |
| --- | --- |
| Pantalla | Icono de monitor con parpadeo rojo. Comienza en negro, cubriendo el monitor desde el que se pulsa. Cada pulsación cambia entre blanco, rojo, verde, azul y negro, con transición de 500 ms. Mantener una tecla no avanza repetidamente. Esc cierra la prueba y vuelve a la auditoría. |
| Audio | Voz «canal derecho» sólo en el canal derecho y «canal izquierdo» sólo en el izquierdo. Permite repetir y abrir la selección de salida de Windows. Utiliza la salida predeterminada; desactiva Audio mono para valorar estéreo. La voz española se utiliza si está instalada, con aviso en log si se usa otra voz. |
| Teclado | Teclado virtual: amarillo mientras se pulsa, verde tras observar la tecla. Cuadro de escritura para comprobar caracteres y distribución. Sólo observa teclas mientras la ventana tiene el foco. No guarda el texto. Las teclas Fn o combinaciones reservadas al firmware/sistema pueden no llegar a la aplicación. |
| Webcam | Ventana pequeña en directo con selector de cámaras DirectShow. Cerrar o cambiar de cámara libera la anterior. Incluye acceso a permisos de cámara. No graba vídeo ni guarda fotogramas. Una cámara ocupada, sin permisos o incompatible muestra una incidencia y deja diagnóstico. |
| Wi-Fi | Consulta adaptador, enlace y redes mediante Windows. «Conectar a una red» abre la configuración Wi-Fi de Windows para elegir red e introducir credenciales. Actualizar vuelve a consultar. Algunas versiones de Windows requieren permisos de ubicación para mostrar redes. |
| Bluetooth | Consulta dispositivos/adaptadores publicados, estado y código de error. «Buscar / emparejar» abre la configuración Bluetooth de Windows; la búsqueda, selección y emparejamiento se completan allí. Actualizar consulta el nuevo estado. |

Detectar un dispositivo o terminar una reproducción **no marca PASS**: el técnico debe comprobar el resultado físico. Los checks de conectores conservan su comportamiento manual. La prueba de colores facilita inspeccionar píxeles, pero no los detecta automáticamente.

Las dos versiones comparten `Scripts/pruebas_hardware.ps1` y `Scripts/hardware_tests.cs`, con WinForms, DirectShow y la síntesis de voz de Windows. El EXE incluye estos auxiliares: no necesita Python en el PC auditado. Se requiere **Windows PowerShell 5.1**, .NET Framework y los controladores/permisos de Windows. Si una política corporativa impide ejecutar auxiliares o compilar C#, la prueba lo notificará y conservará el diagnóstico; no se modifica esa política.

### Incidencias en snapshoot

Cada sesión crea **`snapshoot/SN_fecha_hora_sesion.log`** junto al EXE/main.py o junto a sn.ps1. Si aún no se conoce el SN, comienza como `SN_NO_DISPONIBLE_…`; al recibirlo se cambia el nombre conservando las incidencias iniciales. Los trabajadores y pruebas comparten el mismo log; no se renombra mientras una prueba externa lo esté utilizando. Las sesiones no se sobrescriben ni rotan.

Se registran fallos de lectura, tiempos agotados, códigos de error disponibles y aperturas/cierres de pruebas. Se ocultan las claves Windows completas; no se registran el texto del teclado, imágenes, SSID ni dispositivos cercanos. Si la ubicación del USB no permite escribir, se intenta `%TEMP%/SegundaAuditoria/snapshoot`; el log indica la ubicación alternativa. Los archivos permanecen fuera de Git.

### Detección LAN reforzada

Se cruzan **MSFT_NetAdapter, Win32_NetworkAdapter y dispositivos PnP**. No se exige cable conectado, adaptador habilitado ni `ConnectorPresent=True`. Se reconoce también la clase PCI Ethernet cuando falta un controlador. Las identidades PnP/GUID se deduplican entre fuentes; se excluyen Wi-Fi, virtuales y adaptadores de bases USB. Cada descarte registra fuente, identificador y motivo.

Una interfaz Ethernet detectada sin forma de conector publicada sigue siendo una propuesta de tipo desconocido; no se supone RJ45 frente a fibra u otra toma. Para HDMI/VGA se conservan CCD/SMBIOS/WMI y los perfiles revisados por modelo/SKU. No se inventan salidas que Windows no publique: Configurar sigue disponible para esos modelos.

### Validación de estas pruebas

Se han ejecutado **176 pruebas Python y 71 comprobaciones PowerShell** en Linux. El auxiliar C# se ha compilado contra las referencias de .NET Framework 4.8 y se ha comprobado con muestras PCM que el canal opuesto contiene ceros. No se ha ejecutado la interfaz WinForms ni los controladores reales desde Linux.

En Windows puede ejecutarse `powershell -NoProfile -File Engine/probar_hardware.ps1` para validar la compilación del auxiliar y sus muestras estéreo sin abrir cámaras ni reproducir sonido. Después prueba los seis botones en un equipo de auditoría, incluidos cierre de webcam, Esc en colores y cambio de salida de audio. Para incorporar estos cambios al EXE, vuelve a ejecutar `Engine/compilar.cmd` y copia el paquete completo generado al USB.

## Inventario de dispositivos

El botón **Dispositivos**, con icono de lista, está centrado debajo del SN inferior en Python/EXE y PowerShell. Se oculta en modo foto. Abre una lista desplazable con **desplegable de categorías**, buscador, recuento y botón Actualizar. Haz doble clic en una fila para consultar sus detalles completos.

Incluye los dispositivos PnP presentes que Windows publique: pantallas, ratón, teclado, HID, gráficas, red, audio, cámaras, USB, controladores e integrados de placa, entre otros. Añade componentes que no siempre aparecen individualmente en PnP: módulos RAM, procesador, placa base y BIOS/UEFI. Se muestra nombre, fabricante, estado informado e identificador/ubicación. El inventario incluye también dispositivos lógicos, por lo que su número de filas no equivale al número de piezas físicas.

SetupAPI enumera los dispositivos presentes; WMI aporta sus detalles. Los dispositivos históricos de WMI no se incluyen si no están en el conjunto presente. Un dispositivo presente sin detalles/controlador conserva una fila con su identificador. Los errores parciales se indican en la ventana y se registran en el log del SN en `snapshoot`, incluidos los códigos de incidencias de dispositivos presentes. No se modifican controladores ni dispositivos.

La lectura se ejecuta en segundo plano sólo al pulsar el botón o Actualizar. Al conectar/desconectar hardware, pulsa Actualizar para renovar la instantánea. El inventario incluye almacenamiento USB conectado; la sección principal ALMACENAMIENTO continúa excluyéndolo para la foto de salida. Detectar hardware no certifica que funcione ni permite enumerar componentes pasivos o conectores que Windows/firmware no publiquen.

Validación: 176 pruebas Python y 71 comprobaciones PowerShell, compilación del auxiliar en C# 5 contra .NET Framework 4.8 y pruebas puras de unión por ID, exclusión de históricos, conservación de filas sin detalles, estados y filtros. `Engine/probar_hardware.ps1` incluye esas pruebas para Windows. La ventana nativa y la enumeración real de hardware siguen pendientes de validación en Windows. Recompila el EXE con `Engine/compilar.cmd`; para PowerShell copia Scripts completo.

## Micrófono, SMART y Auditoría avanzada

Cambios disponibles en Python/EXE y PowerShell. **Micrófono** y **Auditoría avanzada** están abajo a la izquierda, junto al SN inferior. Desaparecen en modo foto. El botón Dispositivos permanece centrado debajo del SN.

### Grabación temporal de micrófono

Abre Micrófono, pulsa **Grabar**, habla y pulsa **Detener / Reproducir**. La grabación se limita a **15 segundos**, puede repetirse y se descarta al volver a grabar o cerrar la ventana. Se usa MCI waveaudio con la entrada/salida predeterminada de Windows; los botones de entrada y privacidad permiten cambiar de micrófono y revisar permisos. No se guarda WAV en el USB ni audio en el log. El controlador de Windows administra la captura temporal; no se ejecuta una grabación sin pulsar Grabar.

Los fallos de apertura, grabación, reproducción o cierre quedan en el log. Escuchar la voz requiere valoración del técnico: no se asigna PASS por completar una grabación.

### SMART por disco

Bajo cada DISCO se añade una línea **DISCO n SMART** con los datos que publique el controlador:

- Predicción de fallo (`MSStorageDriver_FailurePredictStatus`), asociada por identificador PNP.
- Estado del proveedor de almacenamiento, separado de la predicción SMART.
- Desgaste consumido, temperatura, horas y errores no corregidos de lectura/escritura (`MSFT_StorageReliabilityCounter`), asociados al disco físico por DeviceId e identidad del disco.

**N/D significa no disponible**, también en NVMe/RAID/controladores que no expongan esos datos o cuando falten permisos. No equivale a sano. Desgaste es desgaste consumido, no salud restante. Un estado correcto del proveedor no se presenta como lectura SMART satisfactoria. Una alerta o errores no corregidos se resaltan y registran; los contadores pueden reflejar incidencias históricas.

Se muestra primero la identificación del disco. Si SMART tarda demasiado, se conserva esa información y se indica el tiempo agotado. Los USB continúan excluidos de ALMACENAMIENTO. La consulta del panel avanzado permite pedir los contadores disponibles a las herramientas de almacenamiento de Windows; tampoco instala herramientas ni modifica atributos SMART.

### Opciones del panel avanzado

| Área | Herramientas y alcance |
| --- | --- |
| SSD/HDD | Consulta SMART/fiabilidad y prueba de escritura/lectura de **64 MiB** en una carpeta elegida por el técnico. Usa un archivo con nombre único y lo elimina. No escribe en disco físico ni sobrescribe archivos existentes. |
| RAM | Muestra de **32 MiB**, cuatro patrones y cancelación. Acceso a Diagnóstico de memoria de Windows; su ventana permite elegir cuándo reiniciar. No se fuerza un reinicio. |
| CPU/refrigeración | Carga de **30 segundos**, máximo cuatro hilos y aproximadamente medio tiempo activo por hilo; cancelable. Consulta aparte de temperaturas ACPI disponibles; no se supone que sean CPU/GPU ni se inventan RPM. No hay regulación térmica propia: observar ventilador y cancelar ante anomalías. |
| GPU | Patrón visual GDI animado de hasta 60 s, DxDiag y carga **WinSAT D3D de 5 s** si ese componente está disponible y es compatible. El patrón GDI no es estrés 3D; WinSAT no certifica estabilidad prolongada y puede requerir permisos/controladores. |
| Micrófono | Grabación y reproducción temporal con valoración humana. |
| Ratón/touchpad | Superficie de trazado, contadores de clic izquierdo/derecho/central y rueda; acceso a gestos de Windows. |
| Táctil/lápiz | Cuadrícula, marcas e identificadores táctiles recibidos por WM_TOUCH. El lápiz se revisa visualmente mediante las entradas que publique el controlador. |
| Puertos | Inventario, pantallas y sonido para acompañar la prueba física de cada toma con cables y periféricos. Confirmación manual, no recuento automático de tomas funcionales. |
| Batería/cargador | Consulta de alimentación, carga y opciones de energía. Desconectar/conectar y comprobar autonomía son acciones manuales. |
| Wi-Fi/Bluetooth | Abre los comprobadores existentes y los paneles de conexión/emparejamiento de Windows. La transmisión real se comprueba usando una red/periférico. |
| Fn, brillo, tapa y suspensión | Teclado, configuración de pantalla y opciones de energía; revisión manual. No se cambia la política de tapa ni se fuerza suspensión. |
| Seguridad/gestión | TPM, Secure Boot, `dsregcmd /status` y señales locales de inscripción. Sin inscripción, desvinculación ni consultas de Autopilot en nube. **No certifica ausencia de MDM/Autopilot**. El informe detallado se muestra en pantalla, no se vuelca al log. |
| Inspección física | Guía para carcasa, bisagras, tornillos, conectores, pantalla, ruidos y batería hinchada, con valoración manual. |

Cada área comienza en **PENDIENTE**. Selecciona **OK (manual), INCIDENCIA o NO APLICA**, añade una observación opcional y pulsa **Registrar valoración** para escribirla en el log del SN. Terminar una consulta o detectar un dispositivo no cambia por sí solo el resultado. Las valoraciones del panel se conservan mientras permanece abierto; al cerrarlo, quedan en el log de esa sesión.

No se guarda el texto del teclado ni el audio. Los logs conservan solicitudes, cancelaciones, errores y valoraciones manuales, con ocultación de claves Windows. Para pruebas de archivo/CPU/RAM se admite cancelación. Una consulta de Windows ya iniciada puede tardar hasta su límite en terminar; cerrar el panel espera la limpieza. Un cierre forzado o fallo eléctrico puede dejar un archivo `audit-test-*.tmp` en la carpeta elegida: puede eliminarse después de cerrar la prueba. WinSAT, DxDiag y el diagnóstico de memoria pueden generar sus propios informes de Windows.

### Verificación

**185 pruebas Python y 75 comprobaciones PowerShell** superadas en Linux. Ambos archivos C# compilan juntos en C# 5 contra .NET Framework 4.8. Se han ejecutado las reglas puras de canales de audio/inventario y las pruebas acotadas de memoria, archivo, cancelación y limpieza de `Engine/probar_hardware.ps1` mediante la DLL de validación. No se han ejecutado micrófono, WinForms, sensores, WinSAT ni detección real en Windows desde Linux.

Para usarlo, vuelve a compilar con `Engine/compilar.cmd` y copia el paquete completo al USB. La compilación incluye `advanced_tests.cs` además del auxiliar existente. En PowerShell copia **Scripts completo**, incluidos `smart.ps1` y `advanced_tests.cs`.

## Distribución de Auditoría avanzada

El panel se abre maximizado y comienza con **Resumen del equipo**: tarjetas de equipo, Windows/licencias, RAM, discos/SMART, batería, pantalla, webcam y puertos/conexión según los datos disponibles. La cabecera mantiene el SN, marca/modelo y el contador de valoraciones e incidencias.

El menú lateral contiene **18 áreas**. Cada una separa datos del componente, botones de pruebas, instrucciones y resultados. Se incluyen accesos específicos a Equipo/Windows, Pantalla, Webcam y Teclado/audio, además de las 14 áreas anteriores. Las tarjetas llevan a las pruebas relacionadas. El audio por canales conserva las frases de voz en cada lado, con síntesis bajo demanda. CPU y GPU permiten consultar su identificación.

Los datos se toman de la pantalla principal **al abrir** el panel: se conservan las etiquetas manuales de licencia, los checks marcados/desmarcados y el estado del ping. No se repiten consultas de hardware para construir ese resumen. Se indica la hora de la instantánea; para incorporar datos recibidos después en la principal, cierra y vuelve a abrir Auditoría avanzada. Las áreas sin datos publicados lo indican; no se suponen ausentes ni aprobadas.

El resumen se transmite al auxiliar por entrada estándar en memoria, limitado a 2 MiB; no se escribe un JSON temporal ni se incluyen claves en los argumentos del proceso o en el log. El compilador incluye `audit_context.cs`. Copia Scripts completo para PowerShell o recompila el EXE.

Las salidas de las pruebas, observaciones y valoraciones se conservan al cambiar de sección mientras el panel permanece abierto. Los resultados que terminan en segundo plano se guardan en su área original. Los checks existentes no se convierten en resultados OK automáticos. Las valoraciones registradas siguen quedando en el log del SN.

Validación: **189 pruebas Python y 79 comprobaciones PowerShell**; los tres archivos C# compilan juntos en C# 5 contra .NET Framework 4.8. Se han verificado el contexto, Unicode, SN, etiquetas y estados manuales, correspondencia de las 18 áreas y las pruebas puras anteriores. La distribución WinForms y sus controles reales siguen pendientes de prueba visual en Windows; no se afirma haber renderizado esa ventana desde Linux.

## Un componente, su información y su prueba

Auditoría avanzada organiza **21 fichas**: almacenamiento, RAM, procesador, gráfica, teclado, ratón, touchpad, pantalla, táctil/lápiz, webcam, micrófono, audio/altavoces, batería, cargador, Wi-Fi, Bluetooth, puertos, placa/BIOS, Windows/licencia, seguridad y carcasa/bisagras. Cada ficha reúne la información publicada y sus pruebas automáticas o manuales. Se mantienen independientes las valoraciones de teclado/audio, ratón/touchpad y batería/cargador.

La identificación se amplía al abrir cada ficha en segundo plano: propiedades WMI, fabricante, nombre/modelo, identificadores, controlador y SN cuando se publique. Pantalla incluye EDID (`WmiMonitorID`) y número de serie si el monitor lo proporciona. **DeviceID/PNP no se convierten en SN**. Windows puede publicar apuntadores genéricos, controladores compartidos de audio o ningún dato del cargador: se indica esa limitación y se confirma con la prueba física. Los datos se almacenan en memoria mientras el panel permanece abierto y pueden actualizarse con el botón correspondiente.

### Informe completo junto a la foto

Al entrar en **Modo foto**, después de guardar la PNG, se solicita un informe de inventario en segundo plano (excepto DEMO). Queda junto a la aplicación, en `snapshoot`, como **`SN_yyyy-MM-dd_HH-mm-ss_fff.log`**, usando la fecha/hora de creación del informe. No sobrescribe archivos. Si ya hay un informe generándose, no se inicia otro simultáneo para la misma ventana.

Incluye el resumen visible, propiedades publicadas de los 21 componentes, SMART/fiabilidad disponible, dispositivos PnP, inventario de dispositivos presentes y controladores. Los datos históricos de la consulta PnP completa se identifican como tales, separados del inventario presente. El informe incluye también almacenamiento USB conectado; la fotografía principal mantiene la exclusión de USB. No ejecuta pruebas de carga, grabaciones ni cambios en el sistema.

El archivo indica EN CURSO y termina con **FIN DEL INFORME** al completar la lectura. Los proveedores fallidos se anotan como ERROR/N/D; un informe finalizado puede contener fuentes no disponibles y no certifica que los componentes funcionen. Puede tardar más que la captura si hay controladores lentos. La pantalla avisa durante su creación y el cierre normal espera a que termine. Un cierre forzado o apagón puede dejarlo incompleto.

Este informe de inventario **es distinto del log de incidencias**, que se mantiene. Contiene datos completos y las licencias que muestra la aplicación; no debe compartirse sin revisar su contenido. No contiene audio ni texto de la prueba de teclado. Los `.log` siguen excluidos de Git. Si todavía no hay SN, se intenta leer BIOS; si tampoco se puede, se usa `SN_NO_DISPONIBLE`.

Validación: **192 pruebas Python y 79 comprobaciones PowerShell**; compilan los cuatro C# contra .NET Framework 4.8. Se comprueba la solicitud del informe al guardar foto, la espera al cierre, el catálogo por componente y el nombre del archivo. La enumeración completa, informe real y GUI necesitan validación en Windows. Recompila el EXE con `Engine/compilar.cmd` o copia Scripts completo, incluido `component_info.cs`.

### Corrección de pantalla negra en la prueba de colores

La prueba compartida por ambas versiones procesa las pulsaciones mediante un filtro local del bucle de mensajes, mientras su ventana está activa, en lugar de depender de KeyDown en un formulario sin controles. Se refuerza el foco al abrir. Una pulsación mantenida no repite colores: se usa el indicador de repetición de Windows, sin depender de recibir KeyUp.

La pantalla inicial negra muestra instrucciones. **Una tecla o clic izquierdo** avanza blanco → rojo → verde → azul → negro, con transición de 500 ms. **Esc o clic derecho** vuelve a la auditoría. Después de avanzar, los colores quedan limpios, sin texto. El dibujo rellena explícitamente la pantalla y el log registra cada cambio solicitado/aplicado. Al cerrar se retiran el filtro y el temporizador y se restaura el cursor.

Compilación verificada contra .NET Framework 4.8 y pruebas puras de secuencia/transición. La recepción física de teclado y el dibujo nativo requieren comprobarse en Windows. Recompila el EXE o copia el auxiliar actualizado de Scripts para aplicar la corrección.

### Protección contra recuadros recortados

Auditoría avanzada deja de repartir la altura de sus cuatro recuadros mediante porcentajes. Cada apartado conserva un área mínima de lectura, las instrucciones reservan altura según su texto y los botones se distribuyen en filas completas. Cuando no caben todos los apartados, se desplaza el área central con su barra vertical; el contenido no se comprime hasta quedar oculto.

Cada recuadro tiene **Ampliar** para leerlo completo en una ventana independiente. En Pruebas, Ampliar muestra todos sus botones y ejecuta la acción elegida al volver. Las fichas del resumen también se pueden ampliar. La cabecera, los títulos y los controles se miden con sus fuentes reales; los nombres largos del menú y mensajes ofrecen texto completo al pasar el ratón.

En ventanas pequeñas, la cabecera usa una distribución compacta y la valoración puede aparecer como **Valorar / observación…**, que abre el editor completo sin perder la nota ni el resultado. Una comprobación en ejecución detecta cuerpos de recuadros o controles demasiado pequeños, amplía el espacio o activa el editor compacto y anota la intervención en el log. La pantalla principal para fotografías mantiene su distribución.

Se ha comprobado la compilación C# 5/.NET Framework 4.8 y el cálculo de alturas mínimas y filas. `Engine/probar_interfaz_avanzada.ps1` añade una comprobación nativa para Windows: recorre las 21 fichas con datos simulados a varios tamaños (desde 640×384 hasta 1920×1080), comprueba cuerpos, botones y valoración y guarda capturas en `Engine/build/layout-checks`. Se ejecuta con `powershell -STA -NoProfile -File Engine/probar_interfaz_avanzada.ps1`; no consulta hardware ni ejecuta pruebas de dispositivos. Esta comprobación gráfica no se ha ejecutado desde Linux.

La corrección se comparte entre Python/EXE y PowerShell: recompila el EXE o copia Scripts actualizado.

### Firma autofirmada: UnknownError de raíz no confiable

Se ha corregido el fallo posterior a PyInstaller cuando Windows clasifica la raíz local no confiable como UnknownError. Se comprueba el código nativo 0x800B0109, la identidad y la cadena antes de permitir el ZIP; el resto de errores siguen bloqueando la compilación. Actualiza Engine completo, conserva Engine/signing y vuelve a compilar. Consulta Engine/README.md para los detalles y la prueba Windows.


### Pruebas individuales y valoración

Python y PowerShell incluyen el botón Touchpad en la pantalla principal. En las pruebas de pantalla, audio, teclado, webcam, touchpad, micrófono, Wi-Fi y Bluetooth, los botones superiores derechos **✓ OK** y **✕ F** registran la valoración del técnico y cierran la prueba. El resultado aparece coloreado junto al botón de la pantalla principal durante la sesión y se registra en el log del equipo en `snapshoot`. Cerrar sin valorar mantiene el resultado anterior (o pendiente). No se asigna un aprobado automáticamente. La prueba del touchpad recibe eventos de puntero de Windows: para valorar el touchpad, utiliza ese dispositivo y no un ratón externo.

La auditoría avanzada y el informe completo incluyen las MAC de adaptadores Wi-Fi y Ethernet/LAN por separado, con nombre e identificador. Se distingue dirección actual de permanente cuando el controlador publica ambas. Un adaptador Ethernet no demuestra por sí solo la existencia de un conector físico RJ45.

### Auditoría avanzada resumida y prueba de conectores

Las 21 fichas muestran características esenciales, modelos, SN publicados, MAC actuales/permanentes de red cuando están disponibles y datos relevantes de salida. Batería y cargador comparten ficha y valoración. **Ver detalles** conserva las propiedades completas; el informe del equipo sigue incluyendo el inventario extenso. En Tarjeta gráfica, Pruebas disponibles contiene exclusivamente **Patrón visual**.

RAM, CPU y placa muestran **✓ Funcionamiento básico confirmado** por estar ejecutándose la aplicación, separado de un aprobado de diagnóstico. El almacenamiento identifica el disco físico que contiene Windows mediante su partición; no se atribuye esa comprobación al pendrive desde el que se abre la aplicación. La ficha de almacenamiento recoge los datos recibidos de la pantalla principal al abrir el panel, con su fecha de lectura. La salud porcentual se deriva de desgaste publicado (`100 − Wear`, limitado a 0–100), como vida útil restante estimada. Sin desgaste, una comprobación de proveedor/SMART sin alertas se muestra **Salud: OK ✓**. La falta de diagnóstico se conserva como **Sin comprobar**, nunca como un 100 % ni como aprobado.

**Puertos / conectores → Probar puertos** utiliza el mismo descubrimiento por inserciones que la pantalla principal, con una sola lista de tomas comprobadas. Sin inventario propuesto ni altas manuales de cantidades.

- USB: SetupAPI enumera dispositivos presentes con controlador iniciado y ubicación Windows; no cuenta interfaces de un dispositivo compuesto como inserciones independientes. La ubicación no identifica por sí sola la etiqueta física USB-A 1/2 ni separa todos los dispositivos internos: el técnico selecciona la conexión y la toma y pulsa **Asociar conexión al puerto**. Una misma conexión no se asigna a varias tomas. Mover el periférico a otra toma permite probarla por separado.
- Vídeo: CCD detecta rutas externas activas HDMI, VGA, DVI y DP. Sólo se asocia automáticamente una coincidencia única de tipo y un adaptador nativo PCI/ACPI identificado; los casos ambiguos/adaptadores requieren asociación del técnico. La actividad de la ruta no sustituye confirmar la imagen.
- LAN: se detecta enlace activo de un adaptador Ethernet físico interno, sin exigir acceso a Internet. Varias tomas requieren identificación. La prueba de comunicación es independiente del enlace.
- Jack, lectores y otros conectores sin notificación fiable pueden verificarse con **Confirmar prueba física manual** después de probarlos.

Las inserciones se supervisan en segundo plano mientras la ventana de puertos está abierta. La referencia inicial se toma al abrir la prueba. ✓ / ✕ registra la valoración del técnico; sólo las tomas identificadas y comprobadas pasan a la pantalla principal.

La sincronización se hace por un mensaje JSON/base64 acotado en la salida del proceso, validando etiqueta, tipo e inventario actual. Los checks activados por defecto del inventario anterior no se consideran pruebas realizadas. Se registran evidencias y errores en el log del SN en `snapshoot`, y el informe completo incorpora los puertos verificados. Los estados duran la sesión; un nuevo equipo comienza sin verificaciones.

Implementación compartida por EXE y PowerShell: actualizar **Scripts y Engine completos** y recompilar. Se amplían las pruebas puras de correlación de puertos y del cálculo de salud. La comprobación de interfaz Windows `Engine/probar_interfaz_avanzada.ps1` recorre las 21 fichas; la detección real, los conectores y la interacción WinForms necesitan validación en Windows.

### Recorrido guiado de auditoría avanzada

Al entrar se abre **Arranque y comprobaciones iniciales** y comienza el recorrido de 21 apartados. Las lecturas y pruebas breves disponibles se ejecutan sin recorrer el menú: lectura SMART, muestra RAM, CPU acotada y seguridad local. Las pruebas visuales, teclado, puntero, webcam, audio, radios y conectores abren su ventana; batería/cargador muestra alimentación y carga en directo. Grabación, conexiones, emparejamiento e inspecciones requieren las acciones físicas o de usuario indicadas. Escrituras de disco, cambios de ajustes y reinicios permanecen como acciones manuales.

**✓ verde / ✕ roja** arriba a la derecha registran la valoración y avanzan exactamente un componente. Se conserva el selector de valoración, No aplica y las observaciones. **Pausar / Continuar** detiene/reanuda el recorrido; el menú lateral permite elegir un apartado y sus botones permiten repetirlo. Cerrar una prueba sin valorarla pausa el recorrido y deja el componente pendiente. Al terminar se muestra el resumen, sin aprobar automáticamente los restantes. Las valoraciones y los errores se registran en el log.

En **Arranque** se muestra el arranque de Windows publicado por el sistema. El resultado detallado del POST figura como no disponible; la ejecución de Windows no lo sustituye. El ámbito de checksum (firmware, Windows o disco) sigue pendiente de concretar, por lo que no se muestra un checksum inventado ni un aprobado de integridad.

El teclado ofrece **Portátil sin numérico**, **Portátil con numérico** y **Sobremesa completo**, con teclas colocadas espacialmente y bloques de navegación/flechas/numérico. Las etiquetas son referencia española ISO: el cuadro permite comprobar la escritura real. Se utilizan scan codes para separar Intro principal/numérico, modificadores y navegación del bloque numérico, incluso con Bloq Num desactivado. Amarillo indica pulsación; verde, tecla observada. Esc se puede probar sin cerrar esta ventana. Fn puede no producir eventos y no se supone comprobada. No se guarda el texto escrito. El desplegable ofrece ocho opciones: las tres distribuciones anteriores y **Portátil con columna derecha**, cada una **con o sin tecla < >** entre Mayús y Z. La columna derecha incluye Supr, Inicio, RePág, AvPág y Fin; también muestra Impr Pant. La variante sin < >: elimina la tecla ISO adicional (scan code 86) y alarga el Shift izquierdo, sin dejar un hueco. No cambia la distribución de Windows; el cuadro de escritura muestra los caracteres reales. Las teclas no presentes en la variante elegida no se suman al registro de teclas observadas.

En la pantalla principal **Probar puertos** ocupa el centro inferior y utiliza exactamente la misma prueba y sincronización de conectores que avanzada. **Dispositivos** queda en el extremo derecho, Modo foto a su izquierda y Wi-Fi/Bluetooth en el grupo izquierdo. Las ventanas individuales también utilizan los símbolos grandes ✓ / ✕ y vuelven a la pantalla principal al valorar.

Actualizar **Scripts y Engine completos** y recompilar. `keyboard_layout.cs` se incluye en el auxiliar de ambas versiones. Las regresiones puras comprueban tres geometrías sin solapamientos/identidades duplicadas; el comprobador gráfico Windows también recorre las valoraciones guiadas sin consultar hardware. La interacción WinForms y con periféricos reales necesita validación en Windows.

### Prueba de puertos: lista única y sin numeración visible

La prueba compartida de pantalla principal y avanzada muestra **una sola lista**. Se elimina el panel de conexiones y la asociación manual obligatoria. Cada fila representa capacidad del inventario y muestra el tipo, el estado y la evidencia; los identificadores numerados permanecen ocultos para sincronización y diagnóstico. Las etiquetas de los checks en la pantalla principal tampoco muestran números.

Las tomas externas que ya tienen comunicación se acreditan al abrir. Las nuevas inserciones en ubicaciones físicas distintas completan las filas pendientes; el verde se conserva al desconectar. Sondeo repetido, cambio de periférico en la misma toma y cerrar/reabrir la prueba no deben sumar comprobaciones nuevas. La identidad física se conserva durante la sesión en ambos lanzadores. Los botones ✓ / ✕ mantienen su valoración global y sincronización; la confirmación manual opcional cubre conectores que no notifican actividad o controladores sin información suficiente.

USB consulta IOCTL_USB_GET_PORT_CONNECTOR_PROPERTIES y la topología de padres para identificar tomas externas y puertos compañeros USB 2/3. Los dispositivos internos y los descendientes de un hub externo no generan tomas adicionales. Si faltan metadatos de conector estable, se registra la limitación sin añadir una toma.

La lista tiene desplazamiento y muestra las tomas registradas en verde. Las identidades se conservan durante la sesión; no se permiten altas manuales ni usar una retirada para borrar la memoria de una toma y contabilizarla de nuevo.

Actualizar **Scripts y Engine completos** antes de recompilar: se añade `Scripts/usb_socket.cs` al auxiliar compartido.

### Pruebas opcionales según presencia del dispositivo

La prueba de **Touchpad** se ofrece en la pantalla principal y en auditoría avanzada sólo cuando hay evidencia positiva: tipo de apuntador touchpad/glidepoint, nombre específico o colección HID de touchpad (página 0D, uso 05). Un ratón genérico, una pantalla táctil o el mero hecho de ser portátil no habilitan esta prueba. Los dispositivos declarados como ausentes/históricos se excluyen; uno detectado pero deshabilitado sigue siendo un componente presente que puede necesitar reparación. Un touchpad externo puede habilitar la prueba en un sobremesa.

**Batería/cargador** también se filtra. Un sobremesa sin batería ni fuente externa declarada no recibe este apartado. Un mini PC sin batería conserva **Cargador / alimentación externa** y la pantalla principal muestra sólo CARGADOR, sin carga, salud ni capacidad de una batería inexistente. En portátiles con batería se conserva la ficha combinada. La entrada de CA de Windows no identifica modelo, SN o potencia de un adaptador; la alimentación externa de un mini/portátil puede inferirse de su tipo, y esa inferencia no certifica el accesorio físico. Un adaptador ACPI por sí solo no convierte la fuente interna de un sobremesa sin batería en un cargador externo.

La lista de auditoría avanzada y su recorrido usan el mismo filtro; sus pasos y contador se ajustan a los componentes pertinentes. Los apartados ocultos no se registran como aprobados ni como un «No aplica» automático. El informe conserva el estado de detección, las evidencias y los errores, además del inventario general de dispositivos.

La pantalla principal vuelve a consultar dispositivos opcionales en segundo plano aproximadamente cada 12 segundos. Auditoría avanzada recibe la detección al abrirse y hace una lectura alternativa cuando todavía está pendiente. Para incorporar cambios posteriores al recorrido, vuelve a abrirlo. Una lectura fallida queda como desconocida en el log; no demuestra ausencia. Los controladores genéricos pueden impedir una identificación inequívoca: en el menú del icono del equipo se puede declarar Touchpad, Batería y Cargador como **Detección automática / Presente (técnico) / No presente (técnico)**. Las correcciones son de sesión y quedan registradas; no modifican Windows ni inventan telemetría.

La prueba de alimentación sin batería comprueba fuente, cable y estabilidad: indica realizar la desconexión con el equipo apagado, para no cortar corriente durante la auditoría. Actualiza **Scripts y Engine completos** y recompila: se añade `Scripts/optional_hardware.cs` al auxiliar y al recolector PowerShell.

### Comprobación manual de teclas e Impr Pant

En la prueba de teclado, un clic sobre una tecla la confirma manualmente en verde con una **M**; otro clic retira esa confirmación. Si la pulsación física ya se detectó, permanece verde por esa evidencia. El log distingue el número de teclas observadas y confirmadas manualmente y registra cada cambio manual, sin guardar el texto escrito. Se aplica a Python, PowerShell y auditoría avanzada.

Impr Pant admite eventos de liberación sin pulsación previa y comprueba su estado mientras la prueba tiene el foco. Windows puede interceptarla (por ejemplo, con Recortes); si no llega ningún evento, puede confirmarse manualmente tras comprobar su funcionamiento. No se bloquea el comportamiento normal de Windows.

### Check de cargador y botón de pantalla

El botón Pantalla permanece fijo, sin parpadeo rojo. En equipos con batería, la pantalla principal registra los estados con y sin cargador durante la sesión; al observar ambos muestra **PRUEBA CARGADOR: ✓ OK** en verde y escribe el resultado en el log. El estado inicial por sí solo no aprueba. Las lecturas desconocidas o sin batería no generan aprobados. Este check confirma el cambio de alimentación, no salud, potencia, carga real o autonomía de la batería, ni sustituye la valoración del técnico en auditoría avanzada. Se conserva al actualizar la información y durante modo foto, hasta cerrar la app. Sin batería no se solicita desconectar la alimentación con el equipo encendido.

### GPU: esfuerzo y rendimiento (máximo 30 segundos)

En **Auditoría avanzada → GPU y gráficos → Esfuerzo / rendimiento · 30 s** se selecciona una GPU por nombre. Enumera adaptadores hardware DXGI, descarta renderizadores software y usa el LUID del seleccionado al crear el dispositivo Direct3D 11; no cambia a otra GPU si la elegida falla. Con dos GPU se prueba cada una por separado. DXCore publica si es integrada o dedicada; cuando no existe esa información aparece **Tipo no publicado**, sin deducirlo de la marca o memoria. Una GPU deshabilitada o ausente no se ofrece.

La carga v1 dibuja una escena 3D mediante ray marching en el pixel shader a **1280×720**, con shader de 48 pasos y una sola tarea GPU pendiente. Cuenta fotogramas completados por la GPU, FPS medios, FPS del peor fotograma, tiempo medio y percentil 95. Solicita presentación sin VSync; el compositor, pantalla, sincronización y ahorro energético influyen. Los resultados sólo son comparables con esta misma versión, resolución y condiciones (alimentación, controladores y otras aplicaciones). No es una puntuación equivalente a otros benchmarks ni una prueba exhaustiva de VRAM.

El plazo de carga es **30 s como máximo**, incluida la preparación; **Detener** o **Esc** cancelan. No se envían nuevos fotogramas una vez alcanzado el plazo. Una llamada bloqueada en el controlador o un reinicio de la GPU puede retrasar la liberación de recursos: la app no puede imponer un límite de tiempo a un controlador del sistema bloqueado. La interfaz permanece en otro hilo y muestra el resultado al terminar. No modifica frecuencias, voltajes ni límites térmicos. Requiere Windows, controlador D3D11 de hardware (feature level 11_0) y d3dcompiler_47.dll; si no están disponibles se registra el error y no se simula un resultado.

Adaptador/LUID, duración, cancelaciones, estadísticas y errores quedan en el log del SN en **snapshoot**. El resultado técnico no asigna automáticamente un aprobado: el auditor revisa artefactos, bloqueos y calidad visual con los checks habituales. No mide temperatura ni porcentaje de uso y no los inventa. Se mantiene disponible el patrón visual anterior. La implementación es compartida por Python y PowerShell y se incluye en el paquete compilado.

Referencias de implementación: [Direct3D 11 y selección explícita de adaptador](https://learn.microsoft.com/en-us/windows/win32/api/d3d11/nf-d3d11-d3d11createdeviceandswapchain), [propiedad IsIntegrated de DXCore](https://learn.microsoft.com/en-us/windows/win32/api/dxcore_interface/ne-dxcore_interface-dxcoreadapterproperty).

### Automatización de audio, redes y activación

**Audio y micrófono.** Al abrir la prueba se quita el silencio y se pone al 100 % el volumen maestro de los dispositivos predeterminados de salida; en micrófono, también el nivel de entrada. Se comprueba que el controlador confirme el cambio. Al cerrar se restauran nivel y silencio originales de cada endpoint modificado. No se alteran permisos de privacidad ni se puede anular un interruptor físico de silencio. Si faltan dispositivos o el controlador rechaza los ajustes se informa y se registra. Las pruebas conservan la valoración del auditor.

**Wi-Fi.** Al abrir intenta conectarse al punto de acceso configurado, si está visible, o a una red abierta. Usa perfiles WLAN temporales en memoria: no crea archivos con contraseña en Windows ni perfiles persistentes. Se verifica asociación al SSID y comunicación con la puerta de enlace por el propio adaptador Wi-Fi (ARP o respuesta TCP), evitando un PASS por Ethernet. Esto certifica enlace/comunicación local, no acceso a Internet. Un portal cautivo, permisos de ubicación, radio apagada o ausencia de redes puede dejar la prueba pendiente. El botón **Configurar punto de acceso** permite añadir, renovar o borrar el SSID y contraseña del móvil; usa WPA2-Personal/AES o modo compatible WPA2/WPA3. Contraseña vacía significa red abierta. Detener o cerrar cancela los intentos restantes.

Las credenciales portátiles se recuerdan junto al EXE/script en **wifi_auditoria.enc** y **wifi_auditoria.key**. La contraseña se cifra con AES y sólo se muestra en un campo enmascarado; no entra en logs, capturas de la app ni argumentos de procesos. La clave viaja en el mismo USB para poder reutilizar la configuración en otros equipos: quien disponga de ambos archivos puede recuperarla. Guarda ambos para recordar la configuración o bórrala con el botón correspondiente. Esos archivos se excluyen de Git.

**Bluetooth.** Al abrir busca dispositivos y comprueba enlaces activos. Cuando es posible intenta una conexión RFCOMM/SPP sin introducir PIN ni forzar una autorización. Un enlace activo publicado por Windows o una conexión de servicio establecida permite PASS automático y devuelve a la pantalla anterior, tanto en pruebas unitarias como avanzadas. La mera detección o el emparejamiento no bastan. Muchos móviles, dispositivos BLE y perfiles de audio no ofrecen SPP; no existe una conexión universal para cualquier aparato visible. En esos casos queda pendiente y **Buscar / emparejar** permite conectar con Windows y repetir la comprobación. No se guardan nombres ni direcciones de dispositivos cercanos en el log.

**Activación.** En el bloque principal Windows y licencia aparece **Comprobar activación**. Solicita `slmgr /ato` con la licencia ya instalada, sin cambiar claves, y consulta SoftwareLicensingProduct durante unos 60 s (límite externo de 75 s). Sólo aplica el estado de un producto asociado inequívocamente a la edición instalada. Cada estado válido actualiza la pantalla inmediatamente, sin esperar al resto del inventario. Si ya está activado no solicita otra activación. Los permisos, errores de servidor/red y salidas de slmgr quedan en el log del SN; la orden por sí sola no implica ACTIVADO. El botón se oculta en modo foto. Puede requerir ejecutar la app con permisos de administrador si Windows rechaza `/ato`.

Estas funciones se comparten entre Python y PowerShell. Las comprobaciones automáticas no reemplazan la validación física en Windows con los dispositivos de la auditoría.

### Estabilización del motor de auditoría

La interfaz sigue orientada a una foto de salida: SN grande, una pantalla legible, pruebas y checks del auditor, funcionamiento desde USB y versiones Python/PowerShell. La refactorización separa presentación (`presentation_view.py`), caché de geometría, proveedores aislados y resultados con evidencia.

* En Windows, Python ejecuta las consultas WMI en procesos detenibles. Un timeout termina el proveedor y permite repetir la lectura; batería y hardware opcional reutilizan un proceso entre lecturas para evitar arrancarlo cada dos segundos. El cierre recoge esos procesos. PowerShell aísla igualmente cada grupo en un proceso con plazo de 22 segundos y conserva la identificación inicial de discos si SMART se bloquea. Los errores se escriben en el log vigente del SN.
* El cálculo de distribución sólo se repite al cambiar datos visibles, tamaño/DPI o fuentes. Repaint, hover y parpadeos no vuelven a buscar todos los tamaños posibles. Las pruebas conservan la distribución, fuentes y comportamiento de modo foto.
* El motor C# tiene un manifiesto único (`Scripts/motor_fuentes.json`). El compilador incorpora `AuditHardware.dll` y su huella al paquete. PowerShell reutiliza el motor precompilado o una caché temporal, que se invalida si cambian fuentes o DLL. No se instala un servicio ni se requiere instalar un runtime adicional al ya utilizado por Windows PowerShell. Las fuentes permanecen disponibles para revisar el funcionamiento.
* Los resultados transmiten versión, prueba, valoración, origen manual/automático, evidencia y fecha UTC. Avanzadas, logs e informes distinguen un aprobado automático de una decisión del técnico. Se mantienen los checks verdes/rojos de la pantalla principal.
* Las pruebas avanzadas de almacenamiento comparten un comando que excluye USB, SD, MMC, FireWire y puentes USB/SCSI identificados por su serie. No se inventaría automáticamente el pendrive de la aplicación como si formara parte del equipo.

Validación: `python -m unittest discover -s tests -q`, `Scripts/probar.ps1`, `Engine/probar_motor.ps1`, `Engine/probar_aislamiento.ps1`, `Engine/probar_hardware.ps1`. El flujo de GitHub ejecuta la lógica y compilación en Windows; audio, Wi-Fi, Bluetooth y GPU necesitan además validación física. Para reconstruir el EXE utiliza el compilador habitual; no copies un EXE antiguo sin los auxiliares de su misma versión.

La portabilidad de las credenciales conserva el diseño documentado: la clave de cifrado viaja con ellas para reutilizarlas en distintas máquinas. No se sustituye por DPAPI ligado al PC auditado ni se solicita una contraseña maestra durante cada prueba, porque impediría el flujo automático acordado.

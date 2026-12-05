# Características del equipo · PowerShell

Versión independiente para **Windows PowerShell 5.1 y Windows 10/11**, sin Python, Qt, instalación ni permisos de administrador para el uso normal. Actualiza la versión PowerShell anterior; no modifica la aplicación Python ni su compilador.

## Ejecutar desde el USB

Copia **esta carpeta completa** al pendrive y abre **`sn.cmd`**. No basta con copiar `sn.ps1`: también necesita `recopilar.ps1`, `interfaz.ps1`, `capturas.ps1`, `diagnostico.ps1`, `firmware.ps1` y `catalogos.json` en su carpeta.

- `demo.cmd`: abre la ventana con datos ficticios de portátil y el aviso permanente DEMO. No realiza consultas de hardware. Los botones de ping y apagado siguen siendo acciones reales si se pulsan; el apagado pide confirmación.
- `probar.cmd`: ejecuta comprobaciones de sintaxis y lógica con datos simulados, sin abrir ventanas, probar red ni apagar.

También puedes iniciar directamente:

```powershell
powershell.exe -NoLogo -NoProfile -STA -ExecutionPolicy Bypass -File .\Scripts\sn.ps1
```

La opción de ejecución se aplica sólo a ese proceso. No se modifican las políticas del sistema, el Registro de licencias ni certificados de confianza. Las políticas corporativas pueden impedir ejecutar scripts.

## Interfaz para la foto

- Pantalla completa inicial; **F11** alterna con ventana.
- Título **CARACTERÍSTICAS DEL EQUIPO** y **DEPARTAMENTO DE AUDITORÍA**, con fecha/hora de la lectura.
- **SN muy grande y centrado arriba y abajo**.
- Tarjetas oscuras para equipo/licencia, batería/pantalla/webcam, RAM, discos y puertos. Una línea por módulo o disco, con numeración y separadores `|`.
- La letra se ajusta al ancho y alto disponibles. **+** aumenta sólo la sección indicada; su tarjeta puede crecer y las demás se recolocan hasta el límite de una pantalla.
- **F8 / Modo foto** oculta botones, atajos y cursor y guarda una captura PNG de la ventana, sin otras ventanas o monitores. El botón parpadea en la vista normal. Esc vuelve de foto a normal; otro Esc cierra.
- El indicador de conexión y los datos permanecen visibles en modo foto. El aviso DEMO nunca se oculta.
- Icono superior de portátil, sobremesa, mini PC, tablet o móvil: se propone por el firmware y puedes pulsarlo para elegir otro tipo. Es una corrección visual de sesión, no cambia los datos detectados.

Los símbolos de puertos y controles son una adaptación vectorial/tipográfica práctica; no una copia exacta de los recursos de Windows o Qt. En pantallas con muchos dispositivos o identificadores largos, el tamaño debe reducirse para conservar las líneas completas.

## Capturas automáticas

Al entrar en modo foto, tras ocultar los controles y repintar la ventana, se guarda una foto en **`snapshoot` junto a `sn.ps1`**. La carpeta se crea sólo si no existe; no se borran fotos previas. Si el script está en `E:\Scripts`, la foto queda en `E:\Scripts\snapshoot\SN_2026-12-01_23-20-45_123.png`. Si está en la raíz del USB, queda en `E:\snapshoot`.

El nombre usa el SN y la fecha/hora de **esa foto**, con milisegundos. Los caracteres no válidos se limpian y una colisión recibe sufijo sin sobrescribir. Cada nueva entrada en modo foto genera una imagen; salir no captura. Si se cancela antes de repintar, no guarda. Un USB lleno o sin permisos produce un aviso y no se cambia a otra carpeta. La captura conserva las claves y los datos visibles, incluido DEMO cuando corresponde, y queda excluida del repositorio.

## Datos

Las consultas trabajan en runspaces independientes; una consulta lenta no bloquea la ventana. Hay un límite visual de 25 segundos por grupo y un cierre sin esperar indefinidamente a WMI. Los datos son una instantánea: vuelve a abrir para reflejar cambios de batería/cargador/hardware. Los checks y las etiquetas de licencia no pasan al siguiente equipo. Las cantidades de puertos pueden guardarse como perfil de modelo/SKU.

- **Equipo:** fabricante, modelo y SN de BIOS. No se inventan números cuando el firmware devuelve marcadores genéricos.
- **Windows:** edición, canal y estado de la licencia de Windows seleccionada por su familia. Una clave presente o una coincidencia de sufijo **no implica activación**. Si no puede asociarse inequívocamente un producto a la edición instalada, se muestra estado N/D.
- **Claves:** Registro (`BackupProductKeyDefault`) y OEM del firmware, comparación de los últimos cinco caracteres y tratamiento de coincidencias ambiguas. Si coincide únicamente la OEM, se simplifica la información. Las genéricas conocidas se identifican por su clave **completa**, no sólo por el sufijo, y se evita mostrar completa la del Registro. No se ejecuta `slmgr` ni se instala ninguna clave.
- **Etiqueta del Registro:** cuando una clave no genérica del Registro coincide con la instalada y difiere de una OEM disponible, al pasar el ratón o pulsar su línea puedes elegir OEM, Retail, CMAR y las demás etiquetas del catálogo, o texto libre. Es una anotación manual, no una nueva detección ni un cambio de licencia.
- **RAM y discos:** módulos y discos físicos numerados. SSD/HDD se obtiene del proveedor de almacenamiento cuando puede asociarse al disco; no se deduce por SCSI ni por capacidad. Se admite que `MediaType` llegue como `SSD` o como número.
- **Batería:** sólo si existe. Carga, cargador, estado, salud estimada (máxima/diseño, independiente de la carga), capacidades absolutas en Wh, voltaje, potencia, mA aproximados y ciclos cuando Windows los proporciona. Se relacionan los registros por identidad; no se asigna la telemetría de dos baterías sólo por orden. No se convierten unidades relativas en Wh o mA.
- **Pantalla:** resolución actual para los equipos detectados como portátiles/tablets. Se intenta usar coordenadas conscientes de DPI.
- **Webcam:** nombre y estado de dispositivo comunicado por Windows, debajo de la pantalla; también aparece una webcam externa en sobremesa. No abre la cámara ni certifica que capte imagen. Si no se detecta, se oculta.

## Puertos Disponibles

Hay un esquema inicial, **si el firmware/controladores publican datos suficientes**, y un catálogo con búsqueda, cantidades 0–32, tipos personalizados e iconos. Primero aparecen **USB-A, USB-C, HDMI, Audio (jack), RJ-45 (LAN)**. Los USB sin tipo informado se proponen como USB-A. Se conservan las formas explícitas USB-C, USB-B, miniUSB y microUSB.

Se leen conectores externos de `Win32_PortConnector`, adaptadores Ethernet físicos PCI/ACPI, tecnologías de vídeo y puertos serie. Se descartan conectores internos y referencias duplicadas. **Esta versión no replica la consulta nativa avanzada de hubs raíz USB de Python:** un controlador no permite conocer por sí solo cuántas tomas físicas hay. Si faltan datos, usa Configurar. Las conexiones de vídeo pueden atravesar USB-C/dock; revisa posibles duplicados y cantidades.

Los checks están **activados por defecto**, también al añadir conectores. Pulsarlos cambia su estado; Configurar permite desmarcarlos todos. Se conservan los checks editados mientras el puerto permanece. Cancelar no aplica los cambios. Una consulta tardía no sustituye un esquema revisado. **Un check inicial no acredita que el puerto se haya probado.**

## Conexión y apagado

**Conexión a internet**, a la derecha de puertos, brilla en rojo al pasar el ratón. Pulsarlo hace un ping asíncrono a **8.8.8.8**; sólo una respuesta ICMP correcta enciende el indicador y el **check verde junto al texto**. Un fallo queda naranja. El indicador refleja el último intento, no una monitorización continua. Un ping no verifica DNS/navegación; un filtro ICMP puede impedir la respuesta aunque exista Internet.

El botón de **apagado** está a la derecha del SN inferior, con volumen, textura y rojo al pasar el ratón. Solicita confirmación antes de ejecutar el apagado normal de Windows, sin forzar cierre de documentos. Se oculta en modo foto. Ni el ping ni el apagado se ejecutan sin pulsar sus controles.

## Archivos

| Archivo | Función |
| --- | --- |
| `sn.cmd` / `sn.ps1` | Lanzador Windows y entrada |
| `recopilar.ps1` | Consultas y reglas de presentación de los datos |
| `interfaz.ps1` | Ventana, distribución y controles |
| `capturas.ps1` | Nombre seguro y guardado PNG sin sobrescribir |
| `firmware.ps1` / `diagnostico.ps1` | Recuperación OEM y diagnósticos sin claves completas |
| `catalogos.json` | Catálogo local de claves genéricas públicas, puertos y etiquetas |
| `demo.cmd` | Demostración visual |
| `probar.cmd` / `probar.ps1` | Comprobaciones sin hardware |

## Validación

**71 comprobaciones ejecutadas con PowerShell 7.4 en Linux**, con consultas y métricas de fuente simuladas: sintaxis, activación, claves genéricas/ambigüedad, selección de edición, salud/unidades/asociación de baterías, RAM/SSD, webcam, puertos, anotaciones y geometría. No requieren Pester ni Python.

**Pendiente de validar en Windows PowerShell 5.1:** dibujo real WinForms/GDI+, diálogos y ratón, lectura CIM/WMI con hardware, resolución/DPI, ping y apagado. No se ha ejecutado la interfaz Windows en Linux ni se afirma equivalencia visual exacta con Python. Antes de usarla en producción, abre `demo.cmd` y después `sn.cmd` en un equipo de prueba.

### Almacenamiento USB excluido

Ambas versiones omiten los pendrives y HDD/SSD conectados por USB en ALMACENAMIENTO, incluido el USB de auditoría. Se comprueba InterfaceType, identificador PNP USB y BusType de los proveedores de almacenamiento, también para unidades UASP que Windows presenta como SCSI. No se filtra por el nombre comercial ni por capacidad; las conexiones desconocidas se conservan. Los discos restantes se renumeran desde DISCO 1. Esto no elimina los conectores USB de la lista de puertos y no cambia la ubicación de las capturas.

## Lectura OEM reforzada y log de diagnóstico

`firmware.ps1` consulta la clave WMI sin depender de la descripción. Ante un error reintenta la clase completa y, si no recupera una clave válida, lee ACPI/MSDM con una API nativa de Windows. Comprueba longitudes, checksum, tipo y formato. No instala claves ni escribe en la BIOS. Un fallo de descripción no descarta una clave ya recuperada.

La interfaz muestra **NO RECUPERADA**; añade **ERROR DE LECTURA** o **DATOS NO VÁLIDOS** cuando corresponde. No afirma que la clave no exista físicamente ni confunde recuperación con activación.

`diagnostico.ps1` crea **snapshoot/SN_fecha_hora_sesion.log junto a sn.ps1**. Registra la sesión, entorno, consultas CIM fallidas, códigos de error disponibles, estados de WMI/MSDM, origen de recuperación, tiempos agotados y errores de interfaz, captura, ping o apagado. No guarda las claves completas ni la tabla binaria; oculta claves en los mensajes de excepción.

Los runspaces y las pruebas comparten el log mediante un mutex y un contexto de sesión. Cada sesión conserva su propio archivo sin rotación. Si el directorio no permite escribir, se usa `%TEMP%\SegundaAuditoria\snapshoot\SN_fecha_hora_sesion.log`. Si falla también esa ubicación, aparece un aviso. Los logs se excluyen del repositorio. Antes de compartirlos, revisa nombres de usuario y rutas que puedan figurar en los errores.

Las pruebas generan tablas de firmware simuladas y logs temporales que se eliminan al terminar; no consultan el firmware real. La interfaz y la API nativa siguen pendientes de validación con hardware Windows.

### Límite de salud de batería

La salud estimada presentada nunca supera el **100 %** en ninguna versión. Si máxima/diseño da un resultado superior, se muestra 100 % y el log registra el porcentaje calculado y las capacidades que lo originaron. Las capacidades originales se mantienen sin modificar; los valores no disponibles siguen como N/D.

## Salidas de vídeo y perfiles de puertos

Se añade una consulta nativa **QueryDisplayConfig (CCD)**, además de WMI/SMBIOS, para proponer HDMI, VGA, DVI y DisplayPort cuando el controlador informa de esas salidas, incluidas rutas inactivas con tecnología identificable. Se deduplican rutas hacia el mismo target o conector y no se cuentan paneles internos. Una ruta inactiva con campos predeterminados en cero no se supone VGA. Las cantidades de distintas fuentes se combinan con el máximo, no sumando dos veces el mismo puerto.

**Sigue siendo una propuesta:** Windows puede omitir salidas vacías y DP puede circular por USB-C o una base. Los fallos del controlador y de consulta se registran en el log. La lectura real de CCD debe validarse en Windows. No se asigna HDMI a todos los portátiles.

Se incorpora una pista limitada de modelo: **Dell Latitude 5420 → HDMI 1**, documentada por [Dell](https://www.dell.com/en-us/shop/dell-laptops-and-notebooks/latitude-5420-laptop/spd/latitude-5420-laptop/s021l542014usca). Sólo coincide con el fabricante y modelo exactos; no se extrapola a otros Latitude ni variantes de nombre. Se mantiene editable y no equivale a una prueba física.

### Guardar un esquema revisado

1. Abre **Configurar**, revisa las cantidades y corrige HDMI/VGA u otros puertos.
2. Deja marcada **Guardar cantidades como perfil de este modelo/SKU** y pulsa Aplicar. Se guarda `perfiles_puertos.json` junto al EXE/main.py o junto a sn.ps1 en PowerShell.
3. En otra unidad con la misma marca, modelo y SKU, el perfil tiene prioridad sobre la detección y la pista de modelo. Cada unidad empieza con sus checks por defecto; no se guardan estados de pruebas ni SN.

La opción está activada por defecto cuando hay una identidad de modelo válida y deshabilitada en DEMO o equipos con identificadores genéricos. Si el fabricante no informa SKU, se usa un perfil explícito sin SKU que no coincide con equipos que sí informan un SKU; revisa diferencias físicas entre variantes de ese mismo modelo. Cancelar no guarda. Desmarcar la opción sólo cambia esa sesión, sin borrar el perfil anterior.

Python y PowerShell comparten el formato JSON, pero cada una lo busca junto a su propio ejecutable/script. Si las ejecutas desde carpetas diferentes, copia también el JSON para compartir el catálogo. Las cantidades nunca se transfieren por SN. Los perfiles genéricos como System Product Name se rechazan para evitar mezclar equipos distintos.

El archivo se actualiza mediante temporal y sustitución, conservando `.bak` y un bloqueo de escritura `.lock`. Un JSON corrupto no se sobrescribe: se informa en el log y se mantiene la detección. Si queda un `.lock` de una sesión que terminó inesperadamente, cierra las aplicaciones y retíralo antes de volver a guardar. Los perfiles del USB, copias y temporales quedan fuera de Git. La aplicación no descarga catálogos ni requiere Internet para usar perfiles.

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

﻿# Validación de compilación y separación estéreo; no abre ventanas ni activa cámara/red.
$ErrorActionPreference='Stop'
if ($env:OS -ne 'Windows_NT') {throw 'Esta prueba de compilación requiere Windows PowerShell 5.1 en Windows.'}
$root=Split-Path $PSScriptRoot -Parent
Add-Type -AssemblyName System.Windows.Forms,System.Drawing,System.Management
$sources=@((Get-Content (Join-Path $root 'Scripts/motor_fuentes.json') -Raw | ConvertFrom-Json).sources | ForEach-Object {Join-Path $root ('Scripts/'+$_)})
Add-Type -Path $sources -ReferencedAssemblies System,System.Windows.Forms,System.Drawing,System.Management,System.Core,System.Runtime.Serialization,System.Xml
$mono=[byte[]]@(1,0,254,255)
foreach ($right in @($true,$false)) {
 $wave=[ChannelAudio]::CreateWave($mono,$right)
 if ([Text.Encoding]::ASCII.GetString($wave,0,4) -ne 'RIFF' -or [BitConverter]::ToInt16($wave,22) -ne 2) {throw 'WAV estéreo no válido'}
 for ($i=0;$i -lt 2;$i++) {
  $silent=44+$i*4+$(if ($right) {0} else {2})
  $audible=44+$i*4+$(if ($right) {2} else {0})
  if ([BitConverter]::ToInt16($wave,$silent) -ne 0) {throw 'El canal opuesto no está en silencio'}
  if ([BitConverter]::ToInt16($wave,$audible) -ne [BitConverter]::ToInt16($mono,$i*2)) {throw 'El canal audible no conserva la muestra'}
 }
}
$bad=$false;try {[void][ChannelAudio]::CreateWave([byte[]]@(1),$true)} catch {$bad=$true}
if (!$bad) {throw 'No se rechazó PCM inválido'}
Write-Output 'Compilación del auxiliar Windows y separación de canales correctas. Falta prueba física de pantalla, audio, teclado, webcam y radio.'

# Pure inventory rules: historical devices must never enter the present-device list.
$present=New-Object 'Collections.Generic.Dictionary[string,InventoryDevice]' ([StringComparer]::OrdinalIgnoreCase)
$present.Add('USB\MOUSE1',(New-Object InventoryDevice('Otros','USB\MOUSE1','','Presente','USB\MOUSE1')))
$present.Add('PCI\UNKNOWN',(New-Object InventoryDevice('Otros','PCI\UNKNOWN','','Presente','PCI\UNKNOWN')))
$details=New-Object 'Collections.Generic.List[InventoryDevice]'
$details.Add((New-Object InventoryDevice('Ratones','Ratón de prueba','Fabricante','Sin error informado','usb\mouse1')))
$details.Add((New-Object InventoryDevice('Teclados','Teclado histórico','','Sin error informado','USB\OLD')))
$merged=[DeviceInventory]::Merge($present,$details)
if($merged.Count -ne 2 -or @($merged | Where-Object {$_.Name -eq 'Teclado histórico'}).Count) {throw 'Inventario mezcla hardware histórico o pierde el dispositivo sin controlador'}
$mouse=$merged | Where-Object {$_.Name -eq 'Ratón de prueba'}
if(!$mouse -or ![DeviceInventory]::Matches($mouse,'Todos','RATÓN') -or [DeviceInventory]::Matches($mouse,'Red','ratón')) {throw 'Filtro de inventario incorrecto'}
if([DeviceInventory]::State(22,'OK') -ne 'Deshabilitado (22)' -or [DeviceInventory]::State(28,'OK') -ne 'Sin controlador (28)') {throw 'Estado de incidencia incorrecto'}
if([DeviceInventory]::Category('MONITOR') -ne 'Pantallas') {throw 'Categoría de pantalla incorrecta'}
Write-Output 'Inventario: unión por ID, exclusión de históricos, conservación de dispositivos sin detalles y filtros correctos.'

# Bounded advanced-test logic: no microphone, load test, reboot or network actions.
if([AdvancedChecks]::Names.Length -ne 18 -or [AdvancedChecks]::ValidResult('PENDIENTE') -or ![AdvancedChecks]::ValidResult('INCIDENCIA')) {throw 'Catálogo/valoración avanzada incorrectos'}
$cancelled=[Func[bool]]{return $true};$continue=[Func[bool]]{return $false}
if([AdvancedChecks]::MemoryProbe($cancelled) -notmatch 'cancelada') {throw 'La prueba de RAM no respeta cancelación'}
if([AdvancedChecks]::MemoryProbe($continue) -notmatch 'sin diferencias') {throw 'La muestra RAM no terminó correctamente'}
$folder=Join-Path ([IO.Path]::GetTempPath()) ('audit-unit-'+[Guid]::NewGuid().ToString('N'))
try {
 [void][IO.Directory]::CreateDirectory($folder)
 $sentinel=Join-Path $folder 'conservar.txt';[IO.File]::WriteAllText($sentinel,'no sobrescribir')
 if([AdvancedChecks]::FileProbe($folder,$continue) -notmatch 'sin diferencias') {throw 'La prueba temporal de disco no terminó'}
 if([AdvancedChecks]::FileProbe($folder,$cancelled) -notmatch 'cancelada') {throw 'La prueba temporal no respeta cancelación'}
 if([IO.File]::ReadAllText($sentinel) -ne 'no sobrescribir' -or @(Get-ChildItem $folder).Count -ne 1) {throw 'No se limpiaron temporales o se alteró otro archivo'}
} finally {if(Test-Path $folder){Remove-Item $folder -Recurse -Force}}
Write-Output 'Auditoría avanzada: catálogo, valoración explícita, memoria acotada, archivo único, cancelación y limpieza correctos.'

# Context parsing is independent of UI/hardware and never requires a temporary JSON file.
$json=@{version=1;serial='SN-PRUEBA';device='Portátil';sections=@(@{key='equipo';title='EQUIPO';status='ready';rows=@(@{label='MARCA';value='Fabricante ñ';tone='normal'})})} | ConvertTo-Json -Depth 8 -Compress
$context=[AuditContext]::ParseBase64([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json)))
if($context.Serial -ne 'SN-PRUEBA' -or $context.Find('equipo','MARCA') -ne 'Fabricante ñ') {throw 'No se conservan SN/Unicode en el contexto'}
for($index=0;$index -lt [AdvancedChecks]::Names.Length;$index++) {if([AuditContext]::RelatedKeys($index).Length -eq 0){throw 'Área sin correspondencia de datos'}}
$invalid=$false;try {[void][AuditContext]::ParseBase64([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes('{"version":2}')))} catch {$invalid=$true}
if(!$invalid){throw 'No se rechazó versión de contexto incompatible'}
Write-Output 'Contexto avanzado: JSON limitado, versión, Unicode, SN y correspondencia con 18 áreas correctos.'

$keys=@([ComponentInfo]::All | ForEach-Object {$_.Key})
if($keys.Count -ne 21 -or @($keys | Select-Object -Unique).Count -ne 21) {throw 'Componentes duplicados o ausentes'}
foreach($key in @('keyboard','screen','camera','audio','microphone','mouse','touchpad','battery')) {if($keys -notcontains $key){throw "Falta componente $key"}}
if([ComponentInfo]::ContextKeys('keyboard').Length -ne 0) {throw 'No atribuir datos/SN del PC al teclado'}
$date=[DateTime]::new(2026,12,5,21,30,40,123)
if([FullAuditReport]::FileName('SN/123',$date) -ne 'SN_123_2026-12-05_21-30-40_123.log') {throw 'Nombre de informe incorrecto'}
if([FullAuditReport]::SafeSerial('N/D') -ne 'SN_NO_DISPONIBLE') {throw 'SN desconocido incorrecto'}
Write-Output 'Componentes separados, correspondencia de datos y nombre SN/fecha/hora del informe correctos.'

# Pixel test: no Form or keyboard is opened by these pure regression checks.
$index=0;$seen=@()
for($i=0;$i -lt 5;$i++) {$index=[PixelPattern]::Next($index);$seen+=$index}
if(($seen -join ',') -ne '1,2,3,4,0') {throw 'Secuencia de colores incorrecta'}
$black=[PixelPattern]::Colors[0];$white=[PixelPattern]::Colors[1]
if([PixelPattern]::Interpolate($black,$white,0) -ne $black -or [PixelPattern]::Interpolate($black,$white,500) -ne $white) {throw 'Extremos de transición incorrectos'}
$middle=[PixelPattern]::Interpolate($black,$white,250)
if((($middle -shr 16) -band 255) -ne 127 -or (($middle -shr 8) -band 255) -ne 127 -or ($middle -band 255) -ne 127) {throw 'Transición intermedia incorrecta'}
if([PixelPattern]::Interpolate($black,$white,900) -ne $white) {throw 'La transición no finaliza en el color solicitado'}
Write-Output 'Pantalla: ciclo blanco/rojo/verde/azul/negro y transición de 500 ms correctos.'

# Layout arithmetic independent of WinForms rendering: narrow viewports wrap, never shrink bodies.
$wide=[AuditLayoutRules]::FlowHeight(1000,[int[]]@(180,180,180,180),[int[]]@(50,50,50,50),8)
$narrow=[AuditLayoutRules]::FlowHeight(240,[int[]]@(180,180,180,180),[int[]]@(50,50,50,50),8)
if($wide -ne 58 -or $narrow -ne 232 -or $narrow -le $wide) {throw 'El flujo de botones no reserva filas completas'}
foreach($heading in @(26,40,70)) {if([AuditLayoutRules]::CardHeight($heading,0,12) -lt $heading+64+24) {throw 'Recuadro sin espacio mínimo de lectura'}}
Write-Output 'Distribución: reserva mínima de lectura y botones completos en varias filas correctos.'

# Connector state machine: no device queries, no implicit conversion of default inventory checks.
$context=[AuditContext]::new();$context.Version=1
$context.Ports=[AuditPort[]]@([AuditPort]@{Label='USB-A 1';Kind='USB-A';Verified=$false},[AuditPort]@{Label='USB-A 2';Kind='USB-A';Verified=$false},[AuditPort]@{Label='RJ45 1';Kind='RJ45';Verified=$false})
$state=[PortAuditState]::FromContext($context)
$live=[Collections.Generic.List[PortConnection]]::new()
$usb=[PortConnection]::new('USB:physical1','USB','Pendrive','Dispositivo iniciado',$false)
$lan=[PortConnection]::new('LAN:pci1','LAN','Ethernet','Enlace activo',$true);$lan.StableSocket=$true
$live.Add($usb);$live.Add($lan);$state.Observe($live)
if($state.VerifiedCount -ne 1 -or $state.Complete){throw 'USB ambiguo asignado automáticamente o LAN único no detectado'}
if(!$state.Assign('USB-A 1',$usb,$true)){throw 'No se pudo asociar primera inserción'}
if($state.Assign('USB-A 2',$usb,$true)){throw 'Misma conexión utilizada para verificar dos tomas simultáneamente'}
if($state.Assign('USB-A 2',$lan,$true)){throw 'Se asignó Ethernet a USB'}
$live.Clear();$state.Observe($live)
if($state.VerifiedCount -ne 2){throw 'Se pierde verificación al desconectar'}
$moved=[PortConnection]::new('USB:physical2','USB','Mismo pendrive en otra toma','Dispositivo iniciado',$false)
if(!$state.Assign('USB-A 2',$moved,$true) -or !$state.Complete){throw 'Mover periférico no completa puertos'}
$state.Reset('USB-A 2');if($state.Complete){throw 'Retirar valoración no invalida completitud'}
$empty=[AuditContext]::new();$empty.Ports=[AuditPort[]]@()
if(([PortAuditState]::FromContext($empty)).Complete){throw 'Inventario vacío convertido en aprobado'}
if([ComponentSummary]::RemainingLife(12) -ne '88 %' -or [ComponentSummary]::RemainingLife(106) -ne '0 %' -or [ComponentSummary]::RemainingLife(-1) -ne 'Sin comprobar'){throw 'Porcentaje de desgaste inválido'}
Write-Output 'Puertos: identidad, ambigüedad, correlación única, inserciones, conservación, retirada y estado vacío correctos. Salud calculada a partir de desgaste publicado.'

# Four spatial keyboard layouts: no duplicate physical identity or overlapping key caps.
for($mode=0;$mode -lt 4;$mode++) {
 foreach($iso in @($true,$false)) {
 $caps=[ClassicKeyboard]::Build($mode,$iso)
 if($mode -eq 3){
  foreach($scan in @(71,73,81,79)) { $key=@($caps | Where-Object {$_.Scan -eq $scan -and $_.Extended});if($key.Count -ne 1 -or $key[0].X -ne 15){throw 'Falta tecla en columna derecha'} }
 }
 $selected=[ClassicKeyboard]::BuildSelection($mode*2+$(if($iso){0}else{1}))
 if(($selected.Id -join ',') -ne ($caps.Id -join ',')){throw 'Desplegable no corresponde a variante de teclado'}
 $extra=@($caps | Where-Object {$_.Scan -eq 86});if($extra.Count -ne $(if($iso){1}else{0})){throw 'Variante con/sin tecla ISO incorrecta'}
 $shift=$caps | Where-Object {$_.Scan -eq 42};$z=$caps | Where-Object {$_.Scan -eq 44}
 if([Math]::Abs($shift.W-$(if($iso){1.25}else{2.25})) -gt .001 -or (!$iso -and [Math]::Abs($shift.X+$shift.W-$z.X) -gt .001)){throw 'Shift largo no ocupa espacio de tecla ausente'}
 $ids=@($caps | ForEach-Object {$_.Id})
 if(@($ids | Select-Object -Unique).Count -ne $ids.Count){throw "Identidad física de teclado duplicada: $mode"}
 for($i=0;$i -lt $caps.Count;$i++){for($j=$i+1;$j -lt $caps.Count;$j++){
  $a=$caps[$i];$b=$caps[$j]
  if($a.X -lt $b.X+$b.W-0.001 -and $a.X+$a.W -gt $b.X+0.001 -and $a.Y -lt $b.Y+$b.H-0.001 -and $a.Y+$a.H -gt $b.Y+0.001){throw "Teclas solapadas modo=$mode : $($a.Name) / $($b.Name)"}
 }}
 $numeric=@($caps | Where-Object {$_.Scan -eq 28 -and $_.Extended})
 if(($mode -in @(0,3) -and $numeric.Count) -or ($mode -in @(1,2) -and $numeric.Count -ne 1)){throw 'Distribución numérica incorrecta'}
}
}
if([ClassicKeyboard]::Token(28,$true) -eq [ClassicKeyboard]::Token(28,$false)){throw 'Intro numérico y principal se confunden'}
Write-Output 'Teclado: ocho variantes en desplegable (cuatro distribuciones con/sin tecla ISO), columna derecha verificada, Shift largo sin huecos, sin solapamientos ni identidades duplicadas.'

# Manual confirmation is reversible and remains independent of detected key presses.
$manual=[Collections.Generic.HashSet[string]]::new()
$id=[ClassicKeyboard]::Token(55,$true)
if(![ClassicKeyboard]::ToggleManual($manual,$id) -or !$manual.Contains($id)){throw 'No marca tecla manual'}
if([ClassicKeyboard]::ToggleManual($manual,$id) -or $manual.Count){throw 'No desmarca tecla manual'}
if([ClassicKeyboard]::EventToken(0,$false,44) -ne $id -or [ClassicKeyboard]::EventToken(55,$false,106) -eq $id){throw 'Impr Pant se confunde con multiplicación numérica'}
foreach($size in @(@(1366,600),@(700,320))) {
 $caps=[ClassicKeyboard]::BuildSelection(7);$unit=[ClassicKeyboard]::Unit($caps,$size[0],$size[1])
 foreach($key in $caps){$r=[ClassicKeyboard]::Bounds($key,$unit);$point=[Drawing.Point]::new([int]($r.X+$r.Width/2),[int]($r.Y+$r.Height/2));$hit=[ClassicKeyboard]::Hit($caps,$size[0],$size[1],$point);if($null -eq $hit -or $hit.Id -ne $key.Id){throw 'Clic no corresponde a tecla dibujada'}}
 if($null -ne [ClassicKeyboard]::Hit($caps,$size[0],$size[1],[Drawing.Point]::new(0,0))){throw 'Margen marcado como tecla'}
}
Write-Output 'Teclado: clic reversible, geometría compartida y normalización de Impr Pant correctos.'

# Single-list automatic credits: one external socket, one retained result; internal functions and hub children do not multiply counts.
$context=[AuditContext]::new();$context.Ports=[AuditPort[]]@([AuditPort]@{Label='USB-A 1';Kind='USB-A'},[AuditPort]@{Label='USB-A 2';Kind='USB-A'},[AuditPort]@{Label='USB-A 3';Kind='USB-A'},[AuditPort]@{Label='USB-C 1';Kind='USB-C'})
$state=[PortAuditState]::FromContext($context);$live=[Collections.Generic.List[PortConnection]]::new()
foreach($key in @('physical-a','physical-b','physical-c')) {$c=[PortConnection]::new($key,'USB','Periférico','Comunicación externa',$true);$c.LocationKey='loc-'+$key;$c.StableSocket=$true;$c.SocketKind='USB-A';$live.Add($c)}
$state.Observe($live);if($state.VerifiedCount -ne 3){throw 'Las conexiones externas ya ocupadas no se verifican automáticamente'}
$state.Observe($live);if($state.VerifiedCount -ne 3){throw 'Sondeos repetidos consumen tomas pendientes'}
$restored=[AuditContext]::new();$restored.Ports=$state.Ports.ToArray();$state=[PortAuditState]::FromContext($restored);$state.Observe($live)
if($state.VerifiedCount -ne 3){throw 'Reabrir la prueba duplica tomas ya verificadas'}
$renamed=[PortConnection]::new('canonical-new','USB','Periférico','Metadatos disponibles',$true);$renamed.LocationKey='loc-physical-a';$renamed.StableSocket=$true;$renamed.SocketKind='USB-A';$changed=[Collections.Generic.List[PortConnection]]::new();$changed.Add($renamed);$state.Observe($changed)
if($state.VerifiedCount -ne 3){throw 'Cambio de metadatos de la misma ubicación duplica puerto'}
$state.Observe([Collections.Generic.List[PortConnection]]::new());$new=[PortConnection]::new('physical-d','USB','Periférico movido','Comunicación externa',$true);$new.SocketKind='USB-C';$new.StableSocket=$true;$changed.Clear();$changed.Add($new);$state.Observe($changed)
if(!$state.Complete){throw 'Nueva inserción distinta no completa el puerto restante'}
$usbNodes=[Collections.Generic.List[UsbSocketNode]]::new()
$usbNodes.Add([UsbSocketNode]@{Instance=1;Parent=0;Id='USB\ROOT_HUB30';Started=$true;Location='root'})
$usbNodes.Add([UsbSocketNode]@{Instance=2;Parent=1;Id='USB\HUB';Started=$true;Removable=$true;Name='Hub externo';Location='USBROOT(0)#USB(3)';Connector=[UsbConnector]@{Known=$true;External=$true;Key='socket-3'}})
$usbNodes.Add([UsbSocketNode]@{Instance=3;Parent=2;Id='USB\MOUSE';Started=$true;Removable=$true;Name='Ratón';Location='USBROOT(0)#USB(3)#USB(1)'})
$usbNodes.Add([UsbSocketNode]@{Instance=4;Parent=2;Id='USB\KEYBOARD';Started=$true;Removable=$true;Name='Teclado';Location='USBROOT(0)#USB(3)#USB(2)'})
$usbNodes.Add([UsbSocketNode]@{Instance=5;Parent=1;Id='USB\BT';Started=$true;Removable=$true;Name='Generic Bluetooth Radio';Location='USBROOT(0)#USB(8)';Connector=[UsbConnector]@{Known=$true;External=$false;Key='internal'}})
$grouped=[UsbSocketRules]::Group($usbNodes)
if($grouped.Count -ne 1){throw 'Hub externo o Bluetooth interno contabilizados como varias tomas del equipo'}
if([UsbSocketRules]::Canonical([string[]]@('hub-b|2','hub-a|1')) -ne [UsbSocketRules]::Canonical([string[]]@('hub-a|1','hub-b|2'))){throw 'Puertos compañeros USB 2/3 no comparten identidad canónica'}
Write-Output 'Lista única: créditos iniciales, inserciones, reapertura, ubicaciones estables, hubs, internos y compañeros USB comprobados.'
if([UsbConnectorNative]::ConnectorIoctl -ne 0x220458){throw 'El lector de propiedades USB utiliza un IOCTL distinto de la consulta de metadatos'}

# Optional components are filtered from both menu and guided order. Generic mouse is never a touchpad.
if([OptionalHardwareRules]::Touchpad('Mouse PS/2',2,[string[]]@(),$true,0)){throw 'Ratón genérico identificado como touchpad'}
if([OptionalHardwareRules]::Touchpad('Touch screen',8,[string[]]@('HID_DEVICE_UP:000D_U:0004'),$true,0)){throw 'Pantalla táctil identificada como touchpad'}
if(![OptionalHardwareRules]::Touchpad('HID',2,[string[]]@('HID_DEVICE_UP:000D_U:0005'),$true,0)){throw 'No se reconoce colección HID de touchpad'}
if([OptionalHardwareRules]::Touchpad('Touchpad',7,[string[]]@(),$false,0)){throw 'Se admite dispositivo histórico ausente'}
$desktop=[AuditContext]::new();$desktop.Device='Sobremesa';$desktop.Optional=[OptionalHardwareData]@{Touchpad=$false;Battery=$false;ExternalPower=$true}
$available=[ComponentInfo]::Available($desktop);if(@($available | Where-Object {$_.Key -in @('touchpad','battery')}).Count){throw 'Sobremesa sin componentes recibe pruebas opcionales'}
$desktop.Optional.Touchpad=$true;$available=[ComponentInfo]::Available($desktop)
if(!@($available | Where-Object {$_.Key -eq 'touchpad'}).Count){throw 'Touchpad externo de sobremesa descartado por tipo de equipo'}
$desktop.Optional.Touchpad=$false;$desktop.Device='Mini PC';$desktop.Optional.ExternalPower=$null;$available=[ComponentInfo]::Available($desktop)
$power=@($available | Where-Object {$_.Key -eq 'battery'})
if($power.Count -ne 1 -or $power[0].Name -notmatch '^Cargador'){throw 'Mini sin batería no conserva sólo la prueba de fuente externa'}
$desktop.Device='Portátil';$desktop.Optional.Battery=$true;$desktop.Optional.Touchpad=$true
if([ComponentInfo]::Available($desktop).Length -ne [ComponentInfo]::All.Length){throw 'Portátil con todos los componentes pierde pruebas'}
$desktop.Device='Sobremesa';$desktop.Optional.Battery=$false;$desktop.Optional.PowerOverride=$true
if(!@([ComponentInfo]::Available($desktop) | Where-Object {$_.Key -eq 'battery'}).Count){throw 'Corrección manual de fuente externa no se respeta'}
Write-Output 'Opcionales: sobremesa sin periféricos, touchpad externo, mini con fuente y portátil con batería filtrados correctamente.'

# Inventory edits are explicit, bounded and do not manufacture PASS for added sockets.
$editedState=New-Object PortAuditState
$editedState.Ports.Add([AuditPort]@{Label='HDMI 1';Kind='HDMI';Verified=$true;Socket='HDMI:test';Evidence='Manual'})
$editedState.Ports.Add([AuditPort]@{Label='DisplayPort 1';Kind='DisplayPort'})
$editedCounts=New-Object 'Collections.Generic.Dictionary[string,int]'
$editedCounts.Add('HDMI',1);$editedCounts.Add('DisplayPort',0);$editedCounts.Add('USB-A',1)
$editedState.EditInventory($editedCounts)
if($editedState.Ports.Count -ne 2 -or !$editedState.Ports[0].Verified -or $editedState.Ports[1].Verified -or !$editedState.InventoryEdited){throw 'Inventario corregido no conserva pruebas/pending'}
$editedCounts['USB-A']=33;$rejected=$false
try {$editedState.EditInventory($editedCounts)} catch {$rejected=$true}
if(!$rejected -or $editedState.Ports.Count -ne 2){throw 'Inventario inválido no se rechazó atómicamente'}
Write-Output 'Edición de inventario: conserva comprobaciones, retira puertos, deja nuevos pendientes y rechaza cantidades inválidas.'

# New insertion-only mode: no declared inventory, baseline first, stable socket identities only.
$discoveryContext=[AuditContext]::new();$discoveryContext.PortDiscoveryOnly=$true
$discoveryContext.Ports=@([AuditPort]@{Label='HDMI 1';Kind='HDMI';Verified=$false})
$discovery=[PortAuditState]::FromContext($discoveryContext)
if($discovery.Ports.Count-ne 0){throw 'Se copió inventario propuesto a descubrimiento'}
function Discovery-Connection($key,$location,$kind='USB',$shape='USB-A',$stable=$true) {
 $c=[PortConnection]::new($key,$kind,'Dispositivo distinto','Comunicación detectada',$true)
 $c.LocationKey=$location;$c.SocketKind=$shape;$c.StableSocket=$stable;return $c
}
function Observe-Discovery($state,$connections) {
 $list=[Collections.Generic.List[PortConnection]]::new();foreach($c in $connections){$list.Add($c)};$state.Observe($list)
}
$occupied=Discovery-Connection 'USB:canonical-a' 'USB:location-a'
Observe-Discovery $discovery @($occupied)
if(!$discovery.BaselineReady -or $discovery.Ports.Count-ne 0){throw 'Se contó conexión inicial sin inserción'}
Observe-Discovery $discovery @();Observe-Discovery $discovery @($occupied)
if($discovery.Ports.Count-ne 1 -or !$discovery.Ports[0].Verified -or !$discovery.Ports[0].StableSocket){throw 'No se registró primera inserción'}
Observe-Discovery $discovery @();$otherDevice=Discovery-Connection 'USB:canonical-a' 'USB:location-a';$otherDevice.Name='Otro pendrive/ratón/teclado'
Observe-Discovery $discovery @($otherDevice)
if($discovery.Ports.Count-ne 1){throw 'Otro dispositivo en misma toma duplica registro'}
Observe-Discovery $discovery @();$newAlias=Discovery-Connection 'USB:new-alias' 'USB:location-a';Observe-Discovery $discovery @($newAlias)
if($discovery.Ports.Count-ne 1){throw 'Alias nuevo misma ubicación duplica registro'}
Observe-Discovery $discovery @();$secondSocket=Discovery-Connection 'USB:canonical-b' 'USB:location-b' 'USB' 'USB-C';Observe-Discovery $discovery @($secondSocket)
if($discovery.Ports.Count-ne 2){throw 'Mismo periférico en otra toma no suma'}
Observe-Discovery $discovery @();$ambiguous=Discovery-Connection 'USB:device-instance' $null 'USB' $null $false;Observe-Discovery $discovery @($ambiguous)
if($discovery.Ports.Count-ne 2 -or $discovery.UnidentifiedCount-ne 1){throw 'Se contó identidad no estable'}
$resumeContext=[AuditContext]::new();$resumeContext.PortDiscoveryOnly=$true;$resumeContext.Ports=$discovery.Ports.ToArray()
$resumed=[PortAuditState]::FromContext($resumeContext);Observe-Discovery $resumed @();Observe-Discovery $resumed @($occupied)
if($resumed.Ports.Count-ne 2){throw 'Reabrir y reinsertar pierde deduplicación'}
$invalid=[Collections.Generic.Dictionary[string,int]]::new();$invalid.Add('HDMI',9);$rejected=$false
try {$resumed.EditInventory($invalid)}catch{$rejected=$true}
if(!$rejected -or $resumed.Ports.Count-ne 2){throw 'Edición manual creó puertos sin inserción'}
Write-Output 'Descubrimiento: vacío inicial, línea base, reinserciones, otros dispositivos, alias, tomas distintas, ambigüedad y reapertura comprobados.'

# Model capacity and repeated insertions: three different USB-A sockets, never a fourth.
$model=[AuditContext]::new();$model.Ports=[AuditPort[]]@(1..3 | ForEach-Object {[AuditPort]@{Kind='USB-A';Label=('USB-A '+$_)}})
$state=[PortAuditState]::FromContext($model)
$connections=[Collections.Generic.List[PortConnection]]::new()
foreach($n in 1..4){$socket=[PortConnection]::new(('socket-'+$n),'USB','Periférico','Comunicación',$true);$socket.StableSocket=$true;$socket.SocketKind='USB-A';$socket.LocationKey='loc-'+$n;$connections.Clear();$connections.Add($socket);$state.Observe($connections);$state.Observe($connections);if($state.VerifiedCount -ne [Math]::Min($n,3)){throw 'Identidad repetida o capacidad del modelo incumplida'}}
if($state.Ports.Count -ne 3 -or !$state.Complete){throw 'Se añadieron conectores fuera del modelo'}
# A manual pending choice survives a monitor restart until the connector is removed.
$state.Ports[0].Verified=$false;$model.Ports=$state.Ports.ToArray();$state=[PortAuditState]::FromContext($model)
$c=[PortConnection]::new('socket-1','USB','Otro periférico','Comunicación',$true);$c.StableSocket=$true;$c.SocketKind='USB-A';$c.LocationKey='loc-1';$connections.Clear();$connections.Add($c);$state.Observe($connections)
if($state.VerifiedCount -ne 2){throw 'Se perdió desmarcado manual al reiniciar monitor'}
$state.Observe([Collections.Generic.List[PortConnection]]::new());$state.Observe($connections)
if($state.VerifiedCount -ne 3){throw 'Reconexión tras desmarcado no restaura el check'}
Write-Output 'Modelo: capacidad máxima, tres tomas distintas, reinserciones sin duplicados y desmarcado manual preservado.'

# Pure GPU benchmark rules: no actual GPU activation in this regression suite.
if([GpuSamples]::LimitSeconds -ne 30 -or [GpuSamples]::Width -ne 1280 -or [GpuSamples]::Height -ne 720){throw 'Perfil GPU no acotado'}
$gpuStats=[GpuSamples]::new();$gpuStats.Add(10);$gpuStats.Add(20);$gpuStats.Add(-1);$gpuStats.Add([double]::NaN)
$summary=$gpuStats.Summary(.03)
if($gpuStats.Times.Count -ne 2 -or $summary -notmatch 'FPS medios: 66.67' -or $summary -notmatch 'P95: 20.00'){throw 'Estadísticas GPU incorrectas'}
$emptyStats=[GpuSamples]::new();if($emptyStats.Summary(1) -notmatch 'Sin fotogramas'){throw 'GPU sin frames presenta rendimiento'}
if([Runtime.InteropServices.Marshal]::SizeOf([type][GpuNative+AdapterDesc]) -ne $(if([IntPtr]::Size -eq 8){312}else{296})){throw 'ABI DXGI AdapterDesc incorrecta'}
if([Runtime.InteropServices.Marshal]::SizeOf([type][GpuNative+SwapDesc]) -ne $(if([IntPtr]::Size -eq 8){72}else{60})){throw 'ABI DXGI SwapDesc incorrecta'}
Write-Output 'GPU: máximo 30 s, perfil fijo, estadísticas válidas/sin frames y ABI DXGI correctos. Falta prueba física D3D11.'

$igpu=[AuditGpu]::new();$igpu.Name='GPU A';$igpu.Integrated=$true
$dgpu=[AuditGpu]::new();$dgpu.Name='GPU B';$dgpu.Integrated=$false
$unknownGpu=[AuditGpu]::new();$unknownGpu.Name='GPU C'
if($igpu.ToString() -notmatch '^Integrada' -or $dgpu.ToString() -notmatch '^Dedicada' -or $unknownGpu.ToString() -notmatch '^Tipo no publicado'){throw 'GPU deduce tipo sin dato publicado'}
Write-Output 'GPU: integrada/dedicada/desconocida conservan clasificación publicada y nombre.'

# Credentials and transient WLAN XML: no hardware/network access.
$previousLog=[AuditTestLog]::PathName;$tmp=Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory((Join-Path $tmp 'snapshoot'));[AuditTestLog]::PathName=Join-Path $tmp 'snapshoot/test.log'
try {
 $credential=[HotspotCredentials]::new();$credential.Ssid='Auditoria & móvil';$credential.Password='Secret&<12345'
 [HotspotStore]::Save($credential);$loaded=[HotspotStore]::Load()
 if($loaded.Ssid -ne $credential.Ssid -or $loaded.Password -ne $credential.Password){throw 'Credenciales no sobreviven a reapertura'}
 if([Text.Encoding]::UTF8.GetString([IO.File]::ReadAllBytes((Join-Path $tmp 'wifi_auditoria.enc'))).Contains($credential.Password)){throw 'Contraseña guardada en claro'}
 [xml]$profile=[WifiAutoTest]::Profile($loaded)
 if($profile.WLANProfile.MSM.security.sharedKey.keyMaterial -ne $credential.Password -or $profile.WLANProfile.connectionMode -ne 'manual'){throw 'Perfil temporal invalido/escape XML roto'}
 $credential.Password='';[HotspotStore]::Save($credential);if(([HotspotStore]::Load()).Password -ne ''){throw 'No renueva contraseña'}
 [HotspotStore]::Delete();if($null -ne [HotspotStore]::Load()){throw 'No borra credenciales'}
 $types=[WifiAutoTest].Assembly
 $iface=$types.GetType('WifiAutoTest+Interface');$network=$types.GetType('WifiAutoTest+Network')
 if([Runtime.InteropServices.Marshal]::SizeOf([type]$iface) -ne 532 -or [Runtime.InteropServices.Marshal]::SizeOf([type]$network) -ne 628){throw 'ABI WLAN incorrecta'}
} finally {[AuditTestLog]::PathName=$previousLog;[IO.Directory]::Delete($tmp,$true)}
Write-Output 'Automatización: credenciales portátiles, cifrado, renovación/borrado, perfil temporal XML y ABI WLAN correctos. Falta hardware Windows.'

if(![AdvancedChecks]::ValidResult('OK (automático)')){throw 'No admite resultado automático'}
function Get-CimInstance {param($ClassName,$OperationTimeoutSec) [pscustomobject]@{InterfaceType='USB';PNPDeviceID='USBSTOR\X';MediaType='Fixed';SerialNumber='BRIDGE'}}
function Get-PhysicalDisk {
 @([pscustomobject]@{FriendlyName='InternalOnly';SerialNumber='INTERNAL';BusType=17;HealthStatus='Healthy'},
 [pscustomobject]@{FriendlyName='UsbNumeric';SerialNumber='USB';BusType=7;HealthStatus='Healthy'},
 [pscustomobject]@{FriendlyName='SdCard';SerialNumber='SD';BusType='SD';HealthStatus='Healthy'},
 [pscustomobject]@{FriendlyName='UsbBridge';SerialNumber='BRIDGE';BusType='SCSI';HealthStatus='Healthy'})
}
function Get-StorageReliabilityCounter {param([Parameter(ValueFromPipeline=$true)]$disk)process{[pscustomobject]@{Wear=10}}}
$diskOutput=Invoke-Expression ([StorageAudit]::Command) | Out-String
if($diskOutput -notmatch 'InternalOnly' -or $diskOutput -match 'UsbNumeric|SdCard|UsbBridge'){throw 'Diagnóstico incluye almacenamiento externo'}
$decisionJson='{"version":1,"serial":"T","test_results":[{"version":1,"test":"wifi","verdict":"OK","method":"automatic","evidence":"enlace","recorded_utc":"2026-12-12T12:00:00Z"}]}'
$decisionContext=[AuditContext]::ParseBase64([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($decisionJson)))
if($decisionContext.TestResults[0].Method -ne 'automatic'){throw 'Contexto pierde origen de prueba'}
Write-Output 'Resultados automáticos preservados; discos excluyen USB numérico, SD y puentes USB/SCSI.'

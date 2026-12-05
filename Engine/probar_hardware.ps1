# Validación de compilación y separación estéreo; no abre ventanas ni activa cámara/red.
$ErrorActionPreference='Stop'
if ($env:OS -ne 'Windows_NT') {throw 'Esta prueba de compilación requiere Windows PowerShell 5.1 en Windows.'}
$root=Split-Path $PSScriptRoot -Parent
Add-Type -AssemblyName System.Windows.Forms,System.Drawing,System.Management
Add-Type -Path (Join-Path $root 'Scripts/hardware_tests.cs') -ReferencedAssemblies System,System.Windows.Forms,System.Drawing,System.Management,System.Core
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

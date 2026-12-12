# Pruebas sin Pester ni hardware: no abre ventanas ni ejecuta ping/apagado.
$ErrorActionPreference='Stop'
$script:passed=0
function Check($condition,$name) {
    if (!$condition) {throw "FALLO: $name"}
    $script:passed++;Write-Output "OK: $name"
}
foreach ($file in @('sn.ps1','recopilar.ps1','interfaz.ps1','capturas.ps1','diagnostico.ps1','firmware.ps1','video.ps1','perfiles.ps1','modelos.ps1','red_puertos.ps1','smart.ps1','pruebas_hardware.ps1','cargar_motor.ps1','recolector_proceso.ps1','trabajador_aislado.ps1','comprobar_activacion.ps1','probar.ps1')) {
    $tokens=$null;$errors=$null
    [void][System.Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot $file),[ref]$tokens,[ref]$errors)
    Check ($errors.Count -eq 0) "Sintaxis $file"
}
. (Join-Path $PSScriptRoot 'recopilar.ps1')
$catalog=Get-Content (Join-Path $PSScriptRoot 'catalogos.json') -Raw -Encoding UTF8 | ConvertFrom-Json
Check (($catalog.ports[0..4] -join ',') -eq 'USB-A,USB-C,HDMI,Audio,RJ45') 'Prioridad del catálogo'
$os=[pscustomobject]@{Caption='Microsoft Windows 11 Pro'}
$product=[pscustomobject]@{Name='Windows Professional';LicenseFamily='Professional';LicenseStatus=5;PartialProductKey='3V66T';Description='Windows, RETAIL channel'}
$service=[pscustomobject]@{OA3xOriginalProductKey='';OA3xOriginalProductKeyDescription=''}
$rows=@(Get-LicenseRows $os @($product) $service 'VK7JG-NPHTM-C97JM-9MPGT-3V66T' $catalog 'Professional')
Check ($rows[0].Value -match 'SIN ACTIVAR' -and $rows[0].Tone -eq 'warning') 'No confundir clave instalada con activación'
Check (!(($rows.Value -join ' ') -match 'VK7JG-NPHTM')) 'No mostrar completa una clave genérica'
$wrong=[pscustomobject]@{LicenseFamily='Core';LicenseStatus=1;PartialProductKey='ABCDE';Description='Windows, OEM_DM channel'}
$rows=@(Get-LicenseRows $os @($wrong) $service '' $catalog 'Professional')
Check ($rows[0].Value -notmatch '\| ACTIVADO$') 'No tomar activación de otra edición Windows'
$reg='ABCDE-12345-FGHIJ-67890-KLMNO';$oem='PQRST-12345-UVWXY-67890-ZABCD'
$product.PartialProductKey='KLMNO';$product.LicenseStatus=1;$service.OA3xOriginalProductKey=$oem
$rows=@(Get-LicenseRows $os @($product) $service $reg $catalog 'Professional')
Check (@($rows | Where-Object {$_.Editable}).Count -eq 1) 'Etiqueta manual sólo en registro instalado distinto de OEM'
$product.PartialProductKey='ZABCD'
$rows=@(Get-LicenseRows $os @($product) $service $reg $catalog 'Professional')
Check (@($rows | Where-Object {$_.Label -eq 'INSTALADA'}).Count -eq 0) 'OEM coincidente simplifica la instalada'
Check (@($rows | Where-Object {$_.Editable}).Count -eq 0) 'OEM no admite etiqueta de registro'
$service.OA3xOriginalProductKey='PQRST-12345-UVWXY-67890-KLMNO';$product.PartialProductKey='KLMNO'
$rows=@(Get-LicenseRows $os @($product) $service $reg $catalog 'Professional')
Check (($rows.Value -join ' ') -match 'ambigua') 'No decidir origen cuando coinciden ambos sufijos'
$static=[pscustomobject]@{Capabilities=0;DesignedCapacity=50000};$full=[pscustomobject]@{FullChargedCapacity=40000}
Check ((Health $static $full) -eq '80 %') 'Salud basada en máxima/diseño, independiente de carga'
$static.Capabilities=0x40000000
Check ((Health $static $full) -eq 'N/D') 'No interpretar capacidad relativa como absoluta'
function Read-VideoTargets {return @()}
function Query($class,$namespace='root/cimv2',$filter='') {return $script:fixtures[$class]}
$script:fixtures=@{'Win32_Battery'=@()}
$result=Get-AuditData 'Bateria' $catalog
Check ($result.Rows.Count -eq 0) 'Ocultar batería ausente'
$script:fixtures=@{'Win32_PnPEntity'=@(
    [pscustomobject]@{Name='Integrated Camera';PNPClass='Camera';PNPDeviceID='CAM1';ConfigManagerErrorCode=0},
    [pscustomobject]@{Name='Scanner';PNPClass='Image';PNPDeviceID='SCAN1';ConfigManagerErrorCode=0},
    [pscustomobject]@{Name='IR Camera';PNPClass='Camera';PNPDeviceID='CAM2';ConfigManagerErrorCode=22})}
$result=Get-AuditData 'Webcam' $catalog
Check ($result.Rows.Count -eq 2) 'Excluir escáner de webcams'
Check ($result.Rows[1].Value -match 'Deshabilitada') 'Distinguir cámara deshabilitada'
$script:fixtures=@{'Win32_PortConnector'=@(
    [pscustomobject]@{ExternalReferenceDesignator='Rear USB 1';PortType=16;Tag='P1'},
    [pscustomobject]@{ExternalReferenceDesignator='Rear USB 1';PortType=16;Tag='P1'},
    [pscustomobject]@{ExternalReferenceDesignator='USB-C';PortType=16;Tag='P2'},
    [pscustomobject]@{ExternalReferenceDesignator='Internal USB header';PortType=16;Tag='P3'})}
$result=Get-AuditData 'Puertos' $catalog
Check ($result.Meta.Counts['USB-A'] -eq 1 -and $result.Meta.Counts['USB-C'] -eq 1) 'USB desconocido como A, sin duplicados ni internos'
$script:fixtures=@{'Win32_PhysicalMemory'=@(
    [pscustomobject]@{Capacity=8589934592;SMBIOSMemoryType=26;ConfiguredClockSpeed=3200;Manufacturer='Kingston';PartNumber='DEMO'})}
$result=Get-AuditData 'RAM' $catalog
Check ($result.Rows[1].Value -match '8 GB \| DDR4 \| 3200 MHz') 'RAM numerada en una línea con tuberías'
$script:fixtures=@{'Win32_DiskDrive'=@([pscustomobject]@{Index=0;Model='Disk';SerialNumber='123';Size=512000000000});'MSFT_PhysicalDisk'=@([pscustomobject]@{DeviceId='0';FriendlyName='Disk';SerialNumber='123';MediaType='SSD'})}
$result=Get-AuditData 'Discos' $catalog
Check ($result.Rows[0].Value -match '^SSD \| Disk \| 512 GB') 'SSD textual sin conversión a Int32'
$script:fixtures=@{
 'Win32_Battery'=@([pscustomobject]@{PNPDeviceID='ACPI/BAT/A';EstimatedChargeRemaining=0},[pscustomobject]@{PNPDeviceID='ACPI/BAT/B';EstimatedChargeRemaining=90})
 'BatteryStatus'=@([pscustomobject]@{InstanceName='ACPI/BAT/B_0';Charging=$true;PowerOnline=$true;RemainingCapacity=36000;Voltage=12000;ChargeRate=18000},[pscustomobject]@{InstanceName='ACPI/BAT/A_0';Discharging=$true;PowerOnline=$false;RemainingCapacity=0;Voltage=12000;DischargeRate=12000})
 'BatteryStaticData'=@([pscustomobject]@{InstanceName='ACPI/BAT/A_0';Capabilities=0;DesignedCapacity=50000},[pscustomobject]@{InstanceName='ACPI/BAT/B_0';Capabilities=0;DesignedCapacity=50000})
 'BatteryFullChargedCapacity'=@([pscustomobject]@{InstanceName='ACPI/BAT/A_0';FullChargedCapacity=30000},[pscustomobject]@{InstanceName='ACPI/BAT/B_0';FullChargedCapacity=40000})
}
$result=Get-AuditData 'Bateria' $catalog
Check ($result.Rows[0].Value -match 'Carga: 0 %.*60 %') 'Batería al 0 % conserva salud calculada'
Check (($result.Rows | Where-Object Label -eq 'BAT 1 ESTADO').Value -match 'Descargando') 'Asociar telemetría por identidad y no por orden'
Check (($result.Rows | Where-Object Label -eq 'BAT 1 CAPACIDAD').Value -match 'Restante: 0 Wh') 'Capacidad restante cero es válida'
# Cargar sólo funciones de estado de la UI, sin abrir WinForms ni iniciar consultas.
$tokens=$null;$errors=$null
$ast=[System.Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot 'interfaz.ps1'),[ref]$tokens,[ref]$errors)
$functions=$ast.FindAll({param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -in 'Ports','Set-Ports','Display-Text'},$false)
foreach ($fn in $functions) {. ([scriptblock]::Create($fn.Extent.Text))}
$script:catalog=$catalog;$script:counts=@{};$script:portKeys=@{};$script:checks=@{};$script:customPorts=@();$script:reviewed=$false
Set-Ports @{'USB-A'=2;'HDMI'=1} $false
Check (@($script:checks.Values | Where-Object {$_}).Count -eq 0) 'Puertos inicialmente pendientes de prueba'
$script:checks.Remove('USB-A|1')
Set-Ports @{'USB-A'=2;'HDMI'=2}
Check (!$script:checks.ContainsKey('USB-A|1') -and !$script:checks['HDMI|2']) 'Conservar desmarcados y mantener nuevos pendientes'
Set-Ports @{'USB-A'=1} $true $true
Check ($script:checks.Count -eq 0) 'Desmarcado explícito de todos los checks'
$script:customLabel='CMAR';$script:customLabelKey='ABC'
$row=Row 'CLAVE REGISTRO' 'ABC' 'normal' $true
Check ((Display-Text $row) -eq 'CLAVE CMAR: ABC' -and $row.Label -eq 'CLAVE REGISTRO') 'Anotación manual sin modificar datos originales'
# La geometría se prueba con métricas de fuente simuladas (sin GDI/WinForms).
$functions=$ast.FindAll({param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -in 'Get-OptionalHardware','Device','Lines','Observe-Charger','Charger-Row','Convert-LiveBatteryRows','Measure-Text','Port-Lines','Port-Icon','Port-Display','Rect','Layout'},$false)
foreach ($fn in $functions) {. ([scriptblock]::Create($fn.Extent.Text))}
function Font($size,$bold=$true) {
 $object=[pscustomobject]@{Size=$size}
 $object | Add-Member -MemberType ScriptMethod -Name GetHeight -Value {param($g) return $this.Size*1.2}
 $object | Add-Member -MemberType ScriptMethod -Name Dispose -Value {}
 return $object
}
function Measure-Text($g,$value,$size) {return ([string]$value).Length*$size*.55+4}
$script:data=@{
 Equipo=(Result 'Equipo' @((Row 'MARCA' 'DEMO'),(Row 'MODELO' 'MODELO')) @{Portable=$false})
 Licencia=(Result 'Licencia' @((Row 'WINDOWS' '11 Pro | SIN ACTIVAR')))
 Bateria=(Result 'Bateria' @())
 Webcam=(Result 'Webcam' @())
 RAM=(Result 'RAM' @((Row 'RAM TOTAL' '16 GB'),(Row 'RAM 1' '16 GB | DDR4 | 3200 MHz')))
 Discos=(Result 'Discos' @((Row 'DISCO 1' 'SSD | 512 GB | SN: DEMO')))
}
$script:customLabel='';$script:customLabelKey=''
Set-Ports @{'USB-A'=2;'HDMI'=1} $false
$area=Rect 16 120 1000 500
$initial=Layout $null 16 $area @{} $false
$grown=Layout $null 16 $area @{'RAM'=4} $false
Check ($initial.Fits -and $grown.Fits) 'Distribución en una pantalla con conectores'
$old=($initial.Blocks | Where-Object {$_.Names -contains 'RAM'}).Rect.Height
$new=($grown.Blocks | Where-Object {$_.Names -contains 'RAM'}).Rect.Height
Check ($new -ge $old -and $grown.Groups.RAM.LineH -gt $initial.Groups.RAM.LineH) 'RAM aumenta la letra aprovechando el espacio del recuadro'
Check ($grown.Groups.Discos.Size -eq $initial.Groups.Discos.Size) 'Aumentar RAM no reduce el texto de discos'
$fn=$ast.Find({param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Apply-FullScreen'},$false)
. ([scriptblock]::Create($fn.Extent.Text))
$window=[pscustomobject]@{WindowState='Maximized';FormBorderStyle='Sizable';StartPosition='CenterScreen';Bounds=$null}
$bounds=Rect 1920 0 1920 1080
Apply-FullScreen $window $bounds
Check ($window.Bounds -eq $bounds -and $window.WindowState -eq 'Normal' -and $window.FormBorderStyle -eq 'None') 'Pantalla completa mediante Bounds público, sin propiedad protegida'
. (Join-Path $PSScriptRoot 'capturas.ps1')
$date=[DateTime]::new(2026,12,1,23,20,45,123)
Check ((Get-SnapshotName 'ABC123' $date) -eq 'ABC123_2026-12-01_23-20-45_123.png') 'Captura usa SN y fecha/hora de la foto'
Check ((Get-SnapshotName 'A/B:C*?' $date) -eq 'A_B_C___2026-12-01_23-20-45_123.png') 'Limpiar caracteres no válidos del SN para Windows'
Check ((Get-SnapshotName 'N/D' $date) -match '^SN_NO_DISPONIBLE_') 'Captura sin SN usa nombre explícito'
Check (Is-UsbDisk ([pscustomobject]@{InterfaceType='USB'}) @() @()) 'Excluir pendrive por interfaz USB'
Check (Is-UsbDisk ([pscustomobject]@{Index=2;InterfaceType='SCSI'}) @([pscustomobject]@{Number=2;BusType=7}) @()) 'Excluir SSD USB/UASP por BusType'
Check (!(Is-UsbDisk ([pscustomobject]@{Index=0;Model='Disco USB de nombre comercial';InterfaceType='SCSI'}) @() @())) 'No excluir disco por nombre o conexión desconocida'
$script:fixtures=@{'Win32_DiskDrive'=@([pscustomobject]@{Index=0;InterfaceType='USB';Model='Flash';Size=64000000000},[pscustomobject]@{Index=1;InterfaceType='SCSI';Model='Internal';Size=512000000000})}
$result=Get-AuditData 'Discos' $catalog
Check (@($result.Rows | Where-Object {$_.Label -match '^DISCO [0-9]+$'}).Count -eq 1 -and $result.Rows[0].Label -eq 'DISCO 1' -and $result.Rows[0].Value -match 'Internal') 'Renumerar discos tras excluir almacenamiento USB'
$tokens=$null;$errors=$null
$firmwareAst=[System.Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot 'firmware.ps1'),[ref]$tokens,[ref]$errors)
$bridge=$firmwareAst.Find({param($node) $node -is [System.Management.Automation.Language.StringConstantExpressionAst] -and $node.Value.Contains('public static class AuditFirmwareRead')},$true)
Add-Type -TypeDefinition $bridge.Value
Check ($null -ne ('AuditFirmwareRead' -as [type])) 'Puente nativo compila sin ejecutar la API Windows'
function Fake-Msdm($key='ABCDE-12345-FGHIJ-67890-KLMNO') {
    $raw=New-Object byte[] (56+$key.Length)
    [Text.Encoding]::ASCII.GetBytes('MSDM').CopyTo($raw,0)
    [BitConverter]::GetBytes([uint32]$raw.Length).CopyTo($raw,4)
    $raw[8]=1
    [BitConverter]::GetBytes([uint32]1).CopyTo($raw,36)
    [BitConverter]::GetBytes([uint32]1).CopyTo($raw,44)
    [BitConverter]::GetBytes([uint32]$key.Length).CopyTo($raw,52)
    [Text.Encoding]::ASCII.GetBytes($key).CopyTo($raw,56)
    $sum=0;foreach ($value in $raw) {$sum=($sum+$value) -band 255};$raw[9]=(256-$sum) -band 255
    return ,$raw
}
$key='ABCDE-12345-FGHIJ-67890-KLMNO'
$script:fakeMsdm=Fake-Msdm
Check ((Convert-MsdmKey $script:fakeMsdm) -eq $key) 'MSDM válida recupera clave con checksum correcto'
$bad=Fake-Msdm;$bad[60]=$bad[60] -bxor 1
$rejected=$false;try {[void](Convert-MsdmKey $bad)} catch {$rejected=$true}
Check $rejected 'No usar MSDM corrupta'
function Read-AcpiMsdm {return ,$script:fakeMsdm}
function Get-CimInstance($Query,$OperationTimeoutSec,$ErrorAction) {
    if ($script:fakeWmi -eq 'error') {throw ('Error WMI '+$key)}
    if ($Query -match 'Description') {throw 'Descripción no disponible'}
    $value='';if ($script:fakeWmi -eq 'key') {$value=$key}
    return [pscustomobject]@{OA3xOriginalProductKey=$value}
}
$script:fakeWmi='empty'
$oem=Get-OemFirmware
Check ($oem.Key -eq $key -and $oem.Source -eq 'ACPI/MSDM' -and $oem.WmiState -eq 'empty') 'OEM vacía en WMI usa lectura nativa'
$script:fakeWmi='key'
$oem=Get-OemFirmware
Check ($oem.Key -eq $key -and $oem.Source -eq 'WMI') 'Fallo de descripción no descarta la clave'
$logFolder=Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid().ToString('N'))
try {
    $logPath=Initialize-AuditLog $logFolder
    $script:fakeWmi='error';$oem=Get-OemFirmware
    Check ($oem.Source -eq 'ACPI/MSDM' -and $oem.WmiState -eq 'error') 'Error de WMI se registra y se recupera con MSDM'
    $contents=[IO.File]::ReadAllText($logPath)
    Check ($contents.Contains('OEM-WMI') -and $contents.Contains('[CLAVE OCULTA]') -and !$contents.Contains($key)) 'Log técnico sin claves completas'
    $workers=@()
    $workerText=@'
param($helper,$path,$session)
. $helper
Set-AuditLogContext $path $session
for ($i=0;$i -lt 10;$i++) {Write-AuditLog 'parallel' 'diagnóstico concurrente'}
'@
    for ($i=0;$i -lt 4;$i++) {
        $ps=[PowerShell]::Create()
        [void]$ps.AddScript($workerText).AddArgument((Join-Path $PSScriptRoot 'diagnostico.ps1')).AddArgument($logPath).AddArgument($script:AuditSession)
        $workers+=@{PS=$ps;Handle=$ps.BeginInvoke()}
    }
    foreach ($worker in $workers) {[void]$worker.PS.EndInvoke($worker.Handle);$worker.PS.Dispose()}
    $parallel=@([IO.File]::ReadAllLines($logPath) | Where-Object {$_ -match 'stage=parallel'})
    Check ($parallel.Count -eq 40) 'Log compartido conserva diagnósticos de runspaces concurrentes'

    $script:fakeMsdm=$bad;$oem=Get-OemFirmware
    Check (!$oem.Key -and $oem.State -eq 'invalid') 'Tabla inválida conserva diagnóstico y no inventa clave'
} finally {Set-AuditLogContext $null $null;if (Test-Path $logFolder) {Remove-Item $logFolder -Recurse -Force}}
$folder=Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid().ToString('N'))
try {
    $path=Initialize-AuditLog $folder
    $design=[pscustomobject]@{Capabilities=0;DesignedCapacity=54000}
    $maximum=[pscustomobject]@{FullChargedCapacity=57167}
    Check ((Health $design $maximum) -eq '100 %') 'Salud estimada nunca supera 100 %'
    $log=[IO.File]::ReadAllText($path)
    Check ($log.Contains('calculada=') -and $log.Contains('mostrada=100%') -and $log.Contains('57167')) 'Registrar salud calculada y conservar capacidades originales'
    Check ($design.DesignedCapacity -eq 54000 -and $maximum.FullChargedCapacity -eq 57167) 'No alterar datos de batería para limitar la presentación'
} finally {Set-AuditLogContext $null $null;if (Test-Path $folder) {Remove-Item $folder -Recurse -Force}}
if (-not ('AuditVideoNative' -as [type])) {Add-Type -Path (Join-Path $PSScriptRoot 'display_native.cs')}
Check ([Runtime.InteropServices.Marshal]::SizeOf([type][AuditVideoNative+PathInfo]) -eq 72 -and [Runtime.InteropServices.Marshal]::SizeOf([type][AuditVideoNative+ModeInfo]) -eq 64 -and [Runtime.InteropServices.Marshal]::SizeOf([type][AuditVideoNative+TargetName]) -eq 420) 'Estructuras CCD coinciden con ABI de Windows'
$records=@([pscustomobject]@{adapter='GPU';target=1;technology=5;connected=$false;name_valid=$false;connector=-1},[pscustomobject]@{adapter='GPU';target=1;technology=5;connected=$false;name_valid=$false;connector=-1},[pscustomobject]@{adapter='GPU';target=2;technology=0;connected=$false;name_valid=$false;connector=-1},[pscustomobject]@{adapter='GPU';target=3;technology=11;connected=$true;name_valid=$false;connector=-1})
$videoCounts=Get-NativeVideoCounts $records
Check (!$videoCounts.ContainsKey('HDMI') -and !$videoCounts.ContainsKey('VGA')) 'Rutas de vídeo inactivas no se cuentan'
$folder=Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid().ToString('N'));$path=Join-Path $folder 'perfiles_puertos.json'
try {
 $id=Get-PortIdentity 'Dell Inc.' 'Latitude 5420' 'SKU1'
 Save-PortProfile $path $id @{'HDMI'=1;'USB-A'=2} @()
 $profile=Get-PortProfile $path $id
 Check ($profile.counts['HDMI'] -eq 1 -and $profile.counts['USB-A'] -eq 2) 'Guardar y cargar cantidades de perfil'
 Check ($null -eq (Get-PortProfile $path (Get-PortIdentity 'Dell Inc.' 'Latitude 5420' 'SKU2'))) 'No aplicar perfil de otra variante SKU'
 Save-PortProfile $path $id @{'VGA'=1} @()
 Check ((Read-PortProfiles $path).profiles.Count -eq 1 -and (Test-Path ($path+'.bak'))) 'Actualizar perfil sin duplicarlo y conservar copia'
 $text=Get-Content $path -Raw
 Check (!$text.Contains('checks') -and !$text.Contains('serial')) 'No guardar pruebas ni SN de otra unidad'
 [IO.File]::WriteAllText($path,'{broken')
 $failed=$false;try {Save-PortProfile $path $id @{'HDMI'=1} @()} catch {$failed=$true}
 Check ($failed -and [IO.File]::ReadAllText($path) -eq '{broken') 'Conservar archivo de perfiles corrupto para diagnóstico'
} finally {if (Test-Path $folder) {Remove-Item $folder -Recurse -Force}}
Check ($null -eq (Get-PortIdentity 'System manufacturer' 'System Product Name')) 'No crear perfiles genéricos de equipos diferentes'
Check ((Get-VideoModelHints (Get-PortIdentity 'Dell Inc.' 'Latitude 5420'))['HDMI'] -eq 1 -and (Get-VideoModelHints (Get-PortIdentity 'Dell Inc.' 'Latitude 5421')).Count -eq 0) 'Pista HDMI sólo para modelo exacto verificado'

$msft=[pscustomobject]@{InterfaceGuid='{1234}';NdisMedium=0;ConnectorPresent=$false}
$legacy=[pscustomobject]@{GUID='1234';PNPDeviceID='PCI\ETH1';AdapterTypeID=0;NetEnabled=$false}
$pnp=[pscustomobject]@{DeviceID='PCI\ETH1';CompatibleID=@('PCI\CC_020000')}
Check ((Get-EthernetCount @($msft) @($legacy) @($pnp)) -eq 1) 'LAN deshabilitada sin ConnectorPresent se deduplica entre tres proveedores'
Check ((Get-EthernetCount @() @() @($pnp)) -eq 1) 'LAN sin controlador identificada por clase PCI Ethernet'
$reject=@([pscustomobject]@{PnPDeviceID='USB\DOCK';NdisPhysicalMedium=14},[pscustomobject]@{PnPDeviceID='PCI\WIFI';NdisPhysicalMedium=9;NdisMedium=0},[pscustomobject]@{PnPDeviceID='PCI\FAKE';NdisPhysicalMedium=14;Virtual=$true})
Check ((Get-EthernetCount $reject @() @()) -eq 0) 'Excluir LAN de base USB, Wi-Fi y adaptadores virtuales'
$folder=Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid().ToString('N'))
try {
 $old=Initialize-AuditLog $folder;$context=$script:AuditLogContext
 Write-AuditLog 'temprano' 'incidente previo al SN'
 Set-AuditSerial 'SERIAL/TEST'
 Check (!$old.Equals($context.Path) -and !(Test-Path -LiteralPath $old) -and (Split-Path (Split-Path $context.Path) -Leaf) -eq 'snapshoot') 'Log SN y fecha dentro de snapshoot, conserva contexto compartido'
 Write-AuditLog 'tardio' 'incidente después del SN'
 $text=Get-Content -LiteralPath $context.Path -Raw
 Check ($text -match 'incidente previo' -and $text -match 'incidente después') 'Conservar incidencias antes y después de detectar SN'
} finally {Set-AuditLogContext $null $null;if (Test-Path $folder) {Remove-Item $folder -Recurse -Force}}

$disk=[pscustomobject]@{PNPDeviceID='SCSI\DISK1_0';Index=0}
$physical=@([pscustomobject]@{DeviceId='7';HealthStatus=0})
$counters=@([pscustomobject]@{DeviceId='0';Wear=99},[pscustomobject]@{DeviceId='7';Wear=12;Temperature=34;ReadErrorsUncorrected=2})
$pred=@([pscustomobject]@{InstanceName='SCSI\DISK1_0_0';Active=$true;PredictFailure=$true},[pscustomobject]@{InstanceName='SCSI\DISK1_1_0';Active=$true;PredictFailure=$false})
$smart=Get-SmartSummary $disk $physical $pred $counters
Check ($smart.Warning -and $smart.Text -match 'SMART: ALERTA' -and $smart.Text -match 'Desgaste: 12 %' -and $smart.Text -notmatch '99') 'SMART asocia por PNP y DeviceId, conserva sufijos del disco y advierte errores'
$smart=Get-SmartSummary $disk @() @() @()
Check ($smart.Text -eq 'Salud: Sin comprobar | SMART: N/D' -and !$smart.Warning) 'SMART ausente nunca se supone sano'
$pred[0].Active=$false
$smart=Get-SmartSummary $disk $physical $pred @()
Check ($smart.Text -match 'SMART: N/D' -and $smart.Text -match 'Estado proveedor: correcto') 'SMART inactivo no se confunde con salud del proveedor'

# Context must reuse the visible data, manual label and port flags without new queries.
$contextFunctions=$ast.FindAll({param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -in 'Get-AdvancedContext','Device','Get-OptionalHardware'},$false)
foreach ($fn in $contextFunctions) {. ([scriptblock]::Create($fn.Extent.Text))}
$script:catalog=$catalog;$script:sn='SN-CONTEXTO';$script:deviceOverride='Portátil';$script:net='ok'
$script:titles=@{Equipo='EQUIPO';Licencia='WINDOWS';RAM='RAM';Discos='DISCOS';Bateria='BATERÍA';Pantalla='PANTALLA'}
$script:customLabel='CMAR';$script:customLabelKey='ABC'
$script:data.Licencia=(Result 'Licencia' @((Row 'CLAVE REGISTRO' 'ABC' 'normal' $true)))
Set-Ports @{'USB-A'=1;'HDMI'=1} $true $true
$context=Get-AdvancedContext
$equipment=$context.sections | Where-Object {$_.key -eq 'equipo'} | Select-Object -First 1
Check ($context.serial -eq 'SN-CONTEXTO' -and @($equipment.rows | Where-Object {$_.label -eq 'MODELO' -and $_.value -eq 'MODELO'}).Count -eq 1) 'Contexto avanzado conserva filas individuales y SN de pantalla principal'
$licence=$context.sections | Where-Object {$_.key -eq 'licencia'} | Select-Object -First 1
Check ($licence.rows[0].label -eq 'CLAVE CMAR' -and $script:data.Licencia.Rows[0].Label -eq 'CLAVE REGISTRO') 'Contexto aplica etiqueta manual sin modificar datos originales'
$ports=$context.sections | Where-Object {$_.key -eq 'puertos'} | Select-Object -First 1
Check (@($ports.rows | Where-Object {$_.value -eq 'Desmarcado'}).Count -eq 2) 'Contexto no convierte puertos desmarcados en aprobados'
$roundtrip=$context | ConvertTo-Json -Depth 10 -Compress | ConvertFrom-Json
Check ($roundtrip.sections.Count -gt 1 -and $roundtrip.device -eq 'Portátil' -and $roundtrip.optional.battery -eq $false -and @($roundtrip.sections | Where-Object {$_.key -eq 'bateria' -and $_.title -eq 'CARGADOR'}).Count -eq 1) 'Contexto JSON sin batería conserva sólo cargador cuando corresponde'

$script:data.Opcionales=Result 'Opcionales' @() @{Optional=[pscustomobject]@{Touchpad=$false;Battery=$false;ExternalPower=$null;Evidence=@();Errors=@();Keyboards=@('Teclado HID');Microphones=@('Micrófono USB');Speakers=@('Altavoces Realtek');Touchpads=@()}}
$inputRows=Lines 'Entrada'
Check ($inputRows.Count -eq 3 -and $inputRows[0].Value -match 'Micrófono USB' -and $inputRows[1].Value -match 'Altavoces Realtek' -and $inputRows[2].Value -match 'Teclado HID') 'Resumen de entradas reales, sin touchpad ausente'
$script:data.Opcionales.Meta.Optional.Touchpad=$true;$script:data.Opcionales.Meta.Optional.Touchpads=@('Precision Touchpad')
$inputRows=Lines 'Entrada'
Check ($inputRows.Count -eq 4 -and $inputRows[3].Value -match 'Precision Touchpad') 'Touchpad presente añade una sola línea'
$script:data.Pantalla=Result 'Pantalla' @((Row 'PANTALLA' '1920 × 1080 | Principal'))
$layout=Layout $null 14 $area @{} $false
Check ($layout.Blocks[0].Names -contains 'RAM' -and $layout.Blocks[1].Names -contains 'Entrada') 'RAM siempre a la izquierda y audio/entradas a la derecha'



Check (Is-UsbDisk ([pscustomobject]@{InterfaceType='SCSI';MediaType='Removable Media';Capabilities=@(7)}) @() @()) 'Excluir memoria flash extraíble aunque use SCSI'
Check (Is-UsbDisk ([pscustomobject]@{Index=2;InterfaceType='SCSI'}) @([pscustomobject]@{Number=2;BusType=12}) @()) 'Excluir tarjeta SD'
$fn=$ast.Find({param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Receive-PortResult'},$false)
. ([scriptblock]::Create($fn.Extent.Text))
$script:testResults=@{};$script:panel=[pscustomobject]@{};$script:panel | Add-Member ScriptMethod Invalidate {}
$packet=@{inventory_edited=$true;ports=@(@{label='HDMI 1';kind='HDMI';verified=$false;evidence=''})}|ConvertTo-Json -Compress -Depth 10
Receive-PortResult ('AUDIT_PORTS:'+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($packet)))
Check ($script:counts.HDMI -eq 1 -and (Ports).Count -eq 1 -and $null -ne $script:portVerification) 'Corregir inventario desde prueba y sincronizar pantalla principal'


Add-Type -Path (Join-Path $PSScriptRoot 'smbios_ports.cs')
function New-SmbiosEntry([int]$handle,[string]$name,[int]$external=255,[int]$port=28) {
 return [byte[]](@(8,9,($handle-band 255),($handle-shr 8),1,0,2,$external,$port)+[Text.Encoding]::UTF8.GetBytes("J1`0$name`0`0"))
}
$table=[byte[]]((New-SmbiosEntry 1 'HDMI')+(New-SmbiosEntry 2 'USB-C' 35 16)+(New-SmbiosEntry 3 'Internal header' 0)+(New-SmbiosEntry 1 'HDMI'))
$parsed=[SmbiosPorts]::Parse($table)
Check ($parsed.Records.Count -eq 3 -and $parsed.Errors.Count -eq 1) 'SMBIOS tipo 8 conserva registros y descarta handle duplicado'
Check ($parsed.Records[0].Kind -eq 'HDMI' -and $parsed.Records[1].Kind -eq 'USB-C' -and $null -eq $parsed.Records[2].Kind) 'SMBIOS clasifica externos sin contar header interno'
Check (([SmbiosPorts]::Parse([byte[]]@(8))).Errors.Count -gt 0 -and ([SmbiosPorts]::Parse([byte[]]@(8,2,0,0))).Errors.Count -gt 0) 'SMBIOS rechaza estructura truncada o longitud inválida'
$raw=[byte[]](@(0,3,7,0)+[BitConverter]::GetBytes([uint32]$table.Length)+$table)
Check (([SmbiosPorts]::ParseRaw($raw)).Version -eq '3.7') 'SMBIOS decodifica cabecera RSMB con versión'
Check (([SmbiosPorts]::Kind('Video',255,28)) -eq 'Vídeo (tipo N/D)') 'SMBIOS vídeo genérico no inventa HDMI o DisplayPort'
$rawCounts=Get-SmbiosCounts $parsed.Records
Check ($rawCounts.HDMI -eq 1 -and $rawCounts['USB-C'] -eq 1 -and $rawCounts.Count -eq 2) 'SMBIOS suma sólo conectores externos clasificados'


$script:fixtures=@{'MSSmBios_RawSMBiosTables'=@([pscustomobject]@{SMBiosData=(New-SmbiosEntry 1 'HDMI')});'Win32_PortConnector'=@([pscustomobject]@{ExternalReferenceDesignator='HDMI 1';PortType=28;Tag='A'},[pscustomobject]@{ExternalReferenceDesignator='HDMI 2';PortType=28;Tag='B'})}
# Inject the table reader for Windows too: this check must not depend on host firmware.
function Read-SmbiosConnectors {return ,@(([SmbiosPorts]::Parse((New-SmbiosEntry 1 'HDMI'))).Records)}
$fromFirmware=Get-AuditData 'Puertos' $catalog
Check ($fromFirmware.Meta.Counts.HDMI -eq 1 -and $fromFirmware.Meta.Counts.Count -eq 1) 'SMBIOS directo tiene prioridad, sin duplicar la proyección WMI'


$packet=@{inventory_edited=$true;discovery_only=$true;ports=@(@{label='USB-A 1';kind='USB-A';verified=$true;stable_socket=$true;socket='USB:canonical';location='USB:root-port';evidence='Comunicación'})}|ConvertTo-Json -Compress -Depth 10
Receive-PortResult ('AUDIT_PORTS:'+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($packet)))
Check ((Ports).Count -eq 1 -and $script:portVerification['USB-A 1'].stable_socket) 'Modo inserciones muestra sólo toma comprobada con identidad estable'
$packet=@{inventory_edited=$true;discovery_only=$true;ports=@(@{label='USB-A 1';kind='USB-A';verified=$true;stable_socket=$false;socket='USB:unknown';evidence='No fiable'})}|ConvertTo-Json -Compress -Depth 10
Receive-PortResult ('AUDIT_PORTS:'+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($packet)))
Check ($script:portVerification['USB-A 1'].socket -eq 'USB:canonical') 'Resultado sin identidad estable rechazado sin alterar comprobación'


$builtModels=Join-Path $PSScriptRoot 'modelos_puertos.json'
$catalogDoc=Read-ModelDocument $builtModels
Check ($catalogDoc.models.Count -ge 67) 'Catálogo de modelos validado con fuentes y cantidades'
$folder=Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid().ToString('N'));$modelPath=Join-Path $folder 'modelos.json'
try {
 $id=Get-ModelIdentity 'Dell Inc.' 'Latitude 5420' 'SKU-1' 'Portátil'
 $found=Find-ModelEntries $id $builtModels $modelPath
 Check ($found.Count -eq 1 -and $found[0].counts.'USB-C' -eq 2) 'Búsqueda por marca normalizada y modelo exacto'
 $wrong=Get-ModelIdentity 'Dell' 'Latitude E5420' '' 'Portátil'
 Check ((Find-ModelEntries $wrong $builtModels $modelPath).Count -eq 0) 'No confundir modelos parecidos ni generaciones'
 $ambiguous=Find-ModelEntries (Get-ModelIdentity 'Dell' 'OptiPlex 3080' '' 'Sobremesa') $builtModels $modelPath
 Check ($ambiguous.Count -eq 3) 'Formato Micro/SFF/Tower requiere elegir variante'
 $saved=Save-ModelEntry $modelPath $id @{'HDMI'=2;'USB-A'=3} @() 'Variante auditada'
 $again=Find-ModelEntries $id $builtModels $modelPath
 Check ($again.Count -eq 2 -and @($again | Where-Object {$_.confidence -eq 'auditor' -and $_.counts.HDMI -eq 2}).Count -eq 1) 'Modelo del auditor guardado y recuperado sin pruebas superadas'
 Check (!(Get-Content $modelPath -Raw).Contains('verified')) 'Catálogo no guarda estado de pruebas'
 $other=Get-ModelIdentity 'Dell' 'Latitude 5420' 'SKU-2' 'Portátil'
 Check ((Find-ModelEntries $other $builtModels $modelPath)[0].confidence -eq 'manufacturer') 'SKU distinto conserva plantilla fabricante, no corrección de otra variante'
 [void](Save-ModelEntry $modelPath $id @{'HDMI'=1} @() 'Otra variante')
 Check (Test-Path ($modelPath+'.bak')) 'Copia de respaldo al actualizar modelo'
 $script:modelEntry=@($again | Where-Object {$_.confidence -eq 'auditor'})[0]
 Check ((Model-ExpectedText) -match 'BASE \(auditor\)') 'Configuración base se diferencia de pruebas'
 $base=$found[0]
 [void](Save-ModelEntry $modelPath $id @{'USB-A'=4} @() 'Original corregida' $null $base)
 [void](Save-ModelEntry $modelPath $id @{'USB-A'=3} @() 'Original corregida' $null $base)
 $merged=Get-ModelEntries $builtModels $modelPath
 Check (@($merged | Where-Object {$_.id -eq $base.id}).Count -eq 1 -and (Read-ModelDocument $modelPath).models.Count -eq 3) 'Editar dos veces un modelo conserva ID único y versiones'
 Check ((Normalize-ModelText 'Versión portátil') -eq 'VERSION PORTATIL') 'Normalización de tildes compatible con Python'
 $before=Get-Content $modelPath -Raw;[IO.File]::WriteAllText($modelPath,'{roto')
 $rejected=$false;try {[void](Save-ModelEntry $modelPath $id @{'HDMI'=1} @() '')} catch {$rejected=$true}
 Check ($rejected -and (Get-Content $modelPath -Raw) -eq '{roto') 'Archivo dañado se conserva sin sobrescribir'
} finally {if (Test-Path $folder) {Remove-Item $folder -Recurse -Force};$script:modelEntry=$null}
# Live power overlay never alters health, capacities or test verdicts.
$original=@((Row 'BATERÍA 1' 'Carga: 80 % | Salud estimada: 90 %'),(Row 'BAT 1 ESTADO' 'Cargando | Con cargador'),(Row 'BAT 1 CAPACIDAD' 'Máxima: 45 Wh'))
$off=Convert-LiveBatteryRows $original @{online=$false;charging=$false;percent=79;present=$true}
Check ($off[1].Value -eq 'Descargando | Sin cargador') 'Retirar cargador se refleja en filas principales'
Check ($off[0].Value -eq 'Carga: 79 % | Salud estimada: 90 %' -and $off[2].Value -eq 'Máxima: 45 Wh') 'Carga en vivo mantiene salud y capacidades'
Check ($original[0].Value -match '80 %' -and $original[1].Value -eq 'Cargando | Con cargador') 'Superposición no modifica lectura original'
$on=Convert-LiveBatteryRows $original @{online=$true;charging=$true;percent=80;present=$true}
Check ($on[1].Value -eq 'Cargando | Con cargador') 'Reconectar cargador se refleja sin reiniciar'
$full=Convert-LiveBatteryRows $original @{online=$true;charging=$false;percent=100;present=$true}
Check ($full[1].Value -eq 'En reposo | Con cargador') 'Cargador conectado no implica carga activa'
$unknown=Convert-LiveBatteryRows $original @{online=$null;charging=$null;percent=$null;present=$null}
Check ($unknown[0].Value -eq $original[0].Value -and $unknown[1].Value -eq $original[1].Value) 'Estado desconocido no inventa desconexión'
$absent=Convert-LiveBatteryRows @() @{online=$true;present=$false}
Check ($absent.Count -eq 0) 'No se inventa batería en sobremesa'
$Demo=$false;$script:data.Bateria=Result 'Bateria' $original;$script:optionalOverrides=@{battery=$true;external_power=$true};$script:livePower=@{online=$false;charging=$false;percent=79;present=$true}
$visibleBattery=Lines 'Bateria'
Check ($visibleBattery.Count -eq 4 -and $visibleBattery[1].Value -eq 'Descargando | Sin cargador' -and $visibleBattery[3].Label -eq 'PRUEBA CARGADOR') 'Pantalla PowerShell usa filas en vivo sin anidamiento'
# Exercise the real refresh scheduler with harmless workers, without WMI/WinForms.
$fn=$ast.Find({param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Refresh-AllInfo'},$false)
# ScriptBlock.Create has no source-file root; bind that literal for this isolated test only.
$refreshSource=$fn.Extent.Text.Replace('$PSScriptRoot', ("'"+$PSScriptRoot.Replace("'","''")+"'"))
. ([scriptblock]::Create($refreshSource))
function Write-AuditLog {param($stage,$message,$details,$level)}
$Demo=$false;$script:photo=$false;$script:refreshing=$false;$script:jobs=@();$worker='param($kind,$helper,$catalogPath,$logPath,$sessionId,$logContext) $kind'
$script:testResults=@{teclado='OK'};$script:checks=@{'USB-A|1'=$true};$script:customLabel='CMAR'
Refresh-AllInfo
Check ($script:jobs.Count -eq 8 -and @($script:jobs.Name | Select-Object -Unique).Count -eq 8) 'Actualizar programa todas las áreas una sola vez'
$firstJob=$script:jobs[0];Refresh-AllInfo
Check ($script:jobs.Count -eq 8 -and $script:jobs[0] -eq $firstJob) 'Repetir clic durante actualización no duplica trabajadores'
Check ($script:testResults.teclado -eq 'OK' -and $script:checks['USB-A|1'] -and $script:customLabel -eq 'CMAR') 'Actualizar conserva checks, valoraciones y etiquetas'
foreach ($job in $script:jobs) {[void]$job.PS.EndInvoke($job.Handle);$job.Done=$true;$job.PS.Dispose()}
$script:refreshing=$false;$script:jobs=@([pscustomobject]@{Name='RAM';Done=$false;Handle=[pscustomobject]@{IsCompleted=$false};PS=$null})
Refresh-AllInfo
Check (@($script:jobs | Where-Object {$_.Name -eq 'RAM'}).Count -eq 1 -and $script:jobs.Count -eq 8) 'No se solapa consulta RAM que aún está en curso'
foreach ($job in @($script:jobs | Where-Object {$_.Name -ne 'RAM'})) {[void]$job.PS.EndInvoke($job.Handle);$job.PS.Dispose()}
$script:jobs=@()
$script:chargerSeen=@{};$script:chargerComplete=$false
Check (!(Observe-Charger @{online=$true;present=$true})) 'Cargador: estado inicial no aprueba'
Check (!(Observe-Charger @{online=$false;present=$false})) 'Cargador: sin batería no aprueba'
Check (!(Observe-Charger @{online=$null;present=$true})) 'Cargador: estado desconocido no aprueba'
Check (Observe-Charger @{online=$false;present=$true}) 'Cargador: conexión y desconexión aprueban'
Check (!(Observe-Charger @{online=$true;present=$true})) 'Cargador: no duplica resultado'
Check ((Charger-Row).Tone -eq 'good') 'Cargador: check verde en pantalla principal'


$activationAst=[System.Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot 'interfaz.ps1'),[ref]$tokens,[ref]$errors)
$receive=$activationAst.Find({param($n)$n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Receive-Activation'},$false)
. ([scriptblock]::Create($receive.Extent.Text))
$script:data.Licencia=[pscustomobject]@{Rows=@((Row 'WINDOWS' '11 Pro | OEM_DM | SIN ACTIVAR' 'warning'))}
$packet=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes('{"state":1}'))
Receive-Activation ('AUDIT_ACTIVATION:'+$packet)
Check ($script:data.Licencia.Rows[0].Value -eq '11 Pro | OEM_DM | ACTIVADO' -and $script:data.Licencia.Rows[0].Tone -eq 'good') 'Activación se actualiza sin reiniciar pantalla'
Receive-Activation ('AUDIT_ACTIVATION:'+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes('{"state":null}')))
Check ($script:data.Licencia.Rows[0].Value -match 'ACTIVADO$') 'Activación ambigua no inventa otro estado'

Write-Output "$script:passed comprobaciones superadas. Falta validar interfaz y hardware en Windows."

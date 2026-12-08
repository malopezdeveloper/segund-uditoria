# Funciones para Windows PowerShell 5.1. No modifica licencias ni hardware.
. (Join-Path $PSScriptRoot 'diagnostico.ps1')
. (Join-Path $PSScriptRoot 'firmware.ps1')
. (Join-Path $PSScriptRoot 'video.ps1')
. (Join-Path $PSScriptRoot 'red_puertos.ps1')
. (Join-Path $PSScriptRoot 'smart.ps1')
. (Join-Path $PSScriptRoot 'perfiles.ps1')
. (Join-Path $PSScriptRoot 'modelos.ps1')
function Clean($value,$fallback='N/D') {
    $text=([string]$value -replace '\s+',' ').Trim()
    if (!$text) { return $fallback }; return $text
}
function Query($class,$namespace='root/cimv2',$filter='') {
    $arguments=@{ClassName=$class;Namespace=$namespace;OperationTimeoutSec=6;ErrorAction='Stop'}
    if ($filter) { $arguments.Filter=$filter }
    try {return @(Get-CimInstance @arguments)}
    catch {Write-AuditLog 'CIM' "class=$class; namespace=$namespace; filter=$filter" $_ 'ERROR';throw}
}
function Optional($class,$namespace='root/cimv2',$filter='') {
    try { return @(Query $class $namespace $filter) } catch { Write-AuditLog 'CIM-opcional' "class=$class; namespace=$namespace" $_ 'WARN';return @() }
}
function Row($label,$value,$tone='normal',$editable=$false) {
    [pscustomobject]@{Label=$label;Value=(Clean $value);Tone=$tone;Editable=$editable}
}
function Result($kind,$rows,$meta=@{}) {
    [pscustomobject]@{Kind=$kind;Rows=@($rows);Meta=$meta;Error=$false}
}
function NumberOK($value) {
    return $null -ne $value -and [double]$value -gt 0 -and [double]$value -lt 2147483647
}
function AbsoluteBattery($static) {
    return $static -and ($null -ne $static.Capabilities) -and (([long]$static.Capabilities -band 0x40000000) -eq 0)
}
function Health($static,$full) {
    if ((AbsoluteBattery $static) -and (NumberOK $static.DesignedCapacity) -and (NumberOK $full.FullChargedCapacity)) {
        $calculated=100*$full.FullChargedCapacity/$static.DesignedCapacity
        if ($calculated -gt 100) {
            Write-AuditLog 'bateria-salud' ("calculada="+$calculated+"%; mostrada=100%; diseño="+$static.DesignedCapacity+"; máxima="+$full.FullChargedCapacity) $null 'WARN'
        }
        return ('{0:0.#} %' -f [Math]::Min(100.0,$calculated))
    }; return 'N/D'
}
function NormalID($value) { return (([string]$value).ToUpperInvariant() -replace '_\d+$','').Replace('/','\') }
function Get-LicenseRows($os,$products,$service,$registry,$catalog,$edition) {
    $rows=New-Object 'System.Collections.Generic.List[object]'
    $matches=@($products | Where-Object { $_.LicenseFamily -eq $edition })
    if ($matches.Count -eq 1) {$selected=$matches[0]} elseif (!$edition -and $products.Count -eq 1) {$selected=$products[0]} else {$selected=$null}
    $states=@{0='SIN LICENCIA';1='ACTIVADO';2='EN GRACIA';3='EN GRACIA';4='NO ORIGINAL';5='SIN ACTIVAR';6='EN GRACIA'}
    $state='ESTADO N/D';$channel='Canal N/D';$partial=''
    if ($selected) {
        $code=[int]$selected.LicenseStatus
        if ($states.ContainsKey($code)) {$state=$states[$code]}
        if ($selected.Description -match ',\s*(.+?)\s+channel') {$channel=$Matches[1]}
        $partial=([string]$selected.PartialProductKey).Trim().ToUpperInvariant()
    }
    $tone='warning';if ($state -eq 'ACTIVADO') {$tone='good'}
    $rows.Add((Row 'WINDOWS' (((Clean $os.Caption) -replace '^Microsoft\s+','')+' | '+$channel+' | '+$state) $tone))
    if (!$selected -and $products.Count -gt 1) {$rows.Add((Row 'LICENCIA' 'Varios productos: activación instalada sin asociación inequívoca' 'warning'))}
    $reg=([string]$registry).Trim().ToUpperInvariant();$oem=([string]$service.OA3xOriginalProductKey).Trim().ToUpperInvariant()
    $pattern='^[A-Z0-9]{5}(-[A-Z0-9]{5}){4}$';$hasReg=$reg -match $pattern;$hasOem=$oem -match $pattern
    $generic='';if ($catalog.installation_keys -contains $reg) {$generic='INSTALACIÓN'} elseif ($catalog.kms_keys -contains $reg) {$generic='KMS'}
    $regMatch=$hasReg -and $partial.Length -eq 5 -and $reg.EndsWith($partial)
    $oemMatch=$hasOem -and $partial.Length -eq 5 -and $oem.EndsWith($partial)
    $ambiguous=$regMatch -and $oemMatch -and $reg -ne $oem
    if ($hasOem -and $hasReg -and $reg -eq $oem) {
        $rows.Add((Row 'CLAVE REGISTRO = OEM' $oem))
    } elseif ($oemMatch -and !$regMatch) {
        $rows.Add((Row 'CLAVE OEM' $oem))
        $rows.Add((Row 'COINCIDENCIA PARCIAL' 'Instalada y OEM (últimos 5); no acredita origen de activación'))
    } else {
        if ($partial) {
            $detail=$partial+' | Sin coincidencia con claves disponibles'
            if ($ambiguous) {$detail=$partial+' | Coincide con ambas; comparación ambigua'}
            elseif ($regMatch) {$detail=$partial+' | Coincide (5): REGISTRO'}
            $rows.Add((Row 'INSTALADA' $detail))
        }
        $value='NO DISPONIBLE';if ($hasReg) {$value=$reg};if ($generic) {$value='GENÉRICA · '+$generic}
        $editable=$regMatch -and !$oemMatch -and $hasOem -and $hasReg -and !$generic -and !$ambiguous
        $rows.Add((Row 'CLAVE REGISTRO' $value 'normal' $editable))
        $value='NO DISPONIBLE';if ($hasOem) {$value=$oem}
        $rows.Add((Row 'CLAVE OEM' $value))
    }
    if ($hasOem -and $service.OA3xOriginalProductKeyDescription) {$rows.Add((Row 'OEM' $service.OA3xOriginalProductKeyDescription))}
    return $rows.ToArray()
}
function Is-UsbDisk($disk,$buses,$physical) {
    if ([string]$disk.MediaType -match 'Removable' -or @($disk.Capabilities) -contains 7) {return $true}
    if ([string]$disk.InterfaceType -in 'USB','1394' -or [string]$disk.PNPDeviceID -match '^(USBSTOR|USB)\\') {return $true}
    if ($null -ne $disk.Index) {
        $mapped=@($buses | Where-Object {$null -ne $_.Number -and [string]$_.Number -eq [string]$disk.Index})
        if ($mapped.Count -eq 1 -and [string]$mapped[0].BusType -in '4','1394','7','USB','12','SD','9','iSCSI') {return $true}
    }
    return $physical.Count -eq 1 -and [string]$physical[0].BusType -in '4','1394','7','USB','12','SD','9','iSCSI'
}
function Read-SmbiosConnectors {
    try {
        if (!('SmbiosPorts' -as [type])) {Add-Type -Path (Join-Path $PSScriptRoot 'smbios_ports.cs')}
        $source='GetSystemFirmwareTable/RSMB'
        try {$result=[SmbiosPorts]::ParseRaw([SmbiosPorts]::ReadRaw())}
        catch {
            Write-AuditLog 'SMBIOS' 'RSMB no disponible; se intenta tabla WMI sin procesar.' $_ 'WARN'
            $raw=@(Query 'MSSmBios_RawSMBiosTables' 'root/wmi')
            if (!$raw.Count) {throw 'Tabla SMBIOS WMI sin registros'}
            $result=[SmbiosPorts]::Parse([byte[]]$raw[0].SMBiosData);$source='MSSmBios_RawSMBiosTables'
        }
        Write-AuditLog 'SMBIOS' ("fuente=$source; version="+$result.Version+"; tipo8="+$result.Records.Count)
        foreach ($issue in $result.Errors) {Write-AuditLog 'SMBIOS' $issue $null 'WARN'}
        foreach ($port in $result.Records) {Write-AuditLog 'SMBIOS-tipo8' ($port.ToString())}
        if (!$result.Records.Count) {Write-AuditLog 'SMBIOS' 'Firmware sin estructuras tipo 8; no declara inventario de conectores.' $null 'WARN'}
        if ($result.Errors.Count) {Write-AuditLog 'SMBIOS' 'Tabla incompleta: se conserva el inventario WMI para no usar un recuento parcial.' $null 'WARN';return ,@()}
        return ,@($result.Records)
    } catch {Write-AuditLog 'SMBIOS' 'No se pudo leer el inventario de conectores del firmware.' $_ 'WARN';return ,@()}
}
function Get-SmbiosCounts($records) {
    $counts=@{};foreach ($port in $records) {if ($port.Kind) {$counts[$port.Kind]=1+[int]$counts[$port.Kind]}};return $counts
}
function Get-AuditData($kind,$catalog) {
    switch ($kind) {
        'Opcionales' {
            if (!('OptionalHardwareProbe' -as [type])) {Add-Type -Path (Join-Path $PSScriptRoot 'optional_hardware.cs') -ReferencedAssemblies System,System.Core,System.Management,System.Runtime.Serialization}
            $optional=[OptionalHardwareProbe]::Read()
            foreach ($message in $optional.Errors) {Write-AuditLog 'hardware-opcional' $message $null 'WARN'}
            Write-AuditLog 'hardware-opcional' ('touchpad='+$optional.Touchpad+'; bateria='+$optional.Battery+'; adaptadorCA='+$optional.ExternalPower+'; '+($optional.Evidence -join ' | '))
            $result=Result $kind @() @{Optional=$optional};$result.Error=[bool]$optional.Errors.Count;return $result
        }
        'Equipo' {
            $pc=@(Query 'Win32_ComputerSystem')[0];$bios=@(Optional 'Win32_BIOS') | Select-Object -First 1
            $chassis=@(Optional 'Win32_SystemEnclosure');$types=@($chassis | ForEach-Object {$_.ChassisTypes})
            $device='Sobremesa'
            if ($types -contains 30) {$device='Tablet'} elseif ($types -contains 11) {$device='Móvil'}
            elseif ($pc.PCSystemType -eq 2 -or @($types | Where-Object {$_ -in 8,9,10,14,31,32}).Count) {$device='Portátil'}
            elseif ($types -contains 35 -or $pc.Model -match 'mini|micro|tiny|NUC') {$device='Mini PC'}
            $product=@(Optional 'Win32_ComputerSystemProduct');$productVersion='';if ($product.Count) {$productVersion=[string]$product[0].Version}
            $rows=@((Row 'MARCA' $pc.Manufacturer),(Row 'MODELO' $pc.Model))
            return (Result $kind $rows @{SN=(Clean $bios.SerialNumber);Device=$device;Portable=($device -in 'Portátil','Tablet');Manufacturer=(Clean $pc.Manufacturer);Model=(Clean $pc.Model);SKU=(Clean $pc.SystemSKUNumber '');ProductVersion=$productVersion})
        }
        'Licencia' {
            $os=@(Query 'Win32_OperatingSystem')[0]
            $products=@(Query 'SoftwareLicensingProduct' 'root/cimv2' "ApplicationID='55c92734-d682-4d71-983e-d6ec3f16059f' AND PartialProductKey IS NOT NULL")
            $oem=Get-OemFirmware
            $service=[pscustomobject]@{OA3xOriginalProductKey=$oem.Key;OA3xOriginalProductKeyDescription=$oem.Description}
            $reg='';$edition=''
            try {$reg=(Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\SoftwareProtectionPlatform' -ErrorAction Stop).BackupProductKeyDefault} catch {Write-AuditLog 'Registro' 'No se pudo leer BackupProductKeyDefault.' $_ 'WARN'}
            try {$edition=(Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -ErrorAction Stop).EditionID} catch {}
            $rows=@(Get-LicenseRows $os $products $service $reg $catalog $edition)
            if (!$oem.Key) {
                $message='NO RECUPERADA';if ($oem.State -eq 'invalid') {$message='NO RECUPERADA · DATOS NO VÁLIDOS'} elseif ($oem.State -eq 'error') {$message='NO RECUPERADA · ERROR DE LECTURA'}
                foreach ($row in $rows) {if ($row.Label -eq 'CLAVE OEM') {$row.Value=$message;$row.Tone='warning'}}
            }
            return (Result $kind $rows @{OemSource=$oem.Source;OemState=$oem.State})
        }
        'RAM' {
            $modules=@(Query 'Win32_PhysicalMemory');$rows=@();$total=($modules | Measure-Object Capacity -Sum).Sum
            if ($total) {$rows+=Row 'RAM TOTAL' ('{0:0.##} GB' -f ($total/1073741824))}
            else {$pc=@(Query 'Win32_ComputerSystem')[0];$rows+=Row 'RAM TOTAL' ('{0:0.##} GB' -f ($pc.TotalPhysicalMemory/1073741824))}
            $types=@{20='DDR';21='DDR2';22='DDR2 FB';24='DDR3';26='DDR4';27='LPDDR';28='LPDDR2';29='LPDDR3';30='LPDDR4';34='DDR5';35='LPDDR5'}
            $n=0;foreach ($m in $modules) {
                $n++;$type=$types[[int]$m.SMBIOSMemoryType];if (!$type) {$type='Tipo N/D'}
                $speed=$m.ConfiguredClockSpeed;if (!$speed) {$speed=$m.Speed};if (!$speed) {$speed='N/D'}
                $rows+=Row "RAM $n" ('{0:0.##} GB | {1} | {2} MHz | {3} {4}' -f ($m.Capacity/1073741824),$type,$speed,(Clean $m.Manufacturer),(Clean $m.PartNumber))
            };return (Result $kind $rows)
        }
        'Discos' {
            $disks=@(Query 'Win32_DiskDrive' | Sort-Object Index);$media=@(Optional 'MSFT_PhysicalDisk' 'root/Microsoft/Windows/Storage');$buses=@(Optional 'MSFT_Disk' 'root/Microsoft/Windows/Storage');$rows=@();$internal=@();$n=0
            foreach ($disk in $disks) {
                $matched=@($media | Where-Object { $_.SerialNumber -and $disk.SerialNumber -and $_.SerialNumber.Trim() -eq $disk.SerialNumber.Trim() })
                if ($matched.Count -ne 1) {$matched=@($media | Where-Object {[string]$_.DeviceId -eq [string]$disk.Index -and $_.FriendlyName -eq $disk.Model})}
                if (Is-UsbDisk $disk $buses $matched) {continue};$n++
                $type='Tipo N/D';if ($matched.Count -eq 1) {switch (([string]$matched[0].MediaType).ToUpperInvariant()) {'3' {$type='HDD'} 'HDD' {$type='HDD'} '4' {$type='SSD'} 'SSD' {$type='SSD'} '5' {$type='SCM'}}}
                $capacity='N/D';if ($disk.Size -gt 0) {$capacity='{0:0} GB' -f ($disk.Size/1e9)}
                $rows+=Row "DISCO $n" "$type | $(Clean $disk.Model) | $capacity | SN: $(Clean $disk.SerialNumber)"
                $internal+=@{Disk=$disk;Physical=$matched}
            }
            if (!$rows.Count) {return (Result $kind @((Row 'DISCOS' 'NO DISPONIBLES' 'warning')))}
            # Parent can display identities before optional SMART queries complete.
            Write-Information -MessageData (Result $kind $rows) -InformationAction Continue
            $prediction=@(Optional 'MSStorageDriver_FailurePredictStatus' 'root/wmi');$reliability=@(Optional 'MSFT_StorageReliabilityCounter' 'root/Microsoft/Windows/Storage')
            $detailed=@()
            for ($i=0;$i -lt $internal.Count;$i++) {
                $detailed+=$rows[$i];$smart=Get-SmartSummary $internal[$i].Disk $internal[$i].Physical $prediction $reliability
                $detailed+=Row ($rows[$i].Label+' SMART') $smart.Text $(if ($smart.Warning) {'warning'} else {'normal'})
            }
            return (Result $kind $detailed)
        }
        'Bateria' {
            $batteries=@(Query 'Win32_Battery');if (!$batteries.Count) {return (Result $kind @())}
            $statuses=@(Optional 'BatteryStatus' 'root/wmi');$statics=@(Optional 'BatteryStaticData' 'root/wmi')
            $fulls=@(Optional 'BatteryFullChargedCapacity' 'root/wmi');$cycles=@(Optional 'BatteryCycleCount' 'root/wmi');$rows=@();$used=@{};$n=0
            foreach ($battery in $batteries) {
                $n++;$ids=@((NormalID $battery.PNPDeviceID),(NormalID $battery.DeviceID)) | Where-Object {$_}
                $matches=@($statuses | Where-Object { $ids -contains (NormalID $_.InstanceName) -and !$used.ContainsKey([string]$_.InstanceName) })
                if (!$matches.Count -and $batteries.Count -eq 1 -and $statuses.Count -eq 1) {$matches=@($statuses[0])}
                $st=$null;$static=$null;$full=$null;$cycle=$null
                if ($matches.Count -eq 1) {
                    $st=$matches[0];$used[[string]$st.InstanceName]=$true
                    $static=$statics | Where-Object InstanceName -eq $st.InstanceName | Select-Object -First 1
                    $full=$fulls | Where-Object InstanceName -eq $st.InstanceName | Select-Object -First 1
                    $cycle=$cycles | Where-Object InstanceName -eq $st.InstanceName | Select-Object -First 1
                } else {
                    $a=@($statics | Where-Object {$ids -contains (NormalID $_.InstanceName)})
                    $b=@($fulls | Where-Object {$ids -contains (NormalID $_.InstanceName)})
                    if ($batteries.Count -eq 1 -and !$a.Count -and !$b.Count -and $statics.Count -eq 1 -and $fulls.Count -eq 1) {$a=$statics;$b=$fulls}
                    if ($a.Count -eq 1 -and $b.Count -eq 1 -and $a[0].InstanceName -eq $b[0].InstanceName) {$static=$a[0];$full=$b[0]}
                }
                $charge='N/D';if ($null -ne $battery.EstimatedChargeRemaining -and $battery.EstimatedChargeRemaining -ge 0 -and $battery.EstimatedChargeRemaining -le 100) {$charge="$($battery.EstimatedChargeRemaining) %"}
                $rows+=Row "BATERÍA $n" "Carga: $charge | Salud estimada: $(Health $static $full)"
                if ($st) {
                    $state='En reposo';if ($st.Charging) {$state='Cargando'} elseif ($st.Discharging) {$state='Descargando'}
                    $power='Cargador N/D';if ($null -ne $st.PowerOnline) {$power='Sin cargador';if ($st.PowerOnline) {$power='Con cargador'}}
                    $rows+=Row "BAT $n ESTADO" "$state | $power"
                    if (AbsoluteBattery $static) {
                        $values=@();foreach ($v in @($st.RemainingCapacity,$full.FullChargedCapacity,$static.DesignedCapacity)) {if ($null -ne $v -and $v -ge 0 -and $v -lt 2147483647) {$values+=('{0:0.###} Wh' -f ($v/1000))} else {$values+='N/D'}}
                        $rows+=Row "BAT $n CAPACIDAD" "Restante: $($values[0]) | Máxima: $($values[1]) | Diseño: $($values[2])"
                    }
                    $data=@();if (NumberOK $st.Voltage) {$data+=('{0:0.##} V' -f ($st.Voltage/1000))}
                    $rate=$null;if ($st.Charging) {$rate=$st.ChargeRate} elseif ($st.Discharging) {$rate=$st.DischargeRate}
                    if ((AbsoluteBattery $static) -and (NumberOK $rate)) {$data+=('{0:0.##} W' -f ($rate/1000));if (NumberOK $st.Voltage) {$data+=('{0:0} mA aprox.' -f (1000*$rate/$st.Voltage))}}
                    if ($cycle) {$data+="Ciclos: $($cycle.CycleCount)"};if ($data.Count) {$rows+=Row "BAT $n DATOS" ($data -join ' | ')}
                }
            };return (Result $kind $rows)
        }
        'Webcam' {
            $cameras=@(Query 'Win32_PnPEntity' 'root/cimv2' "(PNPClass='Camera' OR PNPClass='Image') AND Present=True");$rows=@();$seen=@{};$n=0
            foreach ($camera in $cameras) {
                if ($camera.PNPClass -ne 'Camera' -and $camera.Service -ne 'usbvideo' -and $camera.Name -notmatch 'camera|webcam|cámara') {continue}
                $id=Clean $camera.PNPDeviceID $camera.Name;if ($seen.ContainsKey($id)) {continue};$seen[$id]=$true;$n++
                $state='Estado N/D';$tone='warning'
                if ($null -ne $camera.ConfigManagerErrorCode) {switch ([int]$camera.ConfigManagerErrorCode) {0 {$state='Detectada';$tone='normal'} 22 {$state='Deshabilitada'}; default {$state="Error de dispositivo: $($camera.ConfigManagerErrorCode)"}}}
                $rows+=Row "WEBCAM $n" "$(Clean $camera.Name) | $state" $tone
            };return (Result $kind $rows)
        }
        'Puertos' {
            $pc=@(Query 'Win32_ComputerSystem')[0];$product=@(Optional 'Win32_ComputerSystemProduct')[0]
            $script:catalog=$catalog
            try {
                $identity=Get-ModelIdentity $pc.Manufacturer $pc.Model $pc.SystemSKUNumber $(if ($pc.PCSystemType -eq 2) {'Portátil'} else {'Sobremesa'}) $product.Version
                $known=Find-ModelEntries $identity (Join-Path $PSScriptRoot 'modelos_puertos.json') (Join-Path (Split-Path $PSScriptRoot -Parent) 'modelos_puertos_usuario.json')
                if ($known.Count) {return (Result $kind @() @{Counts=@{};Sources=@('Catálogo JSON; sin inventario de controladores');CatalogKnown=$true})}
            } catch {Write-AuditLog 'catalogo-modelos' 'No se pudo consultar catálogo; se intenta detección.' $_ 'WARN'}
            $counts=@{};$seen=@{};$sources=@()
            foreach ($port in @(Optional 'Win32_PortConnector')) {
                $name=Clean $port.ExternalReferenceDesignator ''
                if (!$name -or $name -match 'INTERNAL|HEADER|ONBOARD|^NONE$|^N/A$|^UNKNOWN$') {continue}
                $type=$null
                switch -Regex ($name) {'THUNDERBOLT.*(USB.?C|TYPE.?C)|(USB.?C|TYPE.?C).*THUNDERBOLT' {$type='USB-C/Thunderbolt';break} 'MICRO.?USB' {$type='microUSB';break} 'MINI.?USB' {$type='miniUSB';break} 'USB.?B|TYPE.?B' {$type='USB-B';break} 'USB.?C|TYPE.?C' {$type='USB-C';break} 'USB|TYPE.?A' {$type='USB-A';break} 'HDMI' {$type='HDMI';break} 'DISPLAYPORT|\bDP\b' {$type='DisplayPort';break} 'RJ.?45|ETHERNET|LAN' {$type='RJ45';break} 'AUDIO|HEADPHONE|MICROPHONE' {$type='Audio';break} 'VGA' {$type='VGA';break} 'MICRO.?SD' {$type='microSD';break} '\bSD\b' {$type='SD';break}}
                if (!$type -and $port.PortType -eq 16) {$type='USB-A'}
                $id=[string]$port.Tag;if (!$id) {$id=$name};$id="$type/$id"
                if ($type -and !$seen.ContainsKey($id)) {$seen[$id]=$true;$counts[$type]=1+[int]$counts[$type]}
            }
            if ($counts.Count) {$sources+='Conectores externos del firmware (WMI)'}
            $smbios=Read-SmbiosConnectors;$smbiosCounts=Get-SmbiosCounts $smbios
            # Tabla completa prioritaria; no sumar la proyección WMI de esos mismos puertos.
            if ($smbios.Count) {$counts=$smbiosCounts}
            if ($smbios.Count) {$sources+='SMBIOS directo: estructuras tipo 8'}
            $network=@(Optional 'MSFT_NetAdapter' 'root/StandardCimv2')
            $legacy=@(Optional 'Win32_NetworkAdapter')
            $pnpNet=@(Optional 'Win32_PnPEntity' 'root/cimv2' "PNPClass='Net' OR ConfigManagerErrorCode=28")
            $lanCount=Get-EthernetCount $network $legacy $pnpNet
            $unknown=[Math]::Max(0,$lanCount-[int]$counts['RJ45'])
            if ($unknown) {$counts['Ethernet (tipo N/D)']=$unknown;$sources+='Controladores Ethernet físicos'}
            $video=@(Optional 'WmiMonitorConnectionParams' 'root/wmi' | Select-Object -ExpandProperty VideoOutputTechnology -Unique)
            # Las tecnologías de monitores no acreditan tomas físicas del chasis.
            try {
                $native=@(Read-VideoTargets);$nativeCounts=Get-NativeVideoCounts $native
                # CCD sólo se registra: no sumar rutas inactivas, USB-C o bases como HDMI/DP físicos.
                if ($native.Count) {$sources+='CCD: diagnóstico de rutas, excluido del inventario físico'}
                Write-AuditLog 'video-CCD' ("targets="+$native.Count+"; tipos="+($nativeCounts.Keys -join ',')+"; TargetNameErrors="+(@($native | Where-Object {!$_.name_valid} | ForEach-Object {$_.name_error}) -join ','))
            } catch {Write-AuditLog 'video-CCD' 'Consulta nativa no disponible; se mantienen fuentes WMI.' $_ 'WARN'}
            $serial=@(Optional 'Win32_SerialPort' | Where-Object {$_.PNPDeviceID -match '^(PCI|ACPI)\\'})
            if ($serial.Count) {$counts['Serie RS232']=[Math]::Max([int]$counts['Serie RS232'],$serial.Count)}
            foreach ($key in @($counts.Keys)) {$counts[$key]=[Math]::Min(32,$counts[$key])}
            return (Result $kind @() @{Counts=$counts;Sources=$sources;Smbios=$smbios;Note='Propuesta editable; no cuenta puertos USB desde el número de controladores o dispositivos conectados.'})
        }
    }
}

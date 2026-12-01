# SN 3.0 - Windows PowerShell 5.1, solo lectura, sin instalaciones.
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
trap {
 [void][System.Windows.Forms.MessageBox]::Show($_.Exception.Message,'SN - Error')
 exit 1
}
[System.Windows.Forms.Application]::EnableVisualStyles()
$common = @'

function Section($name) { Write-Output "[$name]" }
function Info($label,$value) {
 if ($null -eq $value -or [string]::IsNullOrWhiteSpace([string]$value)) {$value='No disponible'}
 Write-Output ("{0}: {1}" -f $label,([string]$value).Trim())
}
function Write-Host { param([object]$Object,$ForegroundColor); Write-Output ([string]$Object) }
function Query($class,$namespace='root/cimv2') {
 try {
  if ($class -eq 'SoftwareLicensingProduct') {
   Get-CimInstance -Query "SELECT Name, Description, ApplicationID, PartialProductKey, LicenseStatus FROM SoftwareLicensingProduct WHERE ApplicationID='55c92734-d682-4d71-983e-d6ec3f16059f' AND PartialProductKey IS NOT NULL" -OperationTimeoutSec 6 -ErrorAction Stop
  } else { Get-CimInstance -ClassName $class -Namespace $namespace -OperationTimeoutSec 6 -ErrorAction Stop }
 } catch { Write-Verbose $_.Exception.Message }
}
function ValidNumber($n) { return ($null -ne $n -and [double]$n -gt 0 -and [double]$n -lt 2147483647) }

'@
$definitions = [ordered]@{}
$definitions['Equipo'] = @'
Section 'EQUIPO'
$pc = Query 'Win32_ComputerSystem'
$bios = Query 'Win32_BIOS'
$chassis = Query 'Win32_SystemEnclosure'
Info 'Fabricante' $pc.Manufacturer
Info 'Modelo' $pc.Model
Info 'SN' $bios.SerialNumber

'@
$definitions['Licencia'] = @'
Section 'LICENCIA WINDOWS'
$os = Query 'Win32_OperatingSystem'
Info 'Windows instalado' $os.Caption
function Normalize-Key($value) {
    return (([string]$value).Trim().ToUpperInvariant() -replace '\s','')
}
$registryKey=''; $registryError=$false
try {
    $reg = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\SoftwareProtectionPlatform' -ErrorAction Stop
    $registryKey=Normalize-Key $reg.BackupProductKeyDefault
} catch { $registryError=$true }
$sl = Query 'SoftwareLicensingService'
$firmwareKey=Normalize-Key $sl.OA3xOriginalProductKey
$keyPattern='^[A-Z0-9]{5}(-[A-Z0-9]{5}){4}$'
$hasRegistry=$registryKey -match $keyPattern
$hasFirmware=$firmwareKey -match $keyPattern
$same=$hasRegistry -and $hasFirmware -and ($registryKey -eq $firmwareKey)
$different=$hasRegistry -and $hasFirmware -and !$same
if ($same) {
    Info 'Comparacion' 'REGISTRO Y FIRMWARE COINCIDEN'
    Info 'Clave (Registro + OEM)' $registryKey
    Info 'Descripcion OEM' $sl.OA3xOriginalProductKeyDescription
} else {
    if ($different) { Write-Output '! ATENCION: CLAVES DE REGISTRO Y FIRMWARE DISTINTAS' }
    else { Write-Output '! COMPARACION NO DISPONIBLE: falta alguna clave valida' }
    Write-Output '[CLAVE DEL REGISTRO]'
    if ($hasRegistry) { Info 'Clave completa' $registryKey }
    elseif ($registryError) { Info 'Clave completa' 'Registro no accesible' }
    else { Info 'Clave completa' 'No disponible o formato no valido' }
    Info 'Origen' 'HKLM / SoftwareProtectionPlatform / BackupProductKeyDefault'
    Write-Output 'Puede ser una clave generica o anterior; no acredita activacion.'
    Write-Output '[LICENCIA OEM DEL FIRMWARE]'
    if ($hasFirmware) { Info 'Clave completa' $firmwareKey }
    else { Info 'Clave completa' 'No disponible o formato no valido' }
    Info 'Tipo' 'OEM del firmware (si existe)'
    Info 'Descripcion OEM' $sl.OA3xOriginalProductKeyDescription
    Write-Output 'La activacion de esta clave OEM no se comprueba por separado.'
}
$licenses = @(Query 'SoftwareLicensingProduct')
$states = @{0='Sin licencia';1='Activado';2='Periodo de gracia inicial';3='Periodo de gracia adicional';4='Gracia: no original';5='Notificacion';6='Gracia ampliada'}
Write-Output '[LICENCIA INSTALADA EN WINDOWS]'
if (!$licenses.Count) { Info 'Canal / activacion' 'No disponible' }
foreach ($lic in $licenses) {
    $channel=$null
    if ($lic.Description -match ',\s*(.+?)\s+channel') { $channel=$Matches[1] }
    if (!$same) { Info 'Producto' $lic.Name }
    Info 'Canal instalado' $channel
    Info 'Estado instalado' $states[[int]$lic.LicenseStatus]
    if (!$same) {
        Info 'Descripcion instalada' $lic.Description
        Info 'Ultimos 5 instalados' $lic.PartialProductKey
    }
}
'@
$definitions['RAM'] = @'
Section 'RAM INSTALADA'
$modules = @(Query 'Win32_PhysicalMemory')
$total = ($modules | Measure-Object Capacity -Sum).Sum
if ($total) { Info 'Total fisico' ('{0:N2} GB' -f ($total/1073741824)) } else { $pc=Query 'Win32_ComputerSystem'; Info 'Total fisico' ('{0:N2} GB (sistema)' -f ($pc.TotalPhysicalMemory/1073741824)) }
$types = @{20='DDR';21='DDR2';24='DDR3';26='DDR4';30='LPDDR4';34='DDR5';35='LPDDR5'}
$number=0
foreach ($m in $modules) {
    $number++
    $type = $types[[int]$m.SMBIOSMemoryType]; if (!$type) { $type='Tipo no informado' }
    $speed = $m.ConfiguredClockSpeed; if (!$speed) { $speed=$m.Speed }
    Info ("RAM $number") ("$($m.DeviceLocator) | {0:N2} GB | $type | $speed MHz | $($m.Manufacturer) $($m.PartNumber.Trim())" -f ($m.Capacity/1073741824))
}

'@
$definitions['Discos'] = @'
Section 'ALMACENAMIENTO FISICO'
$physical = @()
try { $physical = @(Get-CimInstance -Namespace root/Microsoft/Windows/Storage -ClassName MSFT_PhysicalDisk -Property @('DeviceId','FriendlyName','SerialNumber','MediaType') -OperationTimeoutSec 5 -ErrorAction Stop) } catch {}
$disks = @(Query 'Win32_DiskDrive')
$number=0
foreach ($d in $disks) {
    $number++
    try {
    $match = @($physical | Where-Object { $_.SerialNumber -and $d.SerialNumber -and $_.SerialNumber.Trim() -eq $d.SerialNumber.Trim() })
    if ($match.Count -ne 1) { $match = @($physical | Where-Object { [string]$_.DeviceId -eq [string]$d.Index -and $_.FriendlyName -eq $d.Model }) }
    $kind = 'SSD/HDD no determinado'
    if ($match.Count -eq 1) {
        # Get-PhysicalDisk puede devolver numeros o nombres como SSD/HDD.
        switch (([string]$match[0].MediaType).Trim().ToUpperInvariant()) {
            '3' {$kind='HDD'} 'HDD' {$kind='HDD'}
            '4' {$kind='SSD'} 'SSD' {$kind='SSD'}
            '5' {$kind='SCM'} 'SCM' {$kind='SCM'}
        }
    }
    Info ("Disco $number") ("$kind | $($d.Model) | {0:N0} GB | $($d.InterfaceType) | SN: $($d.SerialNumber)" -f ($d.Size/1e9))
    } catch {
        Info 'Disco' $d.Model
        Write-Host ("No se pudieron leer todos los datos de este disco: {0}" -f $_.Exception.Message) -ForegroundColor Yellow
    }
}
if (!$disks.Count) { Info 'Discos' 'No disponibles' }

'@
$definitions['Pantalla'] = @'
$pc=Query 'Win32_ComputerSystem'
$chassis=Query 'Win32_SystemEnclosure'
$portable=($pc.PCSystemType -eq 2) -or (@($chassis.ChassisTypes | Where-Object { $_ -in 8,9,10,11,14,30,31,32 }).Count -gt 0)
if ($portable) {
    Section 'RESOLUCION ACTUAL DE PANTALLA'
    try {
        Add-Type -AssemblyName System.Windows.Forms -ErrorAction Stop
        foreach ($screen in [System.Windows.Forms.Screen]::AllScreens) {
            Info $screen.DeviceName ("$($screen.Bounds.Width) x $($screen.Bounds.Height) | Principal: $($screen.Primary)")
        }
        Write-Host 'Resolucion del escritorio actual; incluye monitores externos conectados.'
    } catch { Info 'Resolucion' 'No disponible en esta sesion' }
}

'@
$definitions['Bateria'] = @'
$batteries=@(Query 'Win32_Battery')
if ($batteries.Count) {
    $statuses = @(Query 'BatteryStatus' 'root/wmi')
    $fulls = @(Query 'BatteryFullChargedCapacity' 'root/wmi')
    $statics = @(Query 'BatteryStaticData' 'root/wmi')
    $cycles = @(Query 'BatteryCycleCount' 'root/wmi')
    Section 'BATERIA'
    foreach ($b in $batteries) { Info 'Bateria' $b.Name; Info 'Nivel de carga' "$($b.EstimatedChargeRemaining) %" }
    foreach ($st in $statuses) {
        Info 'Identificador' $st.InstanceName
        $state='En reposo'; if ($st.Charging) {$state='Cargando'} elseif ($st.Discharging) {$state='Descargando'}
        Info 'Estado' $state
        Info 'Alimentacion externa' $st.PowerOnline
        $static = $statics | Where-Object InstanceName -eq $st.InstanceName | Select-Object -First 1
        $full = $fulls | Where-Object InstanceName -eq $st.InstanceName | Select-Object -First 1
        $cycle = $cycles | Where-Object InstanceName -eq $st.InstanceName | Select-Object -First 1
        # BATTERY_CAPACITY_RELATIVE: no convertir unidades relativas a mAh.
        $absolute = $static -and (([long]$static.Capabilities -band 0x40000000) -eq 0)
        $unit='unidades del firmware'; if ($absolute) { $unit='mWh' }
        if (ValidNumber $st.RemainingCapacity) { Info 'Capacidad restante' "$($st.RemainingCapacity) $unit" }
        if (ValidNumber $static.DesignedCapacity) { Info 'Capacidad de diseno' "$($static.DesignedCapacity) $unit" }
        if (ValidNumber $full.FullChargedCapacity) { Info 'Capacidad carga completa' "$($full.FullChargedCapacity) $unit" }
        if ((ValidNumber $static.DesignedCapacity) -and (ValidNumber $full.FullChargedCapacity)) {
            Info 'Salud' ('{0:N1} %' -f (100*$full.FullChargedCapacity/$static.DesignedCapacity))
        }
        if (ValidNumber $st.Voltage) { Info 'Voltaje' ('{0:N2} V' -f ($st.Voltage/1000)) }
        if ($cycle) { Info 'Ciclos' $cycle.CycleCount }
        $rate=$null
        if ($st.Charging) {$rate=$st.ChargeRate} elseif ($st.Discharging) {$rate=$st.DischargeRate}
        if ($absolute -and (ValidNumber $rate)) {
            Info 'Potencia carga/descarga' ('{0:N2} W' -f ($rate/1000))
            if (ValidNumber $st.Voltage) { Info 'Corriente estimada' ('{0:N0} mA' -f (1000*$rate/$st.Voltage)) }
        }
        if ($absolute -and (ValidNumber $st.Voltage) -and (ValidNumber $st.RemainingCapacity)) {
            Info 'Carga restante estimada' ('{0:N0} mAh (voltaje actual)' -f (1000*$st.RemainingCapacity/$st.Voltage))
        }
    }
    if (!$statuses.Count) { Write-Host 'El firmware no proporciona telemetria detallada de bateria.' }
}

'@

$form = New-Object System.Windows.Forms.Form
$form.Text='Informacion del equipo - SN'
$form.BackColor=[System.Drawing.Color]::FromArgb(16,20,28)
$form.ForeColor=[System.Drawing.Color]::White
$form.FormBorderStyle='None'
$form.WindowState='Maximized'
$form.KeyPreview=$true
$form.AutoScaleMode='None'
$panel=New-Object System.Windows.Forms.Panel
$panel.Dock='Fill'
# Double buffering avoids flicker while background queries complete.
$property=$panel.GetType().GetProperty('DoubleBuffered',[System.Reflection.BindingFlags]'Instance,NonPublic')
$property.SetValue($panel,$true,$null)
$form.Controls.Add($panel)
$script:results=@{}
$script:jobs=@()
foreach ($name in $definitions.Keys) {
 $ps=[PowerShell]::Create()
 [void]$ps.AddScript($common + "`ntry {`n" + $definitions[$name] + "`n} catch { Write-Output ('Error: ' + " + '$_.Exception.Message' + ') }')
 $script:jobs += [pscustomobject]@{Name=$name;PS=$ps;Handle=$ps.BeginInvoke();Started=[DateTime]::UtcNow;Done=$false}
}
$script:closing=$false
function Get-Lines($names) {
 $lines=New-Object 'System.Collections.Generic.List[string]'
 foreach ($name in $names) {
  if ($script:results.ContainsKey($name)) {
   foreach ($line in $script:results[$name]) {
    if (![string]::IsNullOrWhiteSpace([string]$line)) {$lines.Add([string]$line)}
   }
   if ($script:results[$name].Count) {$lines.Add('')}
  } else {$lines.Add("[$name] Consultando...");$lines.Add('')}
 }
 return ,$lines.ToArray()
}
$panel.Add_Paint({
 param($sender,$eventArgs)
 $g=$eventArgs.Graphics
 $g.TextRenderingHint=[System.Drawing.Text.TextRenderingHint]::ClearTypeGridFit
 $left=Get-Lines @('Equipo','Licencia','Bateria')
 $right=Get-Lines @('RAM','Discos','Pantalla')
 $margin=20; $gap=24
 $width=[Math]::Max(1,($panel.ClientSize.Width-2*$margin-$gap)/2)
 $height=[Math]::Max(1,$panel.ClientSize.Height-2*$margin-30)
 # Measure all lines, including long disk descriptions, with wrapping disabled.
 $format=[System.Drawing.StringFormat]::GenericTypographic.Clone()
 $format.FormatFlags=$format.FormatFlags -bor [System.Drawing.StringFormatFlags]::NoWrap
 $format.Trimming=[System.Drawing.StringTrimming]::None
 $low=0.25; $high=256.0
 for ($iteration=0;$iteration -lt 14;$iteration++) {
  $size=($low+$high)/2
  $font=New-Object System.Drawing.Font('Consolas',[single]$size,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
  $lineHeight=$font.GetHeight($g)*1.22
  $fits=([Math]::Max($left.Count,$right.Count)*$lineHeight -le $height)
  if ($fits) {foreach ($line in @($left)+@($right)) {
   if ($line -and $g.MeasureString($line,$font,2147483647,$format).Width -gt $width) {$fits=$false;break}
  }}
  $font.Dispose()
  if ($fits) {$low=$size} else {$high=$size}
 }
 $font=New-Object System.Drawing.Font('Consolas',[single]$low,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
 $lineHeight=$font.GetHeight($g)*1.22
 for ($column=0;$column -lt 2;$column++) {
  $lines=$left; if ($column -eq 1) {$lines=$right}
  $x=$margin+$column*($width+$gap);$y=$margin
  foreach ($line in $lines) {
   $brush=[System.Drawing.Brushes]::WhiteSmoke
   if ($line.StartsWith('[')) {$brush=[System.Drawing.Brushes]::Turquoise}
   if ($line.StartsWith('!')) {$brush=[System.Drawing.Brushes]::OrangeRed}
   $g.DrawString($line,$font,$brush,[single]$x,[single]$y,$format)
   $y+=$lineHeight
  }
 }
 $font.Dispose();$format.Dispose()
 $footer=New-Object System.Drawing.Font('Segoe UI',11)
 $g.DrawString('ESC: salir   |   F11: pantalla completa / ventana', $footer,[System.Drawing.Brushes]::Silver,20,($panel.ClientSize.Height-28))
 $footer.Dispose()
})
$timer=New-Object System.Windows.Forms.Timer
$timer.Interval=120
$timer.Add_Tick({
 if ($script:closing) {return}
 $changed=$false
 foreach ($job in $script:jobs) {
  if ($job.Done) {continue}
  if ($job.Handle.IsCompleted) {
   try {$script:results[$job.Name]=@($job.PS.EndInvoke($job.Handle) | ForEach-Object {[string]$_})}
   catch {$script:results[$job.Name]=@("[$($job.Name)]",'Datos no disponibles: '+$_.Exception.Message)}
   $job.PS.Dispose();$job.Done=$true;$changed=$true
  } elseif (([DateTime]::UtcNow-$job.Started).TotalSeconds -gt 25) {
   $script:results[$job.Name]=@("[$($job.Name)]",'La consulta ha superado el tiempo limite.')
   # BeginStop is asynchronous: a slow provider must never freeze the window.
   try {[void]$job.PS.BeginStop($null,$null)} catch {}
   $job.Done=$true;$changed=$true
  }
 }
 if ($changed) {$panel.Invalidate()}
 if (@($script:jobs | Where-Object {!$_.Done}).Count -eq 0) {$timer.Stop()}
})
$form.Add_KeyDown({
 if ($_.KeyCode -eq 'Escape') {$form.Close()}
 if ($_.KeyCode -eq 'F11') {
  if ($form.FormBorderStyle -eq 'None') {$form.FormBorderStyle='Sizable';$form.WindowState='Normal';$form.Size=New-Object System.Drawing.Size(1200,750)}
  else {$form.FormBorderStyle='None';$form.WindowState='Maximized'}
 }
})
$panel.Add_Resize({$panel.Invalidate()})
$form.Add_Shown({$timer.Start();$form.Activate()})
$form.Add_FormClosing({
 $script:closing=$true;$timer.Stop()
 foreach ($job in $script:jobs) {if (!$job.Handle.IsCompleted) {try {[void]$job.PS.BeginStop($null,$null)} catch {}}}
})
try {[void]$form.ShowDialog()} finally {$timer.Dispose();$form.Dispose()}

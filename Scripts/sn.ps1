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
$pc=Query 'Win32_ComputerSystem';$bios=Query 'Win32_BIOS'
Info 'MARCA' $pc.Manufacturer
Info 'MODELO' $pc.Model
Info 'SN' $bios.SerialNumber
'@
$definitions['Licencia'] = @'
$os=Query 'Win32_OperatingSystem'
$edition=([string]$os.Caption -replace '^Microsoft\s+','' -replace '^Windows\s+','').Trim()
$licenses=@(Query 'SoftwareLicensingProduct' | Sort-Object -Property @(@{Expression={if ($_.LicenseStatus -eq 1) {0} else {1}}},'Name'))
$states=@{0='SIN LICENCIA';1='ACTIVADO';2='EN GRACIA';3='EN GRACIA';4='NO ORIGINAL';5='SIN ACTIVAR';6='EN GRACIA'}
if (!$licenses.Count) {Info 'WINDOWS' "$edition | Licencia no disponible"}
foreach ($lic in $licenses) {
 $channel='Tipo no disponible'
 if ($lic.Description -match ',\s*(.+?)\s+channel') {$channel=$Matches[1]}
 $state=$states[[int]$lic.LicenseStatus];if (!$state) {$state='ESTADO DESCONOCIDO'}
 Info 'WINDOWS' "$edition | $channel | $state"
}
$regKey='';$oemKey=''
try {$regKey=([string](Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\SoftwareProtectionPlatform' -ErrorAction Stop).BackupProductKeyDefault).Trim().ToUpperInvariant()} catch {}
$sl=Query 'SoftwareLicensingService'
$oemKey=([string]$sl.OA3xOriginalProductKey).Trim().ToUpperInvariant()
$pattern='^[A-Z0-9]{5}(-[A-Z0-9]{5}){4}$'
$hasReg=$regKey -match $pattern;$hasOem=$oemKey -match $pattern
if ($hasReg -and $hasOem -and $regKey -eq $oemKey) {
 Info 'CLAVE REGISTRO = OEM' $regKey
} else {
 $prefix='';if ($hasReg -and $hasOem) {Write-Output '! CLAVES DISTINTAS';$prefix='! '}
 if (!$hasReg) {$regKey='NO DISPONIBLE'}
 if (!$hasOem) {$oemKey='NO DISPONIBLE'}
 Info ($prefix+'CLAVE REGISTRO') $regKey
 Info ($prefix+'CLAVE OEM') $oemKey
 if ($hasOem -and $sl.OA3xOriginalProductKeyDescription) {Info 'OEM' $sl.OA3xOriginalProductKeyDescription}
}
'@
$definitions['RAM'] = @'
Section 'RAM'
$modules = @(Query 'Win32_PhysicalMemory')
$total = ($modules | Measure-Object Capacity -Sum).Sum
if ($total) { Info 'RAM TOTAL' ('{0:0.##} GB' -f ($total/1073741824)) } else { $pc=Query 'Win32_ComputerSystem'; Info 'RAM TOTAL' ('{0:0.##} GB (sistema)' -f ($pc.TotalPhysicalMemory/1073741824)) }
$types = @{20='DDR';21='DDR2';24='DDR3';26='DDR4';30='LPDDR4';34='DDR5';35='LPDDR5'}
$number=0
foreach ($m in $modules) {
    $number++
    $type = $types[[int]$m.SMBIOSMemoryType]; if (!$type) { $type='Tipo no informado' }
    $speed = $m.ConfiguredClockSpeed; if (!$speed) { $speed=$m.Speed }
    Info ("RAM $number") ("{0:0.##} GB | $type | $speed MHz | $($m.Manufacturer) $(([string]$m.PartNumber).Trim())" -f ($m.Capacity/1073741824))
}

'@
$definitions['Discos'] = @'
Section 'DISCOS'
$physical = @()
try { $physical = @(Get-CimInstance -Namespace root/Microsoft/Windows/Storage -ClassName MSFT_PhysicalDisk -Property @('DeviceId','FriendlyName','SerialNumber','MediaType') -OperationTimeoutSec 5 -ErrorAction Stop) } catch {}
$disks = @(Query 'Win32_DiskDrive')
$number=0
foreach ($d in $disks) {
    $number++
    try {
    $match = @($physical | Where-Object { $_.SerialNumber -and $d.SerialNumber -and $_.SerialNumber.Trim() -eq $d.SerialNumber.Trim() })
    if ($match.Count -ne 1) { $match = @($physical | Where-Object { [string]$_.DeviceId -eq [string]$d.Index -and $_.FriendlyName -eq $d.Model }) }
    $kind = 'Tipo N/D'
    if ($match.Count -eq 1) {
        # Get-PhysicalDisk puede devolver numeros o nombres como SSD/HDD.
        switch (([string]$match[0].MediaType).Trim().ToUpperInvariant()) {
            '3' {$kind='HDD'}
            'HDD' {$kind='HDD'}
            '4' {$kind='SSD'}
            'SSD' {$kind='SSD'}
            '5' {$kind='SCM'}
            'SCM' {$kind='SCM'}
        }
    }
    Info ("Disco $number") ("$kind | $($d.Model) | {0:N0} GB | SN: $($d.SerialNumber)" -f ($d.Size/1e9))
    } catch {
        Info 'Disco' $d.Model
        Write-Host ("No se pudieron leer todos los datos de este disco: {0}" -f $_.Exception.Message) -ForegroundColor Yellow
    }
}
if (!$disks.Count) { Info 'Discos' 'No disponibles' }

'@
$definitions['Pantalla'] = @'
$pc=Query 'Win32_ComputerSystem';$chassis=Query 'Win32_SystemEnclosure'
$portable=($pc.PCSystemType -eq 2) -or (@($chassis.ChassisTypes | Where-Object {$_ -in 8,9,10,11,14,30,31,32}).Count -gt 0)
if ($portable) {
 Add-Type -AssemblyName System.Windows.Forms
 $number=0
 foreach ($screen in [System.Windows.Forms.Screen]::AllScreens) {
  $number++;$primary='';if ($screen.Primary) {$primary=' | Principal'}
  Info ("PANTALLA $number") "$($screen.Bounds.Width) x $($screen.Bounds.Height)$primary"
 }
}
'@
$definitions['Bateria'] = @'
$batteries=@(Query 'Win32_Battery')
if ($batteries.Count) {
 $statuses=@(Query 'BatteryStatus' 'root/wmi')
 $fulls=@(Query 'BatteryFullChargedCapacity' 'root/wmi')
 $statics=@(Query 'BatteryStaticData' 'root/wmi')
 $cycles=@(Query 'BatteryCycleCount' 'root/wmi')
 $number=0
 foreach ($b in $batteries) {$number++;Info ("BATERIA $number") ("Carga: {0} %" -f $b.EstimatedChargeRemaining)}
 $number=0
 foreach ($st in $statuses) {
  $number++;$state='En reposo'
  if ($st.Charging) {$state='Cargando'} elseif ($st.Discharging) {$state='Descargando'}
  $power='Sin cargador';if ($st.PowerOnline) {$power='Con cargador'}
  $static=$statics | Where-Object InstanceName -eq $st.InstanceName | Select-Object -First 1
  $full=$fulls | Where-Object InstanceName -eq $st.InstanceName | Select-Object -First 1
  $cycle=$cycles | Where-Object InstanceName -eq $st.InstanceName | Select-Object -First 1
  $health='Salud: N/D'
  if ((ValidNumber $static.DesignedCapacity) -and (ValidNumber $full.FullChargedCapacity)) {$health='Salud: {0:0.#} %' -f (100*$full.FullChargedCapacity/$static.DesignedCapacity)}
  Info ("BAT $number ESTADO") "$state | $power | $health"
  $absolute=$static -and (([long]$static.Capabilities -band 0x40000000) -eq 0)
  if ($absolute) {
   Info ("BAT $number CAPACIDAD") ("Actual: {0} | Max: {1} | Diseno: {2} mWh" -f $st.RemainingCapacity,$full.FullChargedCapacity,$static.DesignedCapacity)
  }
  $electrical=New-Object 'System.Collections.Generic.List[string]'
  if (ValidNumber $st.Voltage) {$electrical.Add(('{0:0.##} V' -f ($st.Voltage/1000)))}
  $rate=$null;if ($st.Charging) {$rate=$st.ChargeRate} elseif ($st.Discharging) {$rate=$st.DischargeRate}
  if ($absolute -and (ValidNumber $rate)) {
   $electrical.Add(('{0:0.##} W' -f ($rate/1000)))
   if (ValidNumber $st.Voltage) {$electrical.Add(('{0:0} mA aprox.' -f (1000*$rate/$st.Voltage)))}
  }
  if ($cycle) {$electrical.Add(("Ciclos: $($cycle.CycleCount)"))}
  if ($electrical.Count) {Info ("BAT $number DATOS") ($electrical -join ' | ')}
 }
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
 $left=Get-Lines @('Equipo','Licencia')
 $right=Get-Lines @('Bateria','Pantalla')
 $bottom=Get-Lines @('RAM','Discos')
 $margin=24;$gap=24
 $usable=[Math]::Max(1,$panel.ClientSize.Width-2*$margin)
 $height=[Math]::Max(1,$panel.ClientSize.Height-2*$margin-24)
 $hasRight=@($right | Where-Object {$_}).Count -gt 0
 $format=[System.Drawing.StringFormat]::GenericTypographic.Clone()
 $format.FormatFlags=$format.FormatFlags -bor [System.Drawing.StringFormatFlags]::NoWrap
 $format.Trimming=[System.Drawing.StringTrimming]::None
 # Allocate top columns by their real text widths. RAM/disks use the full width.
 $probe=New-Object System.Drawing.Font('Segoe UI',20,[System.Drawing.FontStyle]::Bold,[System.Drawing.GraphicsUnit]::Pixel)
 $leftMax=1.0;$rightMax=1.0
 foreach ($line in $left) {$leftMax=[Math]::Max($leftMax,$g.MeasureString($line,$probe,2147483647,$format).Width)}
 foreach ($line in $right) {$rightMax=[Math]::Max($rightMax,$g.MeasureString($line,$probe,2147483647,$format).Width)}
 $probe.Dispose()
 $leftWidth=$usable;$rightWidth=0
 if ($hasRight) {$leftWidth=($usable-$gap)*$leftMax/($leftMax+$rightMax);$rightWidth=$usable-$gap-$leftWidth}
 $topCount=[Math]::Max($left.Count,$right.Count)
 $low=0.25;$high=256.0
 for ($iteration=0;$iteration -lt 14;$iteration++) {
  $size=($low+$high)/2
  $font=New-Object System.Drawing.Font('Segoe UI',[single]$size,[System.Drawing.FontStyle]::Bold,[System.Drawing.GraphicsUnit]::Pixel)
  $lineHeight=$font.GetHeight($g)*1.12
  $fits=(($topCount+$bottom.Count)*$lineHeight -le $height)
  foreach ($group in @(@{Lines=$left;Width=$leftWidth},@{Lines=$right;Width=$rightWidth},@{Lines=$bottom;Width=$usable})) {
   if (!$fits) {break}
   foreach ($line in $group.Lines) {if ($line -and $g.MeasureString($line,$font,2147483647,$format).Width -gt $group.Width) {$fits=$false;break}}
  }
  $font.Dispose()
  if ($fits) {$low=$size} else {$high=$size}
 }
 $font=New-Object System.Drawing.Font('Segoe UI',[single]$low,[System.Drawing.FontStyle]::Bold,[System.Drawing.GraphicsUnit]::Pixel)
 $lineHeight=$font.GetHeight($g)*1.12
 $groups=@(@{Lines=$left;X=$margin;Y=$margin},@{Lines=$right;X=($margin+$leftWidth+$gap);Y=$margin},@{Lines=$bottom;X=$margin;Y=($margin+$topCount*$lineHeight)})
 foreach ($group in $groups) {
  $y=$group.Y
  foreach ($line in $group.Lines) {
   $brush=[System.Drawing.Brushes]::WhiteSmoke
   if ($line.StartsWith('[')) {$brush=[System.Drawing.Brushes]::Turquoise}
   if ($line.StartsWith('!') -or $line -match 'SIN ACTIVAR|SIN LICENCIA|NO ORIGINAL') {$brush=[System.Drawing.Brushes]::OrangeRed}
   $g.DrawString($line,$font,$brush,[single]$group.X,[single]$y,$format)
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
   $script:results[$job.Name]=@("[$($job.Name)]",'NO DISPONIBLE (tiempo agotado)')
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

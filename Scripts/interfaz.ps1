# Interfaz WinForms dibujada con GDI+. Todos los cambios manuales son de sesión.
Add-Type -TypeDefinition @'
using System.Windows.Forms;
using System.Runtime.InteropServices;
public static class AuditDpi { [DllImport("user32.dll")] public static extern bool SetProcessDPIAware(); }
public class AuditPanel : Panel {
 public AuditPanel() { DoubleBuffered=true; ResizeRedraw=true; }
}
'@ -ReferencedAssemblies @('System.Windows.Forms','System.Drawing')
try {[void][AuditDpi]::SetProcessDPIAware()} catch {}
$script:testResults=@{};$script:testResultDetails=@{}
$script:portVerification=$null;$script:manualOutputTask=$null
$script:manualProcess=$null;$script:manualMode='';$script:manualStarted=$null
$script:data=@{};$script:jobs=@();$script:hits=@();$script:boost=@{}
$script:counts=@{};$script:checks=@{};$script:portKeys=@{};$script:customPorts=@();$script:reviewed=$false
$script:modelEntry=$null;$script:modelChecked='';$script:modelDialogOpen=$false
$script:modelUserPath=Join-Path (Split-Path $PSScriptRoot -Parent) 'modelos_puertos_usuario.json'
$script:profilePath=Join-Path $PSScriptRoot 'perfiles_puertos.json';$script:profileLoaded=$false;$script:profileChecked=$false;$script:portIdentity=$null;$script:baseProposal=$null
$script:photo=$false;$script:blink=$false;$script:optionalOverrides=@{};$script:deviceOverride='';$script:sn='CONSULTANDO…'
$script:net='idle';$script:ping=$null;$script:pingTask=$null;$script:hover='';$script:labelHover=''
$script:customLabel='';$script:customLabelKey='';$script:closing=$false
$script:stamp=Get-Date -Format 'dd/MM/yyyy · HH:mm:ss'
$script:titles=@{Equipo='EQUIPO';Licencia='WINDOWS Y LICENCIA';Bateria='BATERÍA';Pantalla='PANTALLA';Webcam='WEBCAM';Entrada='AUDIO Y ENTRADAS';RAM='MEMORIA RAM';Discos='ALMACENAMIENTO';Puertos='Puertos Disponibles'}
$script:bg=[Drawing.ColorTranslator]::FromHtml('#0a101c')
$script:card=[Drawing.ColorTranslator]::FromHtml('#101d2d')
$script:cyan=[Drawing.Color]::Turquoise;$script:muted=[Drawing.Color]::LightSteelBlue
$form=New-Object Windows.Forms.Form
$form.Text='Características del equipo - PowerShell';$form.BackColor=$script:bg;$form.ForeColor=[Drawing.Color]::WhiteSmoke
$form.FormBorderStyle='None';$form.WindowState='Normal';$form.MinimumSize=New-Object Drawing.Size(800,600)
$form.KeyPreview=$true;$form.AutoScaleMode='None'
function Apply-FullScreen($window,$bounds) {
    # MaximizedBounds es protegida en WinForms; usar sólo propiedades públicas.
    $window.WindowState='Normal'
    $window.FormBorderStyle='None'
    $window.StartPosition='Manual'
    $window.Bounds=$bounds
}
Apply-FullScreen $form ([Windows.Forms.Screen]::PrimaryScreen.Bounds)
$panel=New-Object AuditPanel;$panel.Dock='Fill';$panel.BackColor=$script:bg;$form.Controls.Add($panel)
$tip=New-Object Windows.Forms.ToolTip
function Font($size,$bold=$true) {
    $style=[Drawing.FontStyle]::Regular;if ($bold) {$style=[Drawing.FontStyle]::Bold}
    return (New-Object Drawing.Font('Segoe UI',[single][Math]::Max(1,$size),$style,[Drawing.GraphicsUnit]::Pixel))
}
function Rect($x,$y,$w,$h) {return (New-Object Drawing.RectangleF([single]$x,[single]$y,[single][Math]::Max(1,$w),[single][Math]::Max(1,$h)))}
function Text($g,$text,$size,$color,$r,$bold=$true,$center=$false) {
    $f=Font $size $bold;$brush=New-Object Drawing.SolidBrush($color);$fmt=New-Object Drawing.StringFormat
    $fmt.FormatFlags=[Drawing.StringFormatFlags]::NoWrap;$fmt.Trimming=[Drawing.StringTrimming]::None
    $fmt.LineAlignment=[Drawing.StringAlignment]::Center
    if ($center) {$fmt.Alignment=[Drawing.StringAlignment]::Center}
    try {$g.DrawString([string]$text,$f,$brush,$r,$fmt)} finally {$f.Dispose();$brush.Dispose();$fmt.Dispose()}
}
function Fill($g,$r,$color) {$b=New-Object Drawing.SolidBrush($color);try {$g.FillRectangle($b,$r)} finally {$b.Dispose()}}
function Border($g,$r,$color,$width=1) {$p=New-Object Drawing.Pen($color,[single]$width);try {$g.DrawRectangle($p,$r.X,$r.Y,$r.Width,$r.Height)} finally {$p.Dispose()}}
function Get-AdvancedContext {
    $sections=@();$mapping=@{Equipo='equipo';Licencia='licencia';RAM='ram';Discos='discos';Bateria='bateria';Pantalla='pantalla';Webcam='webcam';Entrada='entrada'}
    foreach ($name in @('Equipo','Licencia','RAM','Discos','Bateria','Pantalla','Webcam','Entrada')) {
        $rows=@()
        $source=Lines $name
        foreach ($row in $source) {
            $label=[string]$row.Label
            if ($row.Editable -and $row.Value -eq $script:customLabelKey -and $script:customLabel) {$label='CLAVE '+$script:customLabel}
            $rows+=@{label=$label;value=[string]$row.Value;tone=[string]$row.Tone}
        }
        if (!$rows.Count) {continue}
        $status='ready';if (!$script:data.ContainsKey($name) -and $name -ne 'Pantalla') {$status='loading'} elseif ($script:data.ContainsKey($name) -and $script:data[$name].Error) {$status='error'}
        $title=$script:titles[$name];if ($name -eq 'Bateria' -and (Get-OptionalHardware).battery -ne $true) {$title='CARGADOR'}
        $sections+=@{key=$mapping[$name];title=$title;status=$status;rows=@($rows)}
    }
    # Split the displayed webcam rows into their own card without querying hardware again.
    $screen=$sections | Where-Object {$_.key -eq 'pantalla'} | Select-Object -First 1
    if ($screen) {
        $camera=@($screen.rows | Where-Object {$_.label -match '^WEBCAM'})
        $screen.rows=@($screen.rows | Where-Object {$_.label -notmatch '^WEBCAM'})
        if ($camera.Count) {$sections+=@{key='webcam';title='WEBCAM';status='ready';rows=@($camera)}}
    }
    $ports=@();foreach ($port in (Ports)) {$ports+=@{label=$port.Name;value=$(if ($script:checks[$port.Key]) {'Marcado'} else {'Desmarcado'});tone='normal'}}
    if ($null -ne $script:portVerification) {foreach ($row in $ports) {$v=$script:portVerification[$row.label];$row.value=$(if ($v -and $v.verified) {'✓ Conexión comprobada'} else {'Pendiente de prueba'});$row.tone=$(if ($v -and $v.verified) {'good'} else {'normal'})}}
    if ($script:modelEntry) {$ports+=@{label='BASE DEL MODELO';value=(Model-ExpectedText);tone='info'}}
    $ports+=@{label='Checks';value='Sólo tomas comprobadas; no acredita el total de conectores del chasis.';tone='info'}
    $ports+=@{label='Internet (ping)';value=(@{idle='Sin comprobar';running='Comprobando';ok='Respuesta recibida';failed='Sin respuesta'}[$script:net]);tone='info'}
    $sections+=@{key='puertos';title='PUERTOS Y CONEXIÓN';status='ready';rows=@($ports)}
    $definitions=@();foreach ($p in (Ports)) {$v=$null;if ($null -ne $script:portVerification) {$v=$script:portVerification[$p.Name]};$definitions+=@{label=$p.Name;kind=$p.Kind;verified=[bool]($v -and $v.verified);evidence=$(if ($v) {$v.evidence} else {''});display=$(if ($v) {$v.display} else {$null});socket=$(if ($v) {$v.socket} else {$null});location=$(if ($v) {$v.location} else {$null});stable_socket=[bool]($v -and $v.stable_socket)}}
    return @{test_results=@($script:testResultDetails.Values);port_discovery_only=(!$script:modelEntry);optional=(Get-OptionalHardware);version=1;serial=[string]$script:sn;device=(Device);captured=(Get-Date -Format 's');sections=@($sections);ports=@($definitions);port_verdict=$(if ($script:testResults) {$script:testResults['puertos']} else {''})}
}
function Receive-PortResult([string]$line) {
    if ($line.StartsWith('AUDIT_RESULT:')) {
     try {
      if($line.Length -gt 16384){throw 'Resultado demasiado grande'}
      $r=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($line.Substring(13))) | ConvertFrom-Json
      if($r.version -ne 1 -or $r.method -notin @('manual','automatic') -or $r.verdict -notin @('OK','F') -or !$r.test -or $r.test.Length -gt 80 -or $r.evidence.Length -gt 2000){throw 'Resultado incompatible'}
      $script:testResultDetails[$r.test]=$r
      Write-AuditLog $r.test ('Resultado='+$r.verdict+'; origen='+$r.method)
     } catch {Write-AuditLog 'resultado' 'Paquete rechazado.' $_ 'WARN'}
     return
    }
    if (!$line.StartsWith('AUDIT_PORTS:')) {return}
    try {
        if ($line.Length -gt 1MB) {throw 'Paquete de puertos demasiado grande'}
        $packet=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($line.Substring(12))) | ConvertFrom-Json
        $expected=@{};foreach ($p in (Ports)) {$expected[$p.Name]=$p.Kind}
        $edited=$packet.inventory_edited -is [bool] -and $packet.inventory_edited
        $newCounts=@{}
        if ($edited) {
            $expected=@{};$allowed=@($script:catalog.ports)+@($script:customPorts)
            if (@($packet.ports).Count -gt 2048) {throw 'Inventario demasiado grande'}
            foreach ($p in $packet.ports) {
                if ($p.kind -notin $allowed) {throw 'Tipo de puerto no admitido'}
                $newCounts[$p.kind]=1+[int]$newCounts[$p.kind]
                if ($newCounts[$p.kind] -gt 32 -or $p.label -ne ($p.kind+' '+$newCounts[$p.kind])) {throw 'Identidad corregida no válida'}
                $expected[$p.label]=$p.kind
            }
        }
        if (@($packet.ports).Count -ne $expected.Count) {throw 'El inventario ha cambiado'}
        $discovery=$packet.discovery_only -is [bool] -and $packet.discovery_only
        $sockets=@{};$locations=@{}
        $verified=@{};foreach ($p in $packet.ports) {
            if ($discovery -and (!$p.verified -or $p.stable_socket -isnot [bool] -or !$p.stable_socket -or !$p.socket)) {throw 'Sólo se admiten tomas comprobadas con identidad estable'}
            if (!$expected.ContainsKey($p.label) -or $verified.ContainsKey($p.label) -or $expected[$p.label] -ne $p.kind -or $p.verified -isnot [bool]) {throw 'Resultado de puerto incompatible'}
            if ($p.verified -and $p.socket) {if ($sockets.ContainsKey([string]$p.socket)) {throw 'Toma física duplicada'};$sockets[[string]$p.socket]=$true}
            if ($p.verified -and $p.location) {if ($locations.ContainsKey([string]$p.location)) {throw 'Ubicación física duplicada'};$locations[[string]$p.location]=$true}
            $verified[$p.label]=$p
        }
        if ($edited) {Set-Ports $newCounts $true;Write-AuditLog 'puertos-inventario' 'Inventario corregido desde prueba de puertos.'}
        $script:portVerification=$verified;$script:reviewed=$true
        $all=$verified.Count -gt 0 -and @($packet.ports | Where-Object {!$_.verified}).Count -eq 0
        $script:testResults['puertos']=$(if ($all) {'OK'} else {''})
        if ($packet.verdict -in @('OK','F')) {$script:testResults['puertos']=$packet.verdict}
        $script:titles.Puertos='Puertos Disponibles'+$(if ($script:testResults['puertos'] -eq 'OK') {' · ✓ OK'} elseif ($script:testResults['puertos'] -eq 'F') {' · ✕ F'} else {''})
        $count=@($packet.ports | Where-Object {$_.verified}).Count
        Write-AuditLog 'puertos' ("Conexiones comprobadas: $count / "+$expected.Count)
        $panel.Invalidate()
    } catch {Write-AuditLog 'puertos-IPC' 'Resultado de puertos rechazado.' $_ 'WARN'}
}
$script:portMonitor=$null;$script:portMonitorTask=$null;$script:monitorDisabled=$false
function Stop-PortMonitor {
 if ($script:portMonitor) {try {if (!$script:portMonitor.HasExited) {$script:portMonitor.Kill()};$script:portMonitor.Dispose()} catch {}; $script:portMonitor=$null;$script:portMonitorTask=$null}
}
function Sync-PortMonitor {
 if ($Demo -or !$script:modelEntry -or $script:monitorDisabled -or $script:closing) {return}
 if ($script:manualProcess -or $script:modelDialogOpen) {Stop-PortMonitor;return}
 try {
  if (!$script:portMonitor) {
   $start=New-Object Diagnostics.ProcessStartInfo
   $start.FileName="$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
   $start.Arguments='-NoProfile -STA -WindowStyle Hidden -ExecutionPolicy Bypass -File "'+(Join-Path $PSScriptRoot 'pruebas_hardware.ps1')+'" -Mode portwatch -SnapshotStdin -LogPath "'+$script:AuditLogPath+'" -SessionId '+$script:AuditSession
   $start.UseShellExecute=$false;$start.CreateNoWindow=$true;$start.RedirectStandardInput=$true;$start.RedirectStandardOutput=$true
   $script:portMonitor=New-Object Diagnostics.Process;$script:portMonitor.StartInfo=$start;[void]$script:portMonitor.Start()
   $bytes=[Text.Encoding]::UTF8.GetBytes((Get-AdvancedContext | ConvertTo-Json -Depth 10 -Compress))
   $script:portMonitor.StandardInput.WriteLine([Convert]::ToBase64String($bytes));$script:portMonitor.StandardInput.Close()
   $script:portMonitorTask=$script:portMonitor.StandardOutput.ReadLineAsync()
  }
  for ($i=0;$i -lt 32 -and $script:portMonitorTask -and $script:portMonitorTask.IsCompleted;$i++) {
   $line=$script:portMonitorTask.GetAwaiter().GetResult()
   if ($null -eq $line) {$script:portMonitorTask=$null;break}
   Receive-PortResult $line;$script:portMonitorTask=$script:portMonitor.StandardOutput.ReadLineAsync()
  }
  if ($script:portMonitor.HasExited -and !$script:portMonitorTask) {throw 'Monitor de puertos finalizado inesperadamente'}
 } catch {Write-AuditLog 'puertos-monitor' 'No se pudo mantener supervisión; usar prueba manual.' $_ 'WARN';Stop-PortMonitor;$script:monitorDisabled=$true}
}
$script:activationProcess=$null;$script:activationTask=$null;$script:activationStarted=$null
function Start-ActivationCheck {
 if ($Demo -or $script:activationProcess) {return}
 try {
  $start=New-Object Diagnostics.ProcessStartInfo
  $start.FileName="$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
  $start.Arguments='-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "'+(Join-Path $PSScriptRoot 'comprobar_activacion.ps1')+'" -LogPath "'+$script:AuditLogPath+'" -SessionId '+$script:AuditSession
  $start.UseShellExecute=$false;$start.CreateNoWindow=$true;$start.RedirectStandardOutput=$true
  $script:activationProcess=New-Object Diagnostics.Process;$script:activationProcess.StartInfo=$start
  [void]$script:activationProcess.Start();$script:activationTask=$script:activationProcess.StandardOutput.ReadLineAsync();$script:activationStarted=[DateTime]::UtcNow
 } catch {Write-AuditLog 'activacion' 'No se pudo iniciar comprobación.' $_ 'ERROR';$script:activationProcess=$null}
}
function Receive-Activation($line) {
 if ($line -notlike 'AUDIT_ACTIVATION:*') {return}
 try {
  $packet=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($line.Substring(17))) | ConvertFrom-Json
  if ($null -eq $packet.state -or !$script:data.Licencia) {return}
  $states=@{0='SIN LICENCIA';1='ACTIVADO';2='EN GRACIA';3='EN GRACIA';4='NO ORIGINAL';5='SIN ACTIVAR';6='EN GRACIA'}
  $code=[int]$packet.state;if (!$states.ContainsKey($code)) {return};$script:lastActivationLine=$line
  foreach($row in $script:data.Licencia.Rows){if($row.Label -eq 'WINDOWS'){$row.Value=($row.Value -replace '\|[^|]*$',('| '+$states[$code]));$row.Tone=if($code -eq 1){'good'}else{'warning'}}}
 } catch {Write-AuditLog 'activacion' 'Paquete de estado no válido.' $_ 'WARN'}
}
function Start-ManualTest($mode) {
    Stop-PortMonitor
    if ($script:manualProcess) {return}
    Set-AuditSerial $script:sn
    try {
        $helper=Join-Path $PSScriptRoot 'pruebas_hardware.ps1'
        if (!(Test-Path -LiteralPath $helper)) {throw 'Falta pruebas_hardware.ps1. Copia Scripts completo.'}
        # Windows paths cannot contain double quotes; quoted arguments preserve USB paths with spaces.
        $arguments='-NoProfile -STA -WindowStyle Hidden -ExecutionPolicy Bypass -File "'+$helper+'" -Mode '+$mode+' -LogPath "'+$script:AuditLogPath+'" -SessionId '+$script:AuditSession
        if ($mode -in @('avanzada','puertos','wifi','bluetooth','pantalla','audio','teclado','webcam','microfono','touchpad')) {
            $json=Get-AdvancedContext | ConvertTo-Json -Depth 10 -Compress
            $bytes=[Text.Encoding]::UTF8.GetBytes($json)
            if ($bytes.Length -gt 2MB) {throw 'El resumen de auditoría es demasiado grande.'}
            $start=New-Object Diagnostics.ProcessStartInfo
            $start.FileName="$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe";$start.Arguments=$arguments+$(if($mode -in @('avanzada','puertos')){' -SnapshotStdin'}else{''})
            $start.UseShellExecute=$false;$start.CreateNoWindow=$true;$start.RedirectStandardInput=$true;$start.RedirectStandardOutput=$true
            $script:manualProcess=New-Object Diagnostics.Process;$script:manualProcess.StartInfo=$start
            [void]$script:manualProcess.Start()
            if($mode -in @('avanzada','puertos')){$script:manualProcess.StandardInput.WriteLine([Convert]::ToBase64String($bytes))};$script:manualProcess.StandardInput.Close()
            $script:manualOutputTask=$script:manualProcess.StandardOutput.ReadLineAsync()
        } else {
            $script:manualProcess=Start-Process -FilePath "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -ArgumentList $arguments -WindowStyle Hidden -PassThru
        }
        $script:manualMode=$mode;Write-AuditLog $mode 'Prueba manual iniciada en ventana independiente.'
    } catch {$script:manualOutputTask=$null;if ($script:manualProcess) {try {if (!$script:manualProcess.HasExited) {$script:manualProcess.Kill()}} catch {};try {$script:manualProcess.Dispose()} catch {};$script:manualProcess=$null};Write-AuditLog $mode 'No se pudo iniciar prueba.' $_ 'ERROR';[void][Windows.Forms.MessageBox]::Show($form,'No se pudo iniciar la prueba. Consulta el log del equipo.','Prueba de hardware')}
}
$script:reportProcess=$null;$script:closeAfterReport=$false
function Start-FullReport {
    if ($Demo -or ($script:reportProcess -and !$script:reportProcess.HasExited)) {return}
    try {
        $json=Get-AdvancedContext | ConvertTo-Json -Depth 10 -Compress;$bytes=[Text.Encoding]::UTF8.GetBytes($json)
        if ($bytes.Length -gt 2MB) {throw 'Resumen demasiado grande.'}
        $start=New-Object Diagnostics.ProcessStartInfo
        $start.FileName="$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
        $start.Arguments='-NoProfile -STA -WindowStyle Hidden -ExecutionPolicy Bypass -File "'+(Join-Path $PSScriptRoot 'pruebas_hardware.ps1')+'" -Mode informe -SnapshotStdin -LogPath "'+$script:AuditLogPath+'" -SessionId '+$script:AuditSession+' -ReportDirectory "'+(Join-Path $PSScriptRoot 'snapshoot')+'"'
        $start.UseShellExecute=$false;$start.CreateNoWindow=$true;$start.RedirectStandardInput=$true
        $script:reportProcess=New-Object Diagnostics.Process;$script:reportProcess.StartInfo=$start
        [void]$script:reportProcess.Start();$script:reportProcess.StandardInput.WriteLine([Convert]::ToBase64String($bytes));$script:reportProcess.StandardInput.Close()
        Write-AuditLog 'informe-completo' 'Generación solicitada después de la captura.'
    } catch {if ($script:reportProcess) {try {if (!$script:reportProcess.HasExited) {$script:reportProcess.Kill()}} catch {};try {$script:reportProcess.Dispose()} catch {};$script:reportProcess=$null};Write-AuditLog 'informe-completo' 'No se pudo iniciar informe.' $_ 'ERROR';[void][Windows.Forms.MessageBox]::Show($form,'La foto se ha guardado, pero no se pudo iniciar el informe. Consulta el log.','Informe completo')}
}
function Hit($kind,$value,$r) {$script:hits+=@{Kind=$kind;Value=$value;Rect=$r}}
function Button($g,$label,$r,$kind,$value='') {
    $buttonColor='#1b344a'
    Fill $g $r ([Drawing.ColorTranslator]::FromHtml($buttonColor));Border $g $r ([Drawing.Color]::SlateGray)
    $textRect=$r
    if ($kind -eq 'test-pantalla') {
        $label='Pantalla';$pen=New-Object Drawing.Pen([Drawing.Color]::WhiteSmoke,1.3)
        $g.DrawRectangle($pen,($r.X+4),($r.Y+5),12,8);$g.DrawLine($pen,($r.X+10),($r.Y+13),($r.X+10),($r.Y+17));$g.DrawLine($pen,($r.X+6),($r.Y+17),($r.X+14),($r.Y+17));$pen.Dispose()
        $textRect=Rect ($r.X+18) $r.Y ($r.Width-18) $r.Height
    }
    if ($kind -eq 'test-inventario') {$textRect=Rect ($r.X+20) $r.Y ($r.Width-20) $r.Height}
    $ink=[Drawing.Color]::WhiteSmoke
    if ($kind -like 'test-*') {$verdict=$script:testResults[$kind.Substring(5)];if ($verdict -eq 'OK') {$label+=' ✓ OK';$ink=[Drawing.Color]::LightGreen} elseif ($verdict -eq 'F') {$label+=' ✕ F';$ink=[Drawing.Color]::Tomato}}
    Text $g $label 12 $ink $textRect $true $true
    Hit $kind $value $r
}
function Device {
    if ($script:deviceOverride) {return $script:deviceOverride}
    if ($script:data.ContainsKey('Equipo') -and $script:data.Equipo.Meta.Device) {return $script:data.Equipo.Meta.Device}
    return 'Sobremesa'
}
function Get-OptionalHardware {
    $raw=$null;if ($script:data.ContainsKey('Opcionales') -and $script:data.Opcionales.Meta.Optional) {$raw=$script:data.Opcionales.Meta.Optional}
    $touch=$null;$battery=$null;$power=$null;$pending=($null -eq $raw);$evidence=@();$errors=@()
    if ($raw) {$touch=$raw.Touchpad;$battery=$raw.Battery;$power=$raw.ExternalPower;$evidence=@($raw.Evidence);$errors=@($raw.Errors)}
    if ($null -eq $battery -and $script:data.ContainsKey('Bateria') -and !$script:data.Bateria.Error) {$battery=[bool]$script:data.Bateria.Rows.Count}
    if ((Device) -eq 'Sobremesa' -and $battery -ne $true) {$power=$false}
    if ($null -eq $power) {if ($battery -eq $true -or (Device) -in @('Portátil','Mini PC','Tablet','Móvil')) {$power=$true;$evidence+='Alimentación externa según tipo de equipo/batería; no identifica físicamente el cargador'} elseif ((Device) -eq 'Sobremesa' -and $battery -ne $true) {$power=$false}}
    foreach ($key in @('touchpad','battery','external_power')) {if ($script:optionalOverrides -and $script:optionalOverrides.ContainsKey($key)) {switch ($key) {'touchpad' {$touch=$script:optionalOverrides[$key]} 'battery' {$battery=$script:optionalOverrides[$key]} 'external_power' {$power=$script:optionalOverrides[$key]}};$pending=$false;$evidence+='Corrección del técnico: '+$key}}
    return @{power_override=$(if ($script:optionalOverrides -and $script:optionalOverrides.ContainsKey('external_power')) {$script:optionalOverrides.external_power} else {$null});touchpad=$touch;battery=$battery;external_power=$power;pending=$pending;evidence=@($evidence);errors=@($errors);keyboards=@($(if ($raw) {$raw.Keyboards}));microphones=@($(if ($raw) {$raw.Microphones}));speakers=@($(if ($raw) {$raw.Speakers}));touchpads=@($(if ($raw) {$raw.Touchpads}))}
}
function Draw-Device($g,$kind,$r) {
    $pen=New-Object Drawing.Pen($script:cyan,2);$x=$r.X;$y=$r.Y;$w=$r.Width;$h=$r.Height
    try {
        switch ($kind) {
            'Portátil' {$g.DrawRectangle($pen,$x+7,$y+6,$w-14,$h-18);$g.DrawLine($pen,$x+3,$y+$h-6,$x+$w-3,$y+$h-6)}
            'Mini PC' {$g.DrawRectangle($pen,$x+4,$y+12,$w-8,$h-20);$g.DrawLine($pen,$x+8,$y+17,$x+$w-8,$y+17)}
            'Tablet' {$g.DrawRectangle($pen,$x+9,$y+3,$w-18,$h-6);$g.DrawEllipse($pen,$x+$w/2-1,$y+$h-7,2,2)}
            'Móvil' {$g.DrawRectangle($pen,$x+14,$y+3,$w-28,$h-6);$g.DrawLine($pen,$x+17,$y+7,$x+$w-17,$y+7)}
            default {$g.DrawRectangle($pen,$x+3,$y+7,$w-20,$h-19);$g.DrawRectangle($pen,$x+$w-13,$y+5,9,$h-10);$g.DrawLine($pen,$x+7,$y+$h-6,$x+23,$y+$h-6)}
        }
    } finally {$pen.Dispose()}
}
function Port-Display($port) {
    if ($script:portVerification -and $script:portVerification.ContainsKey($port.Name) -and $script:portVerification[$port.Name].display) {return [string]$script:portVerification[$port.Name].display}
    return [string]$port.Kind
}
function Port-Icon($kind) {
    switch -Regex ($kind) {'USB' {return '▱'} 'HDMI|DP|DisplayPort|VGA|DVI' {return '▰'} 'Audio|Auriculares|Micrófono|línea|S/PDIF' {return '♪'} 'RJ|Ethernet' {return '▤'} 'SD|Card' {return '▥'}; default {return '◇'}}
}
function Ports {
    $list=@();$types=@($script:catalog.ports)+@($script:customPorts)
    foreach ($type in $types) {for ($n=1;$n -le [int]$script:counts[$type];$n++) {$list+=@{Name="$type $n";Key="$type|$n";Kind=$type}}}
    return ,$list
}
function Set-Ports($counts,$manual=$true,$reset=$false) {
    $previous=$script:portKeys.Clone()
    $script:counts=$counts;$existing=@{}
    foreach ($port in (Ports)) {$existing[$port.Key]=$true;if (!$previous.ContainsKey($port.Key)) {$script:checks[$port.Key]=$false}}
    foreach ($key in @($script:checks.Keys)) {if (!$existing.ContainsKey($key) -or $reset) {$script:checks.Remove($key)}}
    $script:portKeys=$existing
    if ($manual) {$script:reviewed=$true}
}
$script:livePower=$null;$script:powerReadFailed=$false;$script:chargerSeen=@{};$script:chargerComplete=$false
$script:refreshing=$false
function Refresh-AllInfo {
 if(!$script:activationProcess){$script:lastActivationLine=$null}
 if ($Demo -or $script:photo -or $script:refreshing) {return}
 $script:refreshing=$true;$script:stamp=Get-Date -Format 'dd/MM/yyyy · HH:mm:ss'
 foreach ($name in @('Equipo','Licencia','RAM','Discos','Bateria','Webcam','Puertos','Opcionales')) {
  # A current read counts as fresh; never overlap or abandon a slow provider.
  if (@($script:jobs | Where-Object {$_.Name -eq $name -and (!$_.Done -or !$_.Handle.IsCompleted)}).Count) {continue}
  foreach ($old in @($script:jobs | Where-Object {$_.Name -eq $name})) {try {$old.PS.Dispose()} catch {}}
  $script:jobs=@($script:jobs | Where-Object {$_.Name -ne $name})
  $ps=[PowerShell]::Create();[void]$ps.AddScript($worker).AddArgument($name).AddArgument((Join-Path $PSScriptRoot 'recopilar.ps1')).AddArgument((Join-Path $PSScriptRoot 'catalogos.json')).AddArgument($script:AuditLogPath).AddArgument($script:AuditSession).AddArgument($script:AuditLogContext)
  $script:jobs+=[pscustomobject]@{Name=$name;PS=$ps;Handle=$ps.BeginInvoke();Started=[DateTime]::UtcNow;Done=$false}
 }
 Write-AuditLog 'actualizar' 'Recopilación completa solicitada; se conservan comprobaciones y ajustes del auditor.'
 $panel.Invalidate()
}
function Read-LivePower {
 $power=[Windows.Forms.SystemInformation]::PowerStatus;$flags=[int]$power.BatteryChargeStatus
 return @{online=$(switch ([string]$power.PowerLineStatus) {'Online' {$true};'Offline' {$false};default {$null}});charging=$(if ($flags -eq 255 -or ($flags -band 128)) {$null} else {[bool]($flags -band 8)});present=$(if ($flags -eq 255) {$null} else {![bool]($flags -band 128)});percent=$(if ($power.BatteryLifePercent -ge 0 -and $power.BatteryLifePercent -le 1) {[int][Math]::Round(100*$power.BatteryLifePercent)} else {$null})}
}
function Observe-Charger($power) {
 if (!$power -or $power.present -ne $true -or $power.online -isnot [bool]) {return $false}
 $before=$script:chargerComplete
 $script:chargerSeen[[string]$power.online]=$true
 $script:chargerComplete=$script:chargerSeen.ContainsKey('True') -and $script:chargerSeen.ContainsKey('False')
 return ($script:chargerComplete -and !$before)
}
function Charger-Row {
 if ($script:chargerComplete) {return (Row 'PRUEBA CARGADOR' '✓ OK · conexión y desconexión detectadas' 'good')}
 return (Row 'PRUEBA CARGADOR' 'Pendiente · conecta y desconecta el cargador')
}
function Convert-LiveBatteryRows($rows,$power) {
 if (!$rows.Count -or !$power -or $power.present -eq $false -or $null -eq $power.online) {return ,@($rows)}
 $single=@($rows | Where-Object {$_.Label -match '^BATER[IÍ]A(?: \d+)?$'}).Count -eq 1
 $powerText=if ($power.online) {'Con cargador'} else {'Sin cargador'};$result=@();$found=$false
 foreach ($row in $rows) {
  $copy=$row.PSObject.Copy();$value=[string]$copy.Value
  if ($copy.Label -match '^BAT \d+ ESTADO$') {
   $found=$true;$parts=$value -split ' \| '
   if (!$power.online) {$parts[0]='Descargando'} elseif ($single -and $null -ne $power.charging) {$parts[0]=if ($power.charging) {'Cargando'} else {'En reposo'}} elseif ($parts[0] -eq 'Descargando') {$parts[0]='Con alimentación externa'}
   $tail=@();if ($parts.Count -gt 2) {$tail=@($parts[2..($parts.Count-1)])};$value=(@($parts[0],$powerText)+$tail) -join ' | '
  }
  if ($single -and $copy.Label -match '^BATER[IÍ]A(?: \d+)?$' -and $null -ne $power.percent) {$value=($value -replace 'Carga: [^|]+',("Carga: "+$power.percent+' % ')).Trim()}
  $copy.Value=$value;$result+=$copy
 }
 if (!$found) {$result+=Row 'ALIMENTACIÓN' $powerText}
 return ,@($result)
}
function Lines($name) {
    if ($name -eq 'Bateria') {
        $optional=Get-OptionalHardware
        if ($optional.battery -ne $true) {
            if ($optional.external_power -eq $true) {return @((Row 'ALIMENTACIÓN' 'Externa · comprobar adaptador y conector'))}
            return @()
        }
    }
    if ($name -eq 'Entrada') {
        $optional=Get-OptionalHardware;$rows=@()
        foreach ($item in @(@('microphones','MICRÓFONO'),@('speakers','ALTAVOCES'),@('keyboards','TECLADO'),@('touchpads','TOUCHPAD'))) {
            if ($item[0] -eq 'touchpads' -and $optional.touchpad -ne $true) {continue}
            $values=@($optional[$item[0]] | Where-Object {$_} | ForEach-Object {([string]$_ -replace '\s+',' ').Trim()} | Select-Object -Unique)
            if ($values.Count) {
                $value=$values[0];if ($value.Length -gt 76) {$value=$value.Substring(0,76)+'…'}
                if ($values.Count -gt 1) {$value+=' | +'+($values.Count-1)+' más'};$value+=' | Detectado'
            } elseif ($optional.pending) {$value='Consultando…'} elseif ($item[0] -eq 'touchpads') {$value='Nombre no disponible'} else {$value='No identificado'}
            $rows+=Row $item[1] $value
        }
        return ,$rows
    }
    if ($name -eq 'Pantalla') {
        if ($script:data.ContainsKey('Pantalla')) {return ,@($script:data.Pantalla.Rows | Select-Object -First 2)}
        if ($Demo) {return ,@((Row 'PANTALLA' '1920 × 1080 | Principal'))}
        $rows=@()
        try {
            $screens=@([Windows.Forms.Screen]::AllScreens | Sort-Object Primary -Descending)
            foreach ($screen in ($screens | Select-Object -First 2)) {$primary='';if ($screen.Primary) {$primary=' | Principal'};$rows+=Row 'PANTALLA' "$($screen.Bounds.Width) × $($screen.Bounds.Height)$primary"}
            if ($screens.Count -gt 2) {$rows=@($rows[0],(Row 'PANTALLAS' "$($screens.Count) conectadas"))}
        } catch { $rows+=Row 'PANTALLA' 'Resolución no disponible' }
        return ,$rows
    }
    if ($script:data.ContainsKey($name)) {if ($name -eq 'Bateria' -and !$Demo) {$rows=Convert-LiveBatteryRows @($script:data[$name].Rows) $script:livePower;return ,@($rows+@((Charger-Row)))};return ,@($script:data[$name].Rows)}
    return ,@((Row '' 'Consultando…'))
}
function Display-Text($row) {
    $label=$row.Label
    if ($row.Editable -and $row.Value -eq $script:customLabelKey -and $script:customLabel) {$label='CLAVE '+$script:customLabel}
    if ($label) {return "$label`: $($row.Value)"};return [string]$row.Value
}
function Measure-Text($g,$value,$size) {
    $f=Font $size
    try {return $g.MeasureString([string]$value,$f,2147483647,[Drawing.StringFormat]::GenericTypographic).Width+4} finally {$f.Dispose()}
}
function Port-Lines($g,$size,$width) {
    $lines=New-Object 'System.Collections.Generic.List[object]';$line=New-Object 'System.Collections.Generic.List[object]';$used=0
    foreach ($port in (Ports)) {
        $text="$(Port-Icon $port.Kind) $(Port-Display $port)";$w=(Measure-Text $g $text $size)+$size+22
        if ($line.Count -and $used+$w+10 -gt $width) {$lines.Add($line.ToArray());$line=New-Object 'System.Collections.Generic.List[object]';$used=0}
        $line.Add(@{Port=$port;Width=$w});$used+=$w+10
    }
    if ($line.Count) {$lines.Add($line.ToArray())}
    return ,$lines.ToArray()
}
function Layout($g,$size,$area,$steps,$separate=$false) {
    $pad=10;$gap=10;$heading=28
    $groups=@{};$widths=@{};$heights=@{}
    foreach ($name in @('Equipo','Licencia','Bateria','Pantalla','Webcam','Entrada','RAM','Discos','Puertos')) {
        $s=$size+[int]$steps[$name];$font=Font $s;$lineH=$font.GetHeight($g)*1.12;$font.Dispose()
        $rows=Lines $name;if ($name -eq 'Puertos') {$rows=@()}
        $width=1;foreach ($row in $rows) {$width=[Math]::Max($width,(Measure-Text $g (Display-Text $row) $s))}
        $n=$rows.Count
        if ($name -eq 'Puertos') {
            $portLines=Port-Lines $g $s ($area.Width-2*$pad);$n=[Math]::Max(1,$portLines.Count);if ($script:modelEntry) {$n++;$width=Measure-Text $g (Model-ExpectedText) $s}
            foreach ($line in $portLines) {$total=0;foreach ($item in $line) {$total+=$item.Width+10};$width=[Math]::Max($width,$total-10)}
            if (!(Ports).Count) {$width=[Math]::Max($width,(Measure-Text $g 'Sin tomas comprobadas · Pulsa Probar puertos' $s))}
        }
        $groups[$name]=@{Name=$name;Rows=$rows;Size=$s;LineH=$lineH;Height=($heading+$n*$lineH);Heading=$heading}
        $widths[$name]=$width;$heights[$name]=$groups[$name].Height
    }
    $left=@('Equipo');if (!$separate) {$left+='Licencia'}
    $left+=@('Pantalla','RAM')
    $right=@('Bateria','Webcam','Entrada') | Where-Object {$groups[$_].Rows.Count}
    $leftW=1;foreach ($name in $left) {$leftW=[Math]::Max($leftW,$widths[$name])}
    $rightW=1;foreach ($name in $right) {$rightW=[Math]::Max($rightW,$widths[$name])}
    $lw=$area.Width;$rw=0
    if ($right.Count) {$lw=($area.Width-$gap)*($leftW+2*$pad)/($leftW+$rightW+4*$pad);$rw=$area.Width-$gap-$lw}
    $lh=2*$pad;foreach ($name in $left) {$lh+=$heights[$name]}
    $rh=2*$pad;foreach ($name in $right) {$rh+=$heights[$name]}
    $topH=[Math]::Max($lh,$rh);$blocks=@(@{Rect=(Rect $area.X $area.Y $lw $topH);Names=$left})
    if ($right.Count) {$blocks+=@{Rect=(Rect ($area.X+$lw+$gap) $area.Y $rw $topH);Names=$right}}
    $y=$area.Y+$topH+$gap;$bottom=@();if ($separate) {$bottom+='Licencia'};$bottom+=@('Discos','Puertos')
    foreach ($name in $bottom) {$h=2*$pad+$heights[$name];$blocks+=@{Rect=(Rect $area.X $y $area.Width $h);Names=@($name)};$y+=$h+$gap}
    $fits=$y-$gap -le $area.Bottom
    foreach ($block in $blocks) {foreach ($name in $block.Names) {if ($widths[$name]+2*$pad -gt $block.Rect.Width) {$fits=$false}}}
    return @{Fits=$fits;Blocks=$blocks;Groups=$groups;Size=$size}
}
function Best-Layout($g,$area) {
    $best=$null
    foreach ($separate in @($false,$true)) {
        $low=1;$high=80
        while ($high-$low -gt 1) {$mid=[int][Math]::Floor(($low+$high)/2);$trial=Layout $g $mid $area @{} $separate;if ($trial.Fits) {$low=$mid} else {$high=$mid}}
        $trial=Layout $g $low $area @{} $separate
        if (!$best -or $trial.Size -gt $best.Size) {$best=$trial}
    }
    $applied=@{}
    foreach ($key in @($script:boost.Keys)) {
        for ($step=[int]$script:boost[$key];$step -gt 0;$step--) {
            $candidate=@{};foreach ($k in $applied.Keys) {$candidate[$k]=$applied[$k]};$candidate[$key]=$step
            $found=$false
            foreach ($separate in @($false,$true)) {$trial=Layout $g $best.Size $area $candidate $separate;if ($trial.Fits) {$best=$trial;$applied=$candidate;$found=$true;break}}
            if ($found) {break}
        }
    };$script:active=$applied;return $best
}
function Apply-ModelPorts {
 if (!$script:modelEntry) {return};Stop-PortMonitor;$script:monitorDisabled=$false;$script:testResults['puertos']='';$script:titles.Puertos='Puertos Disponibles'
 $values=@{};$entry=$script:modelEntry
 if ($entry.counts -is [Collections.IDictionary]) {foreach ($key in $entry.counts.Keys) {$values[$key]=[int]$entry.counts[$key]}} else {foreach ($property in $entry.counts.PSObject.Properties) {$values[$property.Name]=[int]$property.Value}}
 $script:customPorts=@($entry.custom_types);Set-Ports $values $false
 $verification=@{};foreach ($p in (Ports)) {$old=$null;if ($script:portVerification) {$old=$script:portVerification[$p.Name]};$verification[$p.Name]=$(if ($old) {$old} else {[pscustomobject]@{label=$p.Name;kind=$p.Kind;verified=$false;evidence=''}})};$script:portVerification=$verification
}
function Show-ModelsMenu {
 $menu=New-Object Windows.Forms.ContextMenuStrip
 [void]$menu.Items.Add('Editar modelo actual',$null,{Apply-ModelCatalog $true})
 [void]$menu.Items.Add('Todos los modelos / versiones',$null,{Show-ModelsLibrary})
 $menu.Show([Windows.Forms.Cursor]::Position)
}
function Show-ModelsLibrary {
 if ($script:manualProcess) {return}
 Stop-PortMonitor;$script:modelDialogOpen=$true
 $dialog=New-Object Windows.Forms.Form;$dialog.Text='Modelos registrados y versiones';$dialog.Size=New-Object Drawing.Size(1000,650);$dialog.StartPosition='CenterParent'
 $table=New-Object Windows.Forms.ListView;$table.Dock='Fill';$table.View='Details';$table.FullRowSelect=$true;$table.MultiSelect=$false
 [void]$table.Columns.Add('Marca',120);[void]$table.Columns.Add('Modelos',330);[void]$table.Columns.Add('Versión',180);[void]$table.Columns.Add('Puertos',300)
 $search=New-Object Windows.Forms.TextBox;$search.Dock='Top'
 $load={
  $table.Items.Clear()
  foreach ($entry in (Get-ModelEntries (Join-Path $PSScriptRoot 'modelos_puertos.json') $script:modelUserPath)) {
   $label=$entry.manufacturer+' '+$entry.models[0]+' '+$entry.variant
   if ($search.Text -and $label.IndexOf($search.Text,[StringComparison]::OrdinalIgnoreCase) -lt 0) {continue}
   $item=New-Object Windows.Forms.ListViewItem([string]$entry.manufacturer);[void]$item.SubItems.Add([string]$entry.models[0]);[void]$item.SubItems.Add([string]$entry.variant);[void]$item.SubItems.Add(($entry.counts | ConvertTo-Json -Compress));$item.Tag=$entry;[void]$table.Items.Add($item)
  }
 }
 $buttons=New-Object Windows.Forms.FlowLayoutPanel;$buttons.Dock='Bottom';$buttons.Height=45
 foreach ($spec in @(@('Editar',$false),@('Crear versión',$true))) {
  $button=New-Object Windows.Forms.Button;$button.Text=$spec[0];$button.Tag=$spec[1];$button.Width=140
  $button.Add_Click({param($sender,$eventArgs)
   if (!$table.SelectedItems.Count) {return};$entry=$table.SelectedItems[0].Tag
   $identity=@{manufacturer=(Normalize-ModelBrand $entry.manufacturer);model=(Normalize-ModelText $entry.models[0]);sku=(Normalize-ModelText $entry.sku);category=$entry.category}
   Show-ModelCatalogDialog $identity $entry ([bool]$sender.Tag);& $load
  });$buttons.Controls.Add($button)
 }
 $search.Add_TextChanged($load);$dialog.Controls.Add($table);$dialog.Controls.Add($search);$dialog.Controls.Add($buttons)
 try {& $load;[void]$dialog.ShowDialog($form)} catch {Write-AuditLog 'catalogo-modelos' 'Error en editor de modelos.' $_ 'ERROR'} finally {$dialog.Dispose();$script:modelDialogOpen=$false;$script:modelChecked='';Apply-ModelCatalog}
}
function Add-ModelPortInput($kind,$value) {
 if ($script:modelInputs.ContainsKey($kind)) {return}
 $row=New-Object Windows.Forms.FlowLayoutPanel;$row.Width=590;$row.Height=34
 $label=New-Object Windows.Forms.Label;$label.Text=$kind;$label.Width=420;$label.Height=30
 $spin=New-Object Windows.Forms.NumericUpDown;$spin.Minimum=0;$spin.Maximum=32;$spin.Width=85;$spin.Value=[decimal]$value
 $row.Controls.AddRange(@($label,$spin));$script:modelFlow.Controls.Add($row);$script:modelInputs[$kind]=$spin
}
function Show-ModelCatalogDialog($identity,$entry,$newVersion=$false) {
 Stop-PortMonitor
 $script:modelInputs=@{};$script:modelFlow=New-Object Windows.Forms.FlowLayoutPanel
 $script:modelFlow.Dock='Fill';$script:modelFlow.AutoScroll=$true;$script:modelFlow.FlowDirection='TopDown';$script:modelFlow.WrapContents=$false
 $dialog=New-Object Windows.Forms.Form;$dialog.Text='Configurar modelo: '+$identity.manufacturer+' '+$identity.model;$dialog.Size=New-Object Drawing.Size(720,650);$dialog.StartPosition='CenterParent';$dialog.BackColor=$script:card;$dialog.ForeColor=[Drawing.Color]::WhiteSmoke
 $note=New-Object Windows.Forms.Label;$note.Dock='Top';$note.Height=100;$note.Text='Cuenta las tomas físicas. 0 elimina. No cuentes DisplayPort sobre USB-C como otra toma. Estos datos no aprueban las pruebas.'+"`r`n"+$identity.manufacturer+' / '+$identity.model+' | SKU: '+$identity.sku+' | '+$identity.category
 if ($entry -and $entry.optional_ports) {$note.Text+="`r`nOpcionales: "+((@($entry.optional_ports) -join '; ') -replace '^(.{300}).+$','$1…')}
 $variantLabel=New-Object Windows.Forms.Label;$variantLabel.Dock='Top';$variantLabel.Height=22;$variantLabel.Text='Variante / formato (opcional)'
 $variant=New-Object Windows.Forms.TextBox;$variant.Dock='Top';$variant.MaxLength=120;if ($entry -and !$newVersion) {$variant.Text=[string]$entry.variant}
 $types=@($script:catalog.ports);if ($entry) {$types+=@($entry.custom_types)}
 foreach ($kind in $types) {$value=0;if (!$entry -and $script:baseProposal) {$value=[int]$script:baseProposal[$kind]};if ($entry -and $null -ne $entry.counts.$kind) {$value=[int]$entry.counts.$kind};Add-ModelPortInput $kind $value}
 $buttons=New-Object Windows.Forms.FlowLayoutPanel;$buttons.Dock='Bottom';$buttons.Height=48
 $save=New-Object Windows.Forms.Button;$save.Text='Guardar modelo';$save.Width=140;$save.DialogResult='OK'
 $cancel=New-Object Windows.Forms.Button;$cancel.Text='Ahora no';$cancel.Width=100;$cancel.DialogResult='Cancel'
 $add=New-Object Windows.Forms.Button;$add.Text='Otro tipo…';$add.Width=110
 $add.Add_Click({$name=([Microsoft.VisualBasic.Interaction]::InputBox('Nombre del puerto (máximo 40 caracteres)','Otro puerto','') -replace '\s+',' ').Trim();if ($name -and $name.Length -le 40) {Add-ModelPortInput $name 1}})
 $buttons.Controls.AddRange(@($save,$cancel,$add));$dialog.Controls.Add($script:modelFlow);$dialog.Controls.Add($variant);$dialog.Controls.Add($variantLabel);$dialog.Controls.Add($note);$dialog.Controls.Add($buttons);$dialog.AcceptButton=$save;$dialog.CancelButton=$cancel
 try {
  if ($dialog.ShowDialog($form) -eq 'OK') {
   $values=@{};$custom=@();foreach ($kind in $script:modelInputs.Keys) {$values[$kind]=[int]$script:modelInputs[$kind].Value;if ($kind -notin $script:catalog.ports) {$custom+=$kind}}
   if ($newVersion) {
    if (!$variant.Text.Trim()) {throw 'Escribe un nombre de versión nuevo.'}
    $versions=Find-ModelEntries $identity (Join-Path $PSScriptRoot 'modelos_puertos.json') $script:modelUserPath
    if (@($versions | Where-Object {$_.variant -eq $variant.Text.Trim()}).Count) {throw 'Ya existe esa versión; elige otro nombre o edita la existente.'}
   }
   $saved=Save-ModelEntry $script:modelUserPath $identity $values $custom $variant.Text $null $(if (!$newVersion) {$entry} else {$null})
   if ($newVersion -and $entry) {$saved.models=@($entry.models);$saved=Save-ModelEntry $script:modelUserPath $identity $values $custom $variant.Text $null $saved}
   $current=Get-ModelIdentity $script:data.Equipo.Meta.Manufacturer $script:data.Equipo.Meta.Model $script:data.Equipo.Meta.SKU (Device) $script:data.Equipo.Meta.ProductVersion
   if ($current -and $current.model -in @($saved.models | ForEach-Object {Normalize-ModelText $_})) {$script:modelEntry=$saved;Apply-ModelPorts}
   Write-AuditLog 'catalogo-modelos' ('Modelo registrado por auditor: '+$identity.model+'; SKU='+$identity.sku)
  }
 } catch {Write-AuditLog 'catalogo-modelos' 'No se pudo guardar modelo; archivo conservado.' $_ 'ERROR';[void][Windows.Forms.MessageBox]::Show($dialog,'No se pudo guardar en el USB. Consulta el log; puedes reintentar desde Modelo.','Modelo no guardado')}
 finally {$dialog.Dispose();$script:modelInputs=@{};$panel.Invalidate()}
}
function Apply-ModelCatalog([bool]$force=$false) {
 if ($Demo -or $script:modelDialogOpen -or !$script:data.ContainsKey('Equipo') -or $script:data.Equipo.Error -or $script:photo -or $script:manualProcess) {return}
 $meta=$script:data.Equipo.Meta;$identity=Get-ModelIdentity $meta.Manufacturer $meta.Model $meta.SKU (Device) $meta.ProductVersion
 if (!$identity) {return}
 $key=@($identity.manufacturer,$identity.model,$identity.sku,$identity.category) -join '|'
 if (!$force -and $script:modelChecked -eq $key) {return};if ($script:modelChecked -ne $key) {$script:modelEntry=$null};$script:modelChecked=$key
 try {
  $candidates=Find-ModelEntries $identity (Join-Path $PSScriptRoot 'modelos_puertos.json') $script:modelUserPath
  if ($candidates.Count -eq 1 -and !$force) {$script:modelEntry=$candidates[0];Apply-ModelPorts;if (!$script:deviceOverride) {$script:deviceOverride=@{portatil='Portátil';sobremesa='Sobremesa';minipc='Mini PC';tablet='Tablet';movil='Móvil'}[$script:modelEntry.category]};$panel.Invalidate();return}
  $entry=$null;if ($force -and $script:modelEntry) {$entry=$script:modelEntry} elseif ($candidates.Count -eq 1) {$entry=$candidates[0]}
  $script:modelDialogOpen=$true
  if ($candidates.Count -gt 1 -and !$force) {
   $picker=New-Object Windows.Forms.Form;$picker.Text='Elegir variante';$picker.Size=New-Object Drawing.Size(560,170);$picker.StartPosition='CenterParent'
   $combo=New-Object Windows.Forms.ComboBox;$combo.Dock='Top';$combo.DropDownStyle='DropDownList'
   foreach ($candidate in $candidates) {[void]$combo.Items.Add($(if ($candidate.variant) {$candidate.variant} else {$candidate.models[0]}))};[void]$combo.Items.Add('Registrar otra variante');$combo.SelectedIndex=0
   $ok=New-Object Windows.Forms.Button;$ok.Text='Elegir';$ok.Dock='Bottom';$ok.DialogResult='OK';$picker.Controls.Add($combo);$picker.Controls.Add($ok)
   $answer=$picker.ShowDialog($form);$selected=$combo.SelectedIndex;$picker.Dispose()
   if ($answer -ne 'OK') {return}
   if ($selected -lt $candidates.Count) {$chosen=$candidates[$selected];$script:modelEntry=$chosen;$script:deviceOverride=@{portatil='Portátil';sobremesa='Sobremesa';minipc='Mini PC';tablet='Tablet';movil='Móvil'}[$chosen.category];$identity.category=$chosen.category;$script:modelChecked=@($identity.manufacturer,$identity.model,$identity.sku,$identity.category) -join '|';Apply-ModelPorts;return}
  }
  if (!$entry -and !$force -and @($script:jobs | Where-Object {$_.Name -eq 'Puertos' -and !$_.Done}).Count) {$script:modelChecked='';return}
  Show-ModelCatalogDialog $identity $entry
 } catch {Write-AuditLog 'catalogo-modelos' 'No se pudo leer catálogo; archivo conservado.' $_ 'ERROR'}
 finally {$script:modelDialogOpen=$false;$panel.Invalidate()}
}

function Apply-PortProfile {
    return # Display only physically tested connectors.
    if ($Demo -or $script:reviewed -or $script:profileLoaded -or !$script:data.ContainsKey('Equipo')) {return}
    if (!$script:profileChecked) {
        $meta=$script:data.Equipo.Meta
        $script:portIdentity=Get-PortIdentity $meta.Manufacturer $meta.Model $meta.SKU
        $script:profileChecked=$true
        if ($script:portIdentity) {
            try {
                $profile=Get-PortProfile $script:profilePath $script:portIdentity
                if ($profile) {
                    $script:customPorts=@($profile.custom_types);Set-Ports $profile.counts $false
                    $script:profileLoaded=$true
                    Write-AuditLog 'perfil-puertos' 'Cargado perfil de cantidades del técnico; revisar la unidad.'
                }
            } catch {Write-AuditLog 'perfil-puertos' 'No se pudo cargar el perfil; se mantiene detección.' $_ 'WARN'}
        }
    }
    if (!$script:profileLoaded -and $script:portIdentity) {
        $counts=@{};if ($null -ne $script:baseProposal) {$counts=$script:baseProposal.Clone()};$hints=Get-VideoModelHints $script:portIdentity
        foreach ($key in $hints.Keys) {$counts[$key]=[Math]::Max([int]$counts[$key],[int]$hints[$key])}
        if ($counts.Count) {Set-Ports $counts $false}
    }
}
function Show-PortDialog {
    $dialog=New-Object Windows.Forms.Form;$dialog.Text='Puertos disponibles · Configurar';$dialog.Size=New-Object Drawing.Size(700,650)
    $dialog.StartPosition='CenterParent';$dialog.BackColor=$script:card;$dialog.ForeColor=[Drawing.Color]::WhiteSmoke
    $table=New-Object Windows.Forms.TableLayoutPanel;$table.Dock='Fill';$table.RowCount=5
    [void]$table.RowStyles.Add((New-Object Windows.Forms.RowStyle('Absolute',65)));[void]$table.RowStyles.Add((New-Object Windows.Forms.RowStyle('Absolute',32)))
    [void]$table.RowStyles.Add((New-Object Windows.Forms.RowStyle('Percent',100)));[void]$table.RowStyles.Add((New-Object Windows.Forms.RowStyle('Absolute',36)));[void]$table.RowStyles.Add((New-Object Windows.Forms.RowStyle('Absolute',42)))
    $note=New-Object Windows.Forms.Label;$note.Text='Propuesta inicial editable. 0 elimina; aumenta la cantidad para añadir. Checks pendientes hasta prueba o confirmación manual. No dupliques USB-C/Thunderbolt.';$note.Dock='Fill';if ($script:portIdentity) {$note.Text+=" Perfil: $($script:portIdentity.model) | SKU: $($script:portIdentity.sku)"}
    $search=New-Object Windows.Forms.TextBox;$search.Dock='Fill'
    $flow=New-Object Windows.Forms.FlowLayoutPanel;$flow.Dock='Fill';$flow.AutoScroll=$true;$flow.FlowDirection='TopDown';$flow.WrapContents=$false
    $script:portInputs=@{};$script:portPanels=@{}
    $types=@($script:catalog.ports)+@($script:customPorts)
    foreach ($kind in $types) {
        $rowPanel=New-Object Windows.Forms.Panel;$rowPanel.Width=620;$rowPanel.Height=32
        $label=New-Object Windows.Forms.Label;$label.Text="$(Port-Icon $kind) $kind";if ($kind -eq 'Audio') {$label.Text='♪ Audio (jack)'};if ($kind -eq 'RJ45') {$label.Text='▤ RJ-45 (LAN)'}
        $label.Location=New-Object Drawing.Point(4,4);$label.Size=New-Object Drawing.Size(450,28)
        $spin=New-Object Windows.Forms.NumericUpDown;$spin.Minimum=0;$spin.Maximum=32;$spin.Value=[int]$script:counts[$kind];$spin.Location=New-Object Drawing.Point(480,2)
        $rowPanel.Controls.AddRange(@($label,$spin));$flow.Controls.Add($rowPanel);$script:portInputs[$kind]=$spin;$script:portPanels[$kind]=$rowPanel
    }
    $search.Add_TextChanged({foreach ($name in $script:portPanels.Keys) {$script:portPanels[$name].Visible=($name.IndexOf($search.Text,[StringComparison]::OrdinalIgnoreCase) -ge 0 -or ($name -eq 'RJ45' -and 'RJ-45 LAN'.IndexOf($search.Text,[StringComparison]::OrdinalIgnoreCase) -ge 0))}})
    $add=New-Object Windows.Forms.Button;$add.Text='Añadir tipo personalizado…';$add.Dock='Fill'
    $add.Add_Click({
        $name=([Microsoft.VisualBasic.Interaction]::InputBox('Nombre del puerto (máx. 40 caracteres)','Otro conector','') -replace '\s+',' ').Trim()
        if ($name.Length -gt 40) {$name=$name.Substring(0,40)}
        if ($name) {$script:newPortName=$name;$dialog.DialogResult='Retry';$dialog.Close()}
    })
    $buttons=New-Object Windows.Forms.FlowLayoutPanel;$buttons.Dock='Fill'
    $reset=New-Object Windows.Forms.CheckBox;$reset.Text='Desmarcar todos';$reset.Width=145
    $saveProfile=New-Object Windows.Forms.CheckBox;$saveProfile.Text='Guardar perfil del modelo/SKU';$saveProfile.Width=250
    $saveProfile.Enabled=(!$Demo -and $null -ne $script:portIdentity);$saveProfile.Checked=$saveProfile.Enabled
    $ok=New-Object Windows.Forms.Button;$ok.Text='Aplicar';$ok.DialogResult='OK'
    $cancel=New-Object Windows.Forms.Button;$cancel.Text='Cancelar';$cancel.DialogResult='Cancel'
    $buttons.Controls.AddRange(@($reset,$saveProfile,$ok,$cancel));$table.Controls.Add($note,0,0);$table.Controls.Add($search,0,1);$table.Controls.Add($flow,0,2);$table.Controls.Add($add,0,3);$table.Controls.Add($buttons,0,4)
    $dialog.Controls.Add($table);$dialog.AcceptButton=$ok;$dialog.CancelButton=$cancel
    $script:newPortName='';$answer=$dialog.ShowDialog($form)
    if ($answer -eq 'OK') {$values=@{};foreach ($name in $script:portInputs.Keys) {$values[$name]=[int]$script:portInputs[$name].Value};Set-Ports $values $true $reset.Checked
        if ($saveProfile.Checked -and $script:portIdentity -and !$Demo) {
            try {Save-PortProfile $script:profilePath $script:portIdentity $script:counts $script:customPorts}
            catch {Write-AuditLog 'perfil-puertos' 'Cambios aplicados a la sesión pero perfil no guardado.' $_ 'ERROR';[void][Windows.Forms.MessageBox]::Show($dialog,'No se pudo guardar el perfil en el USB. Consulta el log.','Perfil no guardado')}
        }
    }
    elseif ($answer -eq 'Retry' -and $script:newPortName) {
        # A custom addition is staged and only committed if the next dialog is applied.
        $previousCustom=@($script:customPorts);$oldCounts=$script:counts.Clone()
        $name=$script:newPortName;if ($types -notcontains $name) {$script:customPorts+=$name};$script:counts[$name]=[Math]::Min(32,1+[int]$script:counts[$name])
        $dialog.Dispose();$applied=Show-PortDialog
        if (!$applied) {$script:customPorts=$previousCustom;$script:counts=$oldCounts};return $applied
    }
    $dialog.Dispose();$panel.Invalidate();return ($answer -eq 'OK')
}
$snapshotTimer=New-Object Windows.Forms.Timer
$snapshotTimer.Interval=180
$snapshotTimer.Add_Tick({
    $snapshotTimer.Stop()
    if (!$script:photo -or $script:closing) {return}
    try {$script:lastSnapshot=Save-AuditSnapshot $panel $script:sn (Join-Path $PSScriptRoot 'snapshoot');Start-FullReport}
    catch {
        Write-AuditLog 'captura' 'No se pudo guardar la captura.' $_ 'ERROR'
        [Windows.Forms.Cursor]::Show()
        try {[void][Windows.Forms.MessageBox]::Show($form,'No se ha guardado la foto en snapshoot. Comprueba el espacio y los permisos del USB.','Error al guardar captura','OK','Warning')}
        finally {if ($script:photo) {[Windows.Forms.Cursor]::Hide()}}
    }
})
function Set-Photo($enabled) {
    $entering=$enabled -and !$script:photo
    if (!$enabled) {$snapshotTimer.Stop()}
    if ($entering) {$snapshotTimer.Start()}
    $script:photo=$enabled;$script:hover='';$script:labelHover=''
    $panel.Cursor=[Windows.Forms.Cursors]::Default
    $panel.Invalidate()
}
function Show-LicenseMenu($point,$key) {
    $menu=New-Object Windows.Forms.ContextMenuStrip
    foreach ($caption in @($script:catalog.license_labels)+@('Texto libre…')) {
        $item=$menu.Items.Add($caption);$item.Tag=@{Caption=$caption;Key=$key}
        $item.Add_Click({
            $value=$this.Tag.Caption
            if ($value -eq 'Texto libre…') {$value=[Microsoft.VisualBasic.Interaction]::InputBox('Etiqueta de la clave (máx. 60 caracteres)','Anotación manual','')}
            $value=($value -replace '\s+',' ').Trim().TrimEnd(':');if ($value.Length -gt 60) {$value=$value.Substring(0,60)}
            if ($value) {$script:customLabel=$value -replace '^CLAVE\s+','';if ($value -eq 'REGISTRO') {$script:customLabel=''};$script:customLabelKey=$this.Tag.Key;$panel.Invalidate()}
        })
    }
    $menu.Add_Closed({$this.Dispose()});$menu.Show($panel,$point)
}
$panel.Add_Paint({
    param($sender,$eventArgs)
    $g=$eventArgs.Graphics;$g.SmoothingMode=[Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint=[Drawing.Text.TextRenderingHint]::ClearTypeGridFit
    $script:hits=@();$w=$panel.ClientSize.Width;$h=$panel.ClientSize.Height;$margin=16
    $snH=[Math]::Max(48,[Math]::Min(90,$h*.085));$top=52+$snH+8;$bottom=$h-40-$snH
    $area=Rect $margin $top ($w-2*$margin) ($bottom-$top-8)
    $titleSize=23;while ($titleSize -gt 10 -and (Measure-Text $g 'CARACTERÍSTICAS DEL EQUIPO' $titleSize) -gt ($w-230)) {$titleSize--}
    Text $g 'CARACTERÍSTICAS DEL EQUIPO' $titleSize ([Drawing.Color]::WhiteSmoke) (Rect 16 6 ($w-230) 30)
    Text $g "DEPARTAMENTO DE AUDITORÍA   |   $script:stamp" 11 $script:muted (Rect 16 34 ([Math]::Max(100,$w-370)) 18) $false
    $deviceRect=Rect ($w-64) 6 48 44;Fill $g $deviceRect ([Drawing.ColorTranslator]::FromHtml('#172a37'));Draw-Device $g (Device) $deviceRect
    if (!$script:photo) {Hit 'device' '' $deviceRect;Button $g $(if ($script:refreshing) {'Actualizando…'} else {'↻ Actualizar'}) (Rect ($w-205) 7 130 26) 'refresh'}
    $notice='';if ($Demo) {$notice='DEMO · DATOS FICTICIOS'} elseif (@($script:jobs | Where-Object {!$_.Done -and $_.Name -ne 'Opcionales'}).Count) {$notice='CONSULTANDO…'} elseif (@($script:data.Values | Where-Object {$_.Error}).Count) {$notice='LECTURA CON INCIDENCIAS'}
    if ($script:reportProcess -and !$script:reportProcess.HasExited -and !$script:photo) {$notice='GENERANDO INFORME · ESPERA ANTES DE SALIR'}
    if ($notice) {Text $g $notice 11 ([Drawing.Color]::Orange) (Rect ($w-340) 35 270 16)}
    $snSize=[Math]::Min(90,$h*.07);$snText='SN: '+$script:sn
    while ($snSize -gt 1 -and (Measure-Text $g $snText $snSize) -gt $w-380) {$snSize--}
    Text $g $snText $snSize ([Drawing.Color]::WhiteSmoke) (Rect 70 52 ($w-140) $snH) $true $true
    Text $g $snText $snSize ([Drawing.Color]::WhiteSmoke) (Rect 70 $bottom ($w-140) $snH) $true $true
    $layout=Best-Layout $g $area;$script:lastLayout=$layout
    foreach ($block in $layout.Blocks) {
        $r=$block.Rect;Fill $g $r $script:card;Border $g $r ([Drawing.ColorTranslator]::FromHtml('#23364a'))
        $y=$r.Y+10
        foreach ($name in $block.Names) {
            $group=$layout.Groups[$name];$s=$group.Size
            $reserve=36;if ($name -eq 'Puertos') {$reserve=380};if ($name -eq 'Licencia' -and !$script:photo) {$reserve=240}
            $cardTitle=$script:titles[$name];if ($name -eq 'Bateria' -and (Get-OptionalHardware).battery -ne $true) {$cardTitle='CARGADOR'}
            $titleColor=$script:cyan;if ($name -eq 'Puertos') {if ($script:testResults['puertos'] -eq 'OK') {$titleColor=[Drawing.Color]::LightGreen} elseif ($script:testResults['puertos'] -eq 'F') {$titleColor=[Drawing.Color]::Tomato}}
            Text $g $cardTitle 12 $titleColor (Rect ($r.X+10) $y ($r.Width-20-$reserve) 26)
            if (!$script:photo) {
                $x=$r.Right-34;if ($name -eq 'Puertos') {$x-=220}
                Button $g '+' (Rect $x $y 24 24) 'plus' $name
            }
            if ($name -eq 'Licencia' -and !$script:photo) {Button $g $(if($script:activationProcess){'Comprobando…'}else{'Comprobar activación'}) (Rect ($r.Right-230) $y 190 24) 'activation'}
            if ($name -eq 'Puertos') {
                $netRect=Rect ($r.Right-220) $y 210 25;$color=$script:muted
                if ($script:net -eq 'ok') {$color=[Drawing.Color]::LightGreen}
                if ($script:net -eq 'failed') {$color=[Drawing.Color]::Orange}
                if ($script:net -eq 'running') {$color=$script:cyan}
                if ($script:hover -eq 'internet') {Fill $g $netRect ([Drawing.Color]::FromArgb(90,35,45));Border $g $netRect ([Drawing.Color]::Crimson) 3;$color=[Drawing.Color]::Salmon}
                else {Fill $g $netRect ([Drawing.Color]::FromArgb(25,45,55));Border $g $netRect $color}
                Text $g '▤ Conexión a internet' 12 $color (Rect ($netRect.X+7) $netRect.Y ($netRect.Width-30) $netRect.Height)
                if ($script:net -eq 'ok') {Text $g '✓' 19 ([Drawing.Color]::LightGreen) (Rect ($netRect.Right-24) $netRect.Y 22 25) $true $true}
                if (!$script:photo) {Hit 'internet' '' $netRect;Button $g 'Modelos' (Rect ($r.Right-340) $y 80 24) 'configure'}
                $y+=28;$portLines=Port-Lines $g $s ($r.Width-20)
                if ($script:modelEntry) {Text $g (Model-ExpectedText) $s $script:muted (Rect ($r.X+10) $y ($r.Width-20) $group.LineH);$y+=$group.LineH}
                if (!$portLines.Count) {Text $g 'Sin tomas comprobadas · Pulsa Probar puertos' $s $script:muted (Rect ($r.X+10) $y ($r.Width-20) $group.LineH)}
                foreach ($line in $portLines) {
                    $x=$r.X+10
                    foreach ($item in $line) {
                        $port=$item.Port;$pr=Rect $x $y $item.Width $group.LineH;$checked=[bool]$script:checks[$port.Key];if ($null -ne $script:portVerification) {$checked=[bool]($script:portVerification.ContainsKey($port.Name) -and $script:portVerification[$port.Name].verified)}
                        $color=$script:muted;$check='☐';if ($checked) {$color=[Drawing.Color]::LightGreen;$check='☑'}
                        Fill $g $pr ([Drawing.Color]::FromArgb(20,48,42))
                        Text $g "$check $(Port-Icon $port.Kind) $(Port-Display $port)" $s $color $pr
                        if (!$script:photo) {Hit 'port' $port.Key $pr};$x+=$item.Width+10
                    };$y+=$group.LineH
                };continue
            }
            $y+=28
            foreach ($row in $group.Rows) {
                $color=[Drawing.Color]::WhiteSmoke;if ($row.Tone -eq 'warning') {$color=[Drawing.Color]::Orange};if ($row.Tone -eq 'good') {$color=[Drawing.Color]::LightGreen}
                $rr=Rect ($r.X+10) $y ($r.Width-20) $group.LineH
                Text $g (Display-Text $row) $s $color $rr
                if ($row.Editable -and !$script:photo) {Hit 'license' $row.Value $rr}
                $y+=$group.LineH
            }
        }
    }
    if (!$script:photo) {
        $power=Rect ($w-64) ($bottom+($snH-48)/2) 48 48
        $color1=[Drawing.Color]::FromArgb(80,97,116);$color2=[Drawing.Color]::FromArgb(20,29,42)
        if ($script:hover -eq 'power') {$color1=[Drawing.Color]::FromArgb(190,55,75);$color2=[Drawing.Color]::FromArgb(65,15,28);Border $g (Rect ($power.X-3) ($power.Y-3) 54 54) ([Drawing.Color]::Crimson) 3}
        $gradient=New-Object Drawing.Drawing2D.LinearGradientBrush($power,$color1,$color2,90.0)
        $g.FillRectangle($gradient,$power);$gradient.Dispose();Border $g $power ([Drawing.Color]::SlateGray)
        $pen=New-Object Drawing.Pen([Drawing.Color]::FromArgb(25,255,255,255),1)
        for ($dy=3;$dy -lt 46;$dy+=3) {$g.DrawLine($pen,$power.X+2,$power.Y+$dy,$power.Right-2,$power.Y+$dy-2)};$pen.Dispose()
        $pen=New-Object Drawing.Pen([Drawing.Color]::WhiteSmoke,2.7)
        $g.DrawArc($pen,($power.X+11),($power.Y+11),26,26,-50,280)
        $g.DrawLine($pen,($power.X+24),($power.Y+7),($power.X+24),($power.Y+24));$pen.Dispose()
        Hit 'power' '' $power
    }
        $modes=@('pantalla','audio','teclado','webcam','microfono');if ((Get-OptionalHardware).touchpad -eq $true) {$modes+='touchpad'};$modes+=@('wifi','bluetooth')
        $names=@{pantalla='▣ Pantalla';audio='♫ Audio';teclado='⌨ Teclado';webcam='◉ Webcam';microfono='● Micrófono';touchpad='Touchpad';wifi='Wi-Fi';bluetooth='Bluetooth'};$labels=@($modes | ForEach-Object {$names[$_]})
        $inventory=Rect (($w-128)/2) ($h-29) 128 23
        $leftW=[Math]::Min(660,$inventory.X-21)
        $x=16
        for ($i=0;$i -lt $modes.Count;$i++) {
             $bw=($leftW-5*($modes.Count-1))/$modes.Count
            $testRect=Rect $x ($h-29) $bw 23
            Button $g $labels[$i] $testRect ('test-'+$modes[$i])
            $x+=$bw+5
        }
        Button $g 'Auditoría avanzada' (Rect 16 ($bottom+$snH/2+2) 160 23) 'test-avanzada'
    if (!$script:photo) {
        Button $g 'Probar puertos' $inventory 'test-puertos'
        Button $g 'Dispositivos' (Rect ($w-128) ($h-29) 112 23) 'test-inventario'
        $pen=New-Object Drawing.Pen([Drawing.Color]::WhiteSmoke,1)
        $g.DrawRectangle($pen,($inventory.X+5),($inventory.Y+5),12,13)
        foreach ($dy in @(8,11,14)) {$g.DrawLine($pen,($inventory.X+7),($inventory.Y+$dy),($inventory.X+15),($inventory.Y+$dy))};$pen.Dispose()
        $photoRect=Rect ($w-262) ($h-29) 129 23;Button $g 'Modo foto · F8' $photoRect 'photo'
        if ($script:blink) {Border $g $photoRect $script:cyan 2}
    }
})
$panel.Add_MouseMove({
    # Event coordinates must be captured before a pipeline rebinds $_.
    $point=$_.Location;$hit=$script:hits | Where-Object {$_.Rect.Contains([single]$point.X,[single]$point.Y)} | Select-Object -First 1
    $new='';if ($hit) {$new=$hit.Kind}
    if ($new -ne $script:hover) {$script:hover=$new;$panel.Invalidate()}
    if ($hit) {$panel.Cursor=[Windows.Forms.Cursors]::Hand} else {$panel.Cursor=[Windows.Forms.Cursors]::Default}
    if ($hit -and $hit.Kind -eq 'license') {
        if ($script:labelHover -ne $hit.Value) {$script:labelHover=$hit.Value;Show-LicenseMenu $point $hit.Value}
    } else {$script:labelHover=''}
})
$panel.Add_MouseLeave({$script:hover='';$script:labelHover='';$panel.Invalidate()})
$panel.Add_MouseClick({
    if ($_.Button -ne 'Left') {return}
    $point=$_.Location;$hit=$script:hits | Where-Object {$_.Rect.Contains([single]$point.X,[single]$point.Y)} | Select-Object -First 1
    if (!$hit) {return}
    if ($script:photo -and $hit.Kind -notlike 'test-*') {return}
    switch ($hit.Kind) {
        'photo' {Set-Photo $true}
        'refresh' {Refresh-AllInfo}
        'activation' {Start-ActivationCheck}
        {$_ -like 'test-*'} {Start-ManualTest ($hit.Kind.Substring(5))}
        'configure' {Show-ModelsMenu}
        'port' {Stop-PortMonitor;if ($null -ne $script:portVerification) {$p=$null;foreach ($candidate in (Ports)) {if ($candidate.Key -eq $hit.Value) {$p=$candidate;break}};if ($p) {$before=$script:portVerification[$p.Name];$script:portVerification[$p.Name]=[pscustomobject]@{label=$p.Name;kind=$p.Kind;verified=![bool]($before -and $before.verified);socket=$(if ($before) {$before.socket} else {$null});location=$(if ($before) {$before.location} else {$null});stable_socket=[bool]($before -and $before.stable_socket);evidence='Valoración manual desde pantalla principal'};Write-AuditLog 'puertos' ('Valoración manual: '+$p.Name)};$script:reviewed=$true;break};if ($script:checks[$hit.Value]) {$script:checks.Remove($hit.Value)} else {$script:checks[$hit.Value]=$true};$script:reviewed=$true}
        'plus' {
            $name=$hit.Value;$current=[int]$script:active[$name];$script:boost[$name]=$current+2
            $panel.Invalidate();$panel.Update()
            if ([int]$script:active[$name] -le $current) {$script:boost[$name]=$current}
        }
        'device' {
            $menu=New-Object Windows.Forms.ContextMenuStrip
            foreach ($name in @('Portátil','Sobremesa','Mini PC','Tablet','Móvil')) {
                $item=$menu.Items.Add($name);$item.Checked=$name -eq (Device);$item.Add_Click({$script:deviceOverride=$this.Text;$panel.Invalidate()})
            }
            [void]$menu.Items.Add('-')
            foreach ($entry in @(@('touchpad','Touchpad'),@('battery','Batería'),@('external_power','Cargador / alimentación externa'))) {
                $sub=New-Object Windows.Forms.ToolStripMenuItem($entry[1]);[void]$menu.Items.Add($sub)
                foreach ($choice in @(@('Detección automática',$null),@('Presente (técnico)',$true),@('No presente (técnico)',$false))) {
                    $item=New-Object Windows.Forms.ToolStripMenuItem($choice[0]);$item.Tag=@{Key=$entry[0];Value=$choice[1]};[void]$sub.DropDownItems.Add($item)
                    $item.Add_Click({$key=$this.Tag.Key;$value=$this.Tag.Value;if ($null -eq $value) {$script:optionalOverrides.Remove($key)} else {$script:optionalOverrides[$key]=[bool]$value};Write-AuditLog 'hardware-opcional' ('Corrección técnico: '+$key+'='+$value);$panel.Invalidate()})
                }
            }
            $menu.Add_Closed({$this.Dispose()});$menu.Show($panel,$point)
        }
        'license' {Show-LicenseMenu $point $hit.Value}
        'internet' {
            if ($script:net -ne 'running') {
                if ($script:ping) {$script:ping.Dispose()}
                $script:ping=New-Object Net.NetworkInformation.Ping
                try {$script:pingTask=$script:ping.SendPingAsync('8.8.8.8',1500);$script:net='running'} catch {$script:net='failed';Write-AuditLog 'ping' 'No se pudo iniciar ping 8.8.8.8.' $_ 'WARN'}
            }
        }
        'power' {
            $answer=[Windows.Forms.MessageBox]::Show($form,'¿Quieres apagar este equipo?','Apagar unidad','YesNo','Question','Button2')
            if ($answer -eq 'Yes') {try {Start-Process -FilePath "$env:SystemRoot\System32\shutdown.exe" -ArgumentList @('/s','/t','0') -WindowStyle Hidden} catch {Write-AuditLog 'apagado' 'No se pudo solicitar el apagado.' $_ 'ERROR';[void][Windows.Forms.MessageBox]::Show('No se pudo solicitar el apagado.','Apagar unidad')}}
        }
    };$panel.Invalidate()
})
$timer=New-Object Windows.Forms.Timer;$timer.Interval=120;$script:ticks=0
$timer.Add_Tick({
    if ($script:modelDialogOpen) {return}
    Sync-PortMonitor
    if ($script:closing) {return}
    if ($script:reportProcess -and $script:reportProcess.HasExited) {
        $reportCode=$script:reportProcess.ExitCode;Write-AuditLog 'informe-completo' ("Finalizado; código="+$reportCode)
        if ($reportCode -ne 0) {[void][Windows.Forms.MessageBox]::Show($form,'No se pudo completar el informe. Consulta el log de incidencias.','Informe completo')}
        $script:reportProcess.Dispose();$script:reportProcess=$null
        if ($script:closeAfterReport) {$form.Close();return}
    }
    $changed=$false;$script:ticks++
    if ($script:activationProcess) {
      try {
       for($a=0;$a -lt 12 -and $script:activationTask -and $script:activationTask.IsCompleted;$a++){
        $line=$script:activationTask.GetAwaiter().GetResult();if($null -eq $line){$script:activationTask=$null;break};Receive-Activation $line;$changed=$true;$script:activationTask=$script:activationProcess.StandardOutput.ReadLineAsync()
       }
       if(([DateTime]::UtcNow-$script:activationStarted).TotalSeconds -gt 75){if(!$script:activationProcess.HasExited){$script:activationProcess.Kill()};Write-AuditLog 'activacion' 'Tiempo agotado (75 s).' $null 'WARN'}
       if($script:activationProcess.HasExited -and (!$script:activationTask -or $script:activationTask.IsCompleted)){$script:activationProcess.Dispose();$script:activationProcess=$null;$script:activationTask=$null;$changed=$true}
      } catch {Write-AuditLog 'activacion' 'Error leyendo estado.' $_ 'WARN';$script:activationProcess=$null}
    }
    if (!$Demo -and $script:ticks % 4 -eq 0) {
        try {
            $power=Read-LivePower
            if (Observe-Charger $power) {Write-AuditLog 'cargador' 'PRUEBA CARGADOR: OK · conexión y desconexión detectadas; no evalúa salud ni autonomía';$changed=$true}
            if (($power | ConvertTo-Json -Compress) -ne ($script:livePower | ConvertTo-Json -Compress)) {
                if (!$script:livePower -or $power.online -ne $script:livePower.online) {Write-AuditLog 'alimentacion' ('Cargador conectado: '+$power.online)}
                $script:livePower=$power;$changed=$true
            };$script:powerReadFailed=$false
        } catch {$script:livePower=$null;if (!$script:powerReadFailed) {Write-AuditLog 'alimentacion' 'Estado CA no disponible.' $_ 'WARN';$script:powerReadFailed=$true};$changed=$true}
    }
    if ($script:manualOutputTask) {
        for ($read=0;$read -lt 32 -and $script:manualOutputTask -and $script:manualOutputTask.IsCompleted;$read++) {
            try {$line=$script:manualOutputTask.GetAwaiter().GetResult();if ($null -eq $line) {$script:manualOutputTask=$null;break};Receive-PortResult $line;$script:manualOutputTask=$script:manualProcess.StandardOutput.ReadLineAsync()}
            catch {$script:manualOutputTask=$null;Write-AuditLog 'puertos-IPC' 'Error leyendo resultados de pruebas.' $_ 'WARN'}
        }
    }
    if ($script:manualProcess -and $script:manualProcess.HasExited -and !$script:manualOutputTask) {
        $code=$script:manualProcess.ExitCode;Write-AuditLog $script:manualMode ("Prueba cerrada; código="+$code) $null $(if ($code -in @(0,20,21)) {'INFO'} else {'ERROR'})
        if ($code -in @(20,21)) {$script:testResults[$script:manualMode]=$(if ($code -eq 20) {'OK'} else {'F'});Write-AuditLog $script:manualMode ('RESULTADO: '+$script:testResults[$script:manualMode]+'; origen='+$(if($script:testResultDetails.ContainsKey($script:manualMode)){$script:testResultDetails[$script:manualMode].method}else{'manual'}));$form.Activate();$changed=$true}
        if ($code -notin @(0,20,21)) {[void][Windows.Forms.MessageBox]::Show($form,'La prueba no pudo finalizar. Consulta el log del equipo en snapshoot.','Prueba de hardware')}
        $script:manualProcess.Dispose();$script:manualProcess=$null;Set-AuditSerial $script:sn
    }
    if ($script:ticks % 10 -eq 0) {Apply-ModelCatalog}
    if ($script:ticks % 6 -eq 0 -and !$script:photo) {$script:blink=!$script:blink;$changed=$true}
    foreach ($job in $script:jobs) {
        if ($job.Done) {continue}
        if ($job.Name -eq 'Discos' -and $job.PS.Streams.Information.Count -gt 0) {
            $early=$job.PS.Streams.Information[$job.PS.Streams.Information.Count-1].MessageData
            if ($early.Kind -eq 'Discos') {$script:data.Discos=$early;$changed=$true}
        }
        if ($job.Handle.IsCompleted) {
            try {
                $items=@($job.PS.EndInvoke($job.Handle));$result=$items | Where-Object {$_.PSObject.Properties.Name -contains 'Kind'} | Select-Object -Last 1
                if (!$result) {throw 'Sin resultado'};$script:data[$job.Name]=$result
                if($job.Name -eq 'Licencia' -and $script:lastActivationLine){Receive-Activation $script:lastActivationLine}
                if ($job.Name -eq 'Equipo') {$script:sn=Clean $result.Meta.SN;if ((!$script:manualProcess -or $script:manualProcess.HasExited) -and (!$script:reportProcess -or $script:reportProcess.HasExited)) {Set-AuditSerial $script:sn}}
                if ($job.Name -eq 'Puertos') {$script:baseProposal=$result.Meta.Counts}
                Apply-PortProfile
            } catch {Write-AuditLog 'recolector' ("Falló grupo="+$job.Name) $_ 'ERROR';$script:data[$job.Name]=[pscustomobject]@{Kind=$job.Name;Rows=@(Row '' 'NO DISPONIBLE' 'warning');Meta=@{};Error=$true}}
            $job.Done=$true;$job.PS.Dispose();$changed=$true
        } elseif (([DateTime]::UtcNow-$job.Started).TotalSeconds -gt 25) {
            Write-AuditLog 'timeout' ("grupo="+$job.Name+'; límite=25s') $null 'ERROR'
            if ($job.Name -eq 'Discos' -and $script:data.ContainsKey('Discos')) {
                $old=$script:data.Discos
                $script:data.Discos=[pscustomobject]@{Kind='Discos';Rows=@($old.Rows)+@((Row 'SMART' 'N/D · tiempo agotado' 'warning'));Meta=@{};Error=$true}
            } else {
                $script:data[$job.Name]=[pscustomobject]@{Kind=$job.Name;Rows=@(Row '' 'NO DISPONIBLE · tiempo agotado' 'warning');Meta=@{};Error=$true}
            }
            if ($job.Name -eq 'Equipo') {$script:sn='N/D'}
            try {[void]$job.PS.BeginStop($null,$null)} catch {}; $job.Done=$true;$changed=$true
        }
    }
    if ($script:refreshing -and !@($script:jobs | Where-Object {!$_.Done}).Count) {$script:refreshing=$false;$changed=$true;Write-AuditLog 'actualizar' 'Recopilación completa finalizada.'}
    foreach ($refresh in @(@('Opcionales',100),@('Bateria',17))) {
        $refreshName=$refresh[0];$period=[int]$refresh[1]
        if (!$Demo -and !$script:refreshing -and $script:ticks % $period -eq 0 -and !@($script:jobs | Where-Object {$_.Name -eq $refreshName -and (!$_.Done -or !$_.Handle.IsCompleted)}).Count) {
            foreach ($oldJob in @($script:jobs | Where-Object {$_.Name -eq $refreshName -and $_.Done})) {try {$oldJob.PS.Dispose()} catch {}}
            $script:jobs=@($script:jobs | Where-Object {$_.Name -ne $refreshName})
            $ps=[PowerShell]::Create();[void]$ps.AddScript($worker).AddArgument($refreshName).AddArgument((Join-Path $PSScriptRoot 'recopilar.ps1')).AddArgument((Join-Path $PSScriptRoot 'catalogos.json')).AddArgument($script:AuditLogPath).AddArgument($script:AuditSession).AddArgument($script:AuditLogContext)
            $script:jobs+=[pscustomobject]@{Name=$refreshName;PS=$ps;Handle=$ps.BeginInvoke();Started=[DateTime]::UtcNow;Done=$false}
        }
    }
    if ($script:net -eq 'running' -and $script:pingTask.IsCompleted) {
        $script:net='failed'
        $replyStatus='No reply'
        try {if (!$script:pingTask.IsFaulted -and !$script:pingTask.IsCanceled) {$replyStatus=[string]$script:pingTask.Result.Status;if ($script:pingTask.Result.Status -eq [Net.NetworkInformation.IPStatus]::Success) {$script:net='ok'}}}
        catch {Write-AuditLog 'ping' 'Error leyendo la respuesta.' $_ 'WARN'}
        Write-AuditLog 'ping' ("state="+$script:net+"; status="+$replyStatus+"; faulted="+$script:pingTask.IsFaulted) $null $(if ($script:net -eq 'ok') {'INFO'} else {'WARN'})
        $changed=$true
    }
    if ($changed) {$panel.Invalidate()}
})
$form.Add_KeyDown({
    if ($_.KeyCode -eq 'F8') {Set-Photo (!$script:photo);$_.Handled=$true}
    elseif ($_.KeyCode -eq 'Escape') {if ($script:photo) {Set-Photo $false} else {$form.Close()}}
    elseif ($_.KeyCode -eq 'F11') {if ($form.FormBorderStyle -eq 'None') {$form.FormBorderStyle='Sizable';$form.WindowState='Normal';$form.Size=New-Object Drawing.Size(1200,750)} else {Apply-FullScreen $form ([Windows.Forms.Screen]::FromControl($form).Bounds)}}
})
$panel.Add_Resize({$panel.Invalidate()})
$form.Add_FormClosing({
param($sender,$eventArgs)
 if($script:activationProcess){try{if(!$script:activationProcess.HasExited){$script:activationProcess.Kill()};$script:activationProcess.Dispose()}catch{}}

if ($script:reportProcess -and !$script:reportProcess.HasExited) {$eventArgs.Cancel=$true;$script:closeAfterReport=$true;Set-Photo $false;$panel.Invalidate();return}
$script:closing=$true;Stop-PortMonitor;if ($script:reportProcess -and !$script:reportProcess.HasExited) {Write-AuditLog 'informe-completo' 'Cierre durante generación: informe puede estar incompleto.';try {$script:reportProcess.Kill()} catch {}};if ($script:manualProcess -and !$script:manualProcess.HasExited) {try {[void]$script:manualProcess.CloseMainWindow();if (!$script:manualProcess.WaitForExit(700)) {$script:manualProcess.Kill()};Write-AuditLog $script:manualMode 'Cerrada prueba al cerrar auditoría.'} catch {Write-AuditLog 'cierre' 'Error cerrando prueba.' $_ 'WARN'}};Write-AuditLog 'cierre' 'Cierre de la aplicación.';$snapshotTimer.Stop();$timer.Stop();foreach ($job in $script:jobs) {if (!$job.Handle.IsCompleted) {try {[void]$job.PS.BeginStop($null,$null)} catch {}}}})
if ($Demo) {
    $script:sn='DEMO123';Set-AuditSerial $script:sn;$device='Sobremesa';if ($Portatil) {$device='Portátil'}
    $script:data.Equipo=Result 'Equipo' @((Row 'MARCA' 'Dell Inc.'),(Row 'MODELO' 'MODELO DE DEMOSTRACIÓN')) @{SN='DEMO123';Device=$device;Portable=[bool]$Portatil}
    $script:data.Licencia=Result 'Licencia' @((Row 'WINDOWS' '11 Pro | OEM_DM | ACTIVADO' 'good'),(Row 'CLAVE OEM' 'ABCDE-12345-FGHIJ-67890-KLMNO'))
    $script:data.RAM=Result 'RAM' @((Row 'RAM TOTAL' '16 GB'),(Row 'RAM 1' '8 GB | DDR4 | 3200 MHz | Kingston DEMO'),(Row 'RAM 2' '8 GB | DDR4 | 3200 MHz | Kingston DEMO'))
    $script:data.Discos=Result 'Discos' @((Row 'DISCO 1' 'SSD | DEMO DISK | 512 GB | SN: DEMO-SSD-001'))
    $script:data.Opcionales=Result 'Opcionales' @() @{Optional=[pscustomobject]@{Touchpad=[bool]$Portatil;Battery=[bool]$Portatil;ExternalPower=$(if ($Portatil) {$true} else {$null});Keyboards=@('Teclado HID');Speakers=$(if ($Portatil) {@('Altavoces (Realtek Audio)')} else {@()});Microphones=$(if ($Portatil) {@('Micrófono integrado')} else {@()});Touchpads=$(if ($Portatil) {@('Precision Touchpad')} else {@()});Evidence=@('DATOS SIMULADOS');Errors=@()}}
    $script:data.Bateria=Result 'Bateria' @();$script:data.Webcam=Result 'Webcam' @()
    if ($Portatil) {$script:data.Bateria=Result 'Bateria' @((Row 'BATERÍA 1' 'Carga: 86 % | Salud estimada: 88.9 %'),(Row 'ESTADO' 'Cargando | Con cargador'),(Row 'CAPACIDAD' 'Restante: 40 Wh | Máxima: 48 Wh | Diseño: 54 Wh'),(Row 'DATOS' '12 V | 18 W | 1500 mA aprox. | Ciclos: 124'));$script:data.Webcam=Result 'Webcam' @((Row 'WEBCAM 1' 'Integrated Camera | Detectada'))}
    Set-Ports @{'USB-A'=2;'USB-C'=2;'HDMI'=1} $false
} else {
    $worker=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'trabajador_aislado.ps1') -Raw -Encoding UTF8
    foreach ($name in @('Equipo','Licencia','RAM','Discos','Bateria','Webcam','Puertos','Opcionales')) {
        $ps=[PowerShell]::Create();[void]$ps.AddScript($worker).AddArgument($name).AddArgument((Join-Path $PSScriptRoot 'recopilar.ps1')).AddArgument((Join-Path $PSScriptRoot 'catalogos.json')).AddArgument($script:AuditLogPath).AddArgument($script:AuditSession).AddArgument($script:AuditLogContext)
        $script:jobs+=[pscustomobject]@{Name=$name;PS=$ps;Handle=$ps.BeginInvoke();Started=[DateTime]::UtcNow;Done=$false}
    }
}
$form.Add_Shown({$timer.Start();$form.Activate()})
try {[void]$form.ShowDialog()} finally {
    $snapshotTimer.Dispose();$timer.Dispose();$tip.Dispose();if ($script:ping -and (!$script:pingTask -or $script:pingTask.IsCompleted)) {$script:ping.Dispose()};$form.Dispose()
}

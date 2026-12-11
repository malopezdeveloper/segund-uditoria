param([Parameter(Mandatory=$true)][string]$LogPath,[string]$SessionId='activation')
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.Encoding]::UTF8
. (Join-Path $PSScriptRoot 'diagnostico.ps1')
Set-AuditLogContext $LogPath $SessionId
$watch=[Diagnostics.Stopwatch]::StartNew();$process=$null
function Publish-State {
 $edition=(Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -ErrorAction Stop).EditionID
 $items=@(Get-CimInstance -ClassName SoftwareLicensingProduct -OperationTimeoutSec 5 -Filter "ApplicationID='55c92734-d682-4d71-983e-d6ec3f16059f' AND PartialProductKey IS NOT NULL" | Where-Object {$_.LicenseFamily -eq $edition -and !$_.LicenseIsAddon})
 $state=$null;if($items.Count -eq 1){$state=[int]$items[0].LicenseStatus}
 $packet=@{state=$state;ambiguous=($items.Count -ne 1)} | ConvertTo-Json -Compress
 [Console]::WriteLine('AUDIT_ACTIVATION:'+ [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($packet)))
 Write-AuditLog 'activacion' ('Estado consultado: '+$state+'; coincidencias edición='+$items.Count)
 return $state
}
try {
 $initial=Publish-State
 if($initial -ne 1){
  $start=New-Object Diagnostics.ProcessStartInfo
  $start.FileName=Join-Path $env:SystemRoot 'System32\cscript.exe'
  $start.Arguments='//B //NoLogo "'+(Join-Path $env:SystemRoot 'System32\slmgr.vbs')+'" /ato'
  $start.UseShellExecute=$false;$start.CreateNoWindow=$true;$start.RedirectStandardOutput=$true;$start.RedirectStandardError=$true
  $process=New-Object Diagnostics.Process;$process.StartInfo=$start
  [void]$process.Start();$out=$process.StandardOutput.ReadToEndAsync();$err=$process.StandardError.ReadToEndAsync()
  Write-AuditLog 'activacion' 'Solicitud /ato iniciada con licencia instalada; sin cambio de clave.'
  while($watch.Elapsed.TotalSeconds -lt 60){
   $state=Publish-State
   if($state -eq 1){break}
   if($process -and $process.HasExited){Write-AuditLog 'activacion' ('slmgr finalizó; código='+$process.ExitCode+'; salida='+$out.GetAwaiter().GetResult()+'; error='+$err.GetAwaiter().GetResult());$process.Dispose();$process=$null}
   Start-Sleep -Seconds 2
  }
 }
 Write-AuditLog 'activacion' 'Comprobación finalizada. El estado publicado es el estado real; no se presupone éxito de /ato.'
} catch {Write-AuditLog 'activacion' 'No se pudo completar comprobación; revisar permisos, conexión y licencia.' $_ 'ERROR';exit 1}
finally {if($process){try{if(!$process.HasExited){Write-AuditLog 'activacion' 'Se detiene slmgr al finalizar el plazo de comprobación.' $null 'WARN';$process.Kill()}}catch{};$process.Dispose()}}

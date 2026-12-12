param($kind,$helper,$catalogPath,$logPath,$sessionId,$logContext)
. (Join-Path (Split-Path $helper -Parent) 'diagnostico.ps1')
Set-AuditLogContext $logPath $sessionId $logContext
$process=$null;$result=$null;$early=$null
try {
 $start=New-Object Diagnostics.ProcessStartInfo
 $start.FileName=Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
 $start.Arguments='-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "'+(Join-Path (Split-Path $helper -Parent) 'recolector_proceso.ps1')+'"'
 $start.UseShellExecute=$false;$start.CreateNoWindow=$true;$start.RedirectStandardInput=$true;$start.RedirectStandardOutput=$true;$start.RedirectStandardError=$true
 $process=New-Object Diagnostics.Process;$process.StartInfo=$start;[void]$process.Start()
 $errorTask=$process.StandardError.ReadToEndAsync()
 $payload=@{kind=$kind;catalog=$catalogPath}|ConvertTo-Json -Compress
 $process.StandardInput.WriteLine([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($payload)));$process.StandardInput.Close()
 $read=$process.StandardOutput.ReadLineAsync();$watch=[Diagnostics.Stopwatch]::StartNew()
 while($watch.Elapsed.TotalSeconds -lt 22){
  if($read.IsCompleted){$line=$read.GetAwaiter().GetResult();if($null -eq $line){break}
   if($line.StartsWith('AUDIT_DATA:')){
    if($line.Length -gt 8MB){throw 'Resultado de proveedor demasiado grande'}
    $packet=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($line.Substring(11)))|ConvertFrom-Json
    $data=$packet.data
    if($packet.type -eq 'log'){Write-AuditLog $data.stage $data.message $null $data.level}
    else{
     if($data.Meta -and $data.Meta.Counts){$counts=@{};foreach($p in $data.Meta.Counts.PSObject.Properties){$counts[$p.Name]=$p.Value};$data.Meta.Counts=$counts}
     if($packet.type -eq 'early'){$early=$data;Write-Information -MessageData $data}else{$result=$data}
    }
   }
   $read=$process.StandardOutput.ReadLineAsync()
  }else{Start-Sleep -Milliseconds 20}
 }
 if(!$result){throw 'Proveedor sin resultado final (límite 22 s)'}
 $result
} catch {
 Write-AuditLog 'recolector-aislado' ('Falló grupo='+$kind) $_ 'ERROR'
 $rows=@([pscustomobject]@{Label='';Value='NO DISPONIBLE · consulta interrumpida';Tone='warning';Editable=$false})
 if($early){$rows=@($early.Rows)+@([pscustomobject]@{Label='SMART';Value='Consulta interrumpida; se conserva inventario básico';Tone='warning';Editable=$false})}
 [pscustomobject]@{Kind=$kind;Rows=$rows;Meta=@{};Error=$true}
} finally {if($process){try{if(!$process.HasExited){$process.Kill()};$process.Dispose()}catch{}}}

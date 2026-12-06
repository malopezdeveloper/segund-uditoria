# SMART/fiabilidad: asociación explícita por PNP y DeviceId, nunca por orden.
function Get-SmartSummary($disk,$physical,$predictions,$counters) {
 $parts=@('SMART: N/D');$warning=$false;$p=$null;$c=$null
 if (@($physical).Count -eq 1) {$p=@($physical)[0]}
 $target=([string]$disk.PNPDeviceID).Trim().ToUpperInvariant()
 $pred=@($predictions | Where-Object {$target -and ($null -eq $_.Active -or $_.Active -ne $false) -and (([string]$_.InstanceName).Trim().ToUpperInvariant() -eq $target -or (([string]$_.InstanceName).Trim().ToUpperInvariant() -replace '_\d+$','') -eq $target)})
 if ($pred.Count -eq 1 -and $null -ne $pred[0].PredictFailure) {
  if ($pred[0].PredictFailure) {$parts[0]='SMART: ALERTA';$warning=$true} else {$parts[0]='SMART: sin alerta predictiva'}
 }
 if ($p -and $null -ne $p.DeviceId) {$found=@($counters | Where-Object {[string]$_.DeviceId -eq [string]$p.DeviceId});if ($found.Count -eq 1) {$c=$found[0]}}
 if ($p -and $null -ne $p.HealthStatus) {
  $health=@{0='correcto';1='advertencia';2='crítico';5='desconocido'}[[int]$p.HealthStatus];if (!$health) {$health='desconocido'}
  $parts+='Estado proveedor: '+$health;if ($p.HealthStatus -in @(1,2)) {$warning=$true}
 }
 foreach ($field in @(@('Wear','Desgaste',' %'),@('Temperature','Temp.',' °C'),@('PowerOnHours','Horas',' h'))) {
  if ($c -and $null -ne $c.($field[0]) -and $c.($field[0]) -ge 0) {
   $value=$c.($field[0]);if ($field[0] -eq 'Temperature' -and ($value -eq 0 -or $value -ge 255)) {continue}
   $parts+=($field[1]+': '+$value+$field[2])
  }
 }
 if ($c -and ($null -ne $c.ReadErrorsUncorrected -or $null -ne $c.WriteErrorsUncorrected)) {
  $parts+='Errores no corr. L/E: '+$(if ($null -ne $c.ReadErrorsUncorrected) {$c.ReadErrorsUncorrected} else {'N/D'})+' / '+$(if ($null -ne $c.WriteErrorsUncorrected) {$c.WriteErrorsUncorrected} else {'N/D'})
  if ($c.ReadErrorsUncorrected -gt 0 -or $c.WriteErrorsUncorrected -gt 0) {$warning=$true}
 }
 if ($c -and $null -ne $c.Wear -and $c.Wear -ge 0 -and ![double]::IsNaN([double]$c.Wear) -and ![double]::IsInfinity([double]$c.Wear)) {
  $remaining=[Math]::Max(0,[Math]::Min(100,100-[double]$c.Wear));$parts=@("Salud: $remaining % · vida útil restante estimada")+$parts
  if ($c.Wear -ge 100) {$warning=$true}
 } elseif ($warning) {$parts=@('Salud: ALERTA')+$parts}
 elseif ($parts[0] -eq 'SMART: sin alerta predictiva' -or ($p -and $null -ne $p.HealthStatus -and $p.HealthStatus -eq 0)) {$parts=@('Salud: OK ✓ · sin alertas detectadas')+$parts}
 else {$parts=@('Salud: Sin comprobar')+$parts}
 $text=$parts -join ' | '

 Write-AuditLog 'SMART' ("índice="+$disk.Index+'; '+$text) $null $(if ($warning) {'WARN'} else {'INFO'})
 return [pscustomobject]@{Text=$text;Warning=$warning}
}

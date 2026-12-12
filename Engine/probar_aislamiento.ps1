# End-to-end timeout check with a fake provider. Does not read hardware.
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$temp=Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($temp)
try {
 Copy-Item (Join-Path $root 'Scripts/diagnostico.ps1') $temp
 $fake=@'
[Console]::In.ReadLine() | Out-Null
$data=@{type='early';data=@{Kind='Discos';Rows=@(@{Label='DISCO 1';Value='INTERNAL-EARLY';Tone='normal';Editable=$false});Meta=@{};Error=$false}} | ConvertTo-Json -Depth 8 -Compress
[Console]::WriteLine('AUDIT_DATA:'+ [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($data)))
Start-Sleep -Seconds 60
'@
 $fake | Set-Content (Join-Path $temp 'recolector_proceso.ps1') -Encoding UTF8
 $worker=(Get-Content (Join-Path $root 'Scripts/trabajador_aislado.ps1') -Raw).Replace('TotalSeconds -lt 22','TotalSeconds -lt 5')
 $watch=[Diagnostics.Stopwatch]::StartNew()
 $output=@(& ([scriptblock]::Create($worker)) 'Discos' (Join-Path $temp 'recopilar.ps1') 'unused' (Join-Path $temp 'test.log') 'test' $null)
 $result=$output | Where-Object {$_.PSObject.Properties.Name -contains 'Kind'} | Select-Object -Last 1
 if(!$result.Error -or ($result.Rows.Value -join ' ') -notmatch 'INTERNAL-EARLY' -or $watch.Elapsed.TotalSeconds -gt 9){throw 'No conserva datos iniciales o no termina proveedor bloqueado'}
 Write-Output 'Aislamiento: proveedor detenido al vencer plazo; inventario inicial conservado.'
}finally{Remove-Item $temp -Recurse -Force}

# Child process: provider failures cannot retain a UI runspace indefinitely.
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.Encoding]::UTF8
$request=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String([Console]::In.ReadLine())) | ConvertFrom-Json
. (Join-Path $PSScriptRoot 'recopilar.ps1')
function Send-Packet($type,$data){$json=@{type=$type;data=$data}|ConvertTo-Json -Depth 16 -Compress;[Console]::WriteLine('AUDIT_DATA:'+ [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json)))}
# Parent writes to the current SN log, including if the initial log was renamed.
function Write-AuditLog($stage,$message,$errorRecord=$null,$level='INFO') {
 $detail='';if($errorRecord){$detail=' | '+[string]$errorRecord.Exception.Message}
 Send-Packet 'log' @{stage=$stage;message=(Protect-LogText ($message+$detail));level=$level}
}
try {
 $catalog=Get-Content -LiteralPath $request.catalog -Raw -Encoding UTF8 | ConvertFrom-Json
 Get-AuditData $request.kind $catalog 6>&1 | ForEach-Object {
  if($_ -is [Management.Automation.InformationRecord]){if($_.MessageData.PSObject.Properties.Name -contains 'Kind'){Send-Packet 'early' $_.MessageData}}
  elseif($_.PSObject.Properties.Name -contains 'Kind'){Send-Packet 'final' $_}
 }
} catch {Write-AuditLog 'recolector' ('Falló grupo='+$request.kind) $_ 'ERROR';exit 1}

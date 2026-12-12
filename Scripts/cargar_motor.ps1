# Shared, versioned native engine. Normal EXE builds include a precompiled DLL.
function Get-AuditEngineSources([string]$SourceDirectory) {
 $manifest=Get-Content -LiteralPath (Join-Path $SourceDirectory 'motor_fuentes.json') -Raw -Encoding UTF8 | ConvertFrom-Json
 if($manifest.version -ne 1 -or !$manifest.sources -or $manifest.sources.Count -gt 64){throw 'Manifiesto del motor inválido'}
 foreach($name in $manifest.sources){if($name -notmatch '^[a-zA-Z0-9_]+\.cs$'){throw 'Ruta fuente inválida'};$path=Join-Path $SourceDirectory $name;if(!(Test-Path -LiteralPath $path)){throw "Falta fuente del motor: $name"};$path}
}
function Get-AuditEngineHash([string[]]$Sources) {
 $text=(@($Sources | ForEach-Object {(Split-Path $_ -Leaf)+':'+(Get-FileHash -LiteralPath $_ -Algorithm SHA256).Hash}) -join "`n")
 $sha=[Security.Cryptography.SHA256]::Create()
 try{return ([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($text)))).Replace('-','')}finally{$sha.Dispose()}
}
function Test-AuditEngine([string]$Path,[string]$Fingerprint) {
 try{if(!(Test-Path -LiteralPath $Path) -or !(Test-Path -LiteralPath ($Path+'.json'))){return $false}
  $meta=Get-Content -LiteralPath ($Path+'.json') -Raw -Encoding UTF8 | ConvertFrom-Json
  return ($meta.version -eq 1 -and $meta.source_hash -eq $Fingerprint -and $meta.assembly_hash -eq (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash)
 }catch{return $false}
}
function Import-AuditEngine([string]$SourceDirectory,[string]$OutputPath='', [switch]$BuildOnly) {
 $sources=@(Get-AuditEngineSources $SourceDirectory);$fingerprint=Get-AuditEngineHash $sources
 $packaged=Join-Path $SourceDirectory 'AuditHardware.dll'
 $target=$OutputPath
 if(!$target){if(Test-AuditEngine $packaged $fingerprint){$target=$packaged}else{$target=Join-Path ([IO.Path]::GetTempPath()) ('SegundaAuditoria-motor/'+$fingerprint+'/AuditHardware.dll')}}
 $mutex=New-Object Threading.Mutex($false,('SegundaAuditoriaEngine_'+$fingerprint));$held=$false
 try{
  try{$held=$mutex.WaitOne(45000)}catch [Threading.AbandonedMutexException]{$held=$true}
  if(!$held){throw 'Otro proceso está preparando el motor; vuelve a intentar la prueba.'}
  if(!(Test-AuditEngine $target $fingerprint)){
   [void][IO.Directory]::CreateDirectory((Split-Path $target -Parent));$temp=$target+'.'+[Guid]::NewGuid().ToString('N')+'.dll'
   try{
    Add-Type -AssemblyName System.Windows.Forms,System.Drawing,System.Management
    Add-Type -Path $sources -OutputAssembly $temp -OutputType Library -ReferencedAssemblies System,System.Windows.Forms,System.Drawing,System.Management,System.Core,System.Runtime.Serialization,System.Xml -ErrorAction Stop
    $meta=@{version=1;source_hash=$fingerprint;assembly_hash=(Get-FileHash -LiteralPath $temp -Algorithm SHA256).Hash}
    Move-Item -LiteralPath $temp -Destination $target -Force
    $meta | ConvertTo-Json -Compress | Set-Content -LiteralPath ($target+'.json') -Encoding UTF8
   }finally{if(Test-Path -LiteralPath $temp){Remove-Item -LiteralPath $temp -Force}}
  }
  if(!$BuildOnly -and !('AuditHardwareTests' -as [type])){Add-Type -Path $target -ErrorAction Stop}
 }finally{if($held){[void]$mutex.ReleaseMutex()};$mutex.Dispose()}
 return $target
}

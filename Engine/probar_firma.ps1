# Read-only policy checks run anywhere. -Windows signs a generated TEMP probe using the existing identity.
param([switch]$Windows)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'signature_policy.ps1')
$root=[uint32]2148204809
if(!(Test-LocalSignatureResult 'UnknownError' $root $true $true $true)) {throw 'No se acepta raíz autofirmada esperada'}
foreach($case in @(
 @('UnknownError',[uint32]2148098064,$true,$true,$true), # TRUST_E_BAD_DIGEST
 @('UnknownError',$root,$false,$true,$true),
 @('UnknownError',$root,$true,$false,$true),
 @('UnknownError',$root,$true,$true,$false),
 @('HashMismatch',$root,$true,$true,$true),
 @('UnknownError',[uint32]2148204801,$true,$true,$true), # CERT_E_EXPIRED
 @('NotTrusted',[uint32]2148204548,$true,$true,$true) # other trust failure
)) {if(Test-LocalSignatureResult $case[0] $case[1] $case[2] $case[3] $case[4]){throw 'Política acepta un error ajeno a raíz no confiable'}}
if(!(Test-LocalSignatureResult 'Valid' 0 $true $true $false)){throw 'Firma válida rechazada'}
Write-Output 'Política OK: sólo raíz autofirmada esperada; se rechazan integridad, caducidad e identidades distintas.'
foreach($name in @('firmar.ps1','signature_policy.ps1','probar_firma.ps1')) {
 $tokens=$null;$errors=$null
 [void][System.Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot $name),[ref]$tokens,[ref]$errors)
 if($errors.Count){$errors;throw "Error de sintaxis en $name"}
}
if(!$Windows){return}
if($env:OS -ne 'Windows_NT'){throw '-Windows requiere Windows PowerShell en Windows.'}
$identity=Join-Path $PSScriptRoot 'signing/identity.json'
if(!(Test-Path -LiteralPath $identity)){throw 'Primero genera la identidad con compilar.cmd; esta prueba sólo reutiliza una identidad existente.'}
$folder=Join-Path ([IO.Path]::GetTempPath()) ('audit-sign-test-'+[Guid]::NewGuid().ToString('N'))
try {
 [void][IO.Directory]::CreateDirectory((Join-Path $folder 'identity'))
 Copy-Item -LiteralPath $identity -Destination (Join-Path $folder 'identity/identity.json')
 $exe=Join-Path $folder 'probe.exe';$report=Join-Path $folder 'report.json'
 Add-Type -TypeDefinition 'public static class AuditSignProbe { public static void Main() {} }' -OutputAssembly $exe -OutputType ConsoleApplication
 $ps=Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
 & $ps -NoProfile -File (Join-Path $PSScriptRoot 'firmar.ps1') -ExePath $exe -IdentityDir (Join-Path $folder 'identity') -ReportPath $report
 if($LASTEXITCODE -ne 0){throw 'Falló firma de la copia temporal'}
 $proof=Get-Content -LiteralPath $report -Raw -Encoding UTF8 | ConvertFrom-Json
 if($proof.native_verification -notin @('0x00000000','0x800B0109')) {throw 'Resultado nativo inesperado'}
 Add-Type -Path (Join-Path $PSScriptRoot 'authenticode_verify.cs') -ReferencedAssemblies System,System.Core
 $bytes=[IO.File]::ReadAllBytes($exe);$pe=[BitConverter]::ToInt32($bytes,60);$section=$pe+24+[BitConverter]::ToUInt16($bytes,$pe+20)
 $size=[BitConverter]::ToUInt32($bytes,$section+16);$start=[BitConverter]::ToUInt32($bytes,$section+20)
 if($size -lt 64 -or $start+$size -gt $bytes.Length){throw 'PE temporal no adecuado para comprobar alteración'}
 $bytes[$start+32]=$bytes[$start+32] -bxor 1;[IO.File]::WriteAllBytes($exe,$bytes)
 $damaged=[LocalAuthenticode]::Verify($exe)
 if($damaged.Result -eq 0 -or $damaged.Result -eq $root){throw 'Windows no rechazó el ejecutable alterado'}
 Write-Output ('Prueba Windows OK: archivo firmado aceptado; copia alterada rechazada con 0x{0:X8}.' -f $damaged.Result)
} finally {if(Test-Path -LiteralPath $folder){Remove-Item -LiteralPath $folder -Recurse -Force}}

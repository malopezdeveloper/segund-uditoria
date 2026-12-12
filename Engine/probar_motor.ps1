# Deterministic cache validation; no compilation, hardware or network access.
$ErrorActionPreference='Stop'
. (Join-Path (Split-Path $PSScriptRoot -Parent) 'Scripts/cargar_motor.ps1')
$directory=Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($directory)
try {
 $file=Join-Path $directory 'sample.cs';'class A {}'|Set-Content $file
 $hash=Get-AuditEngineHash @($file);$dll=Join-Path $directory 'sample.dll';[IO.File]::WriteAllBytes($dll,[byte[]]@(1,2,3))
 @{version=1;source_hash=$hash;assembly_hash=(Get-FileHash $dll -Algorithm SHA256).Hash}|ConvertTo-Json|Set-Content ($dll+'.json')
 if(!(Test-AuditEngine $dll $hash)){throw 'No reconoce caché válida'}
 [IO.File]::WriteAllBytes($dll,[byte[]]@(3,2,1));if(Test-AuditEngine $dll $hash){throw 'Acepta motor modificado'}
 'class B {}'|Set-Content $file
 if((Get-AuditEngineHash @($file)) -eq $hash){throw 'Cambio de código no invalida huella'}
 Write-Output 'Motor: huella de fuentes y rechazo de caché modificada correctos.'
} finally {Remove-Item $directory -Recurse -Force}

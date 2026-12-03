param([Parameter(Mandatory=$true)][string]$PythonPath)
$ErrorActionPreference='Stop'
$passed=0
function Check($condition,$name) {
 if (!$condition) {throw "FALLO: $name"};$script:passed++;Write-Output "OK: $name"
}
foreach ($file in 'lanzar.ps1','python_runtime.ps1','probar_runtime.ps1') {
 $tokens=$null;$errors=$null
 [void][Management.Automation.Language.Parser]::ParseFile((Join-Path $PSScriptRoot $file),[ref]$tokens,[ref]$errors)
 Check ($errors.Count -eq 0) "Sintaxis $file"
}
. (Join-Path $PSScriptRoot 'python_runtime.ps1')
$script:tried=@()
$fakeProbe={param($candidate) $script:tried+=$candidate.Command;if ($candidate.Command -eq 'installed') {return @{executable='installed';version='3.13'}}}
$selected=Find-AuditPython $PSScriptRoot $fakeProbe @(@{Command='missing312'},@{Command='installed'},@{Command='unused'})
Check ($selected.version -eq '3.13' -and ($script:tried -join ',') -eq 'missing312,installed') 'Ausencia de 3.12 permite usar otra versión'
Check ($null -eq (Find-AuditPython $PSScriptRoot {param($c) return $null} @(@{Command='manager-only'}))) 'Gestor sin runtime no cuenta como intérprete'
$previous=[Environment]::GetEnvironmentVariable('PYTHON_MANAGER_AUTOMATIC_INSTALL','Process')
try {
 $env:PYTHON_MANAGER_AUTOMATIC_INSTALL='true'
 $actual=Test-AuditPython @{Command=$PythonPath;Prefix=@()}
 Check ($null -ne $actual -and $actual.executable) 'Probar intérprete real y obtener ruta ejecutable'
 Check ($env:PYTHON_MANAGER_AUTOMATIC_INSTALL -eq 'true') 'Restaurar entorno del gestor tras la comprobación'
 Check ($null -eq (Test-AuditPython @{Command='ruta-inexistente-para-prueba.exe';Prefix=@()})) 'No dar por válido un runtime inexistente'
} finally {[Environment]::SetEnvironmentVariable('PYTHON_MANAGER_AUTOMATIC_INSTALL',$previous,'Process')}
Write-Output "$passed comprobaciones superadas. Falta validar CMD y compilación en Windows."

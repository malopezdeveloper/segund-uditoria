param([Parameter(Mandatory=$true)][string]$OutputPath)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
. (Join-Path $root 'Scripts/cargar_motor.ps1')
Import-AuditEngine -SourceDirectory (Join-Path $root 'Scripts') -OutputPath $OutputPath -BuildOnly

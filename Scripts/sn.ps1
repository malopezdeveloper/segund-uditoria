# Características del equipo - PowerShell 5.1. No requiere Python.
param([switch]$Demo,[switch]$Portatil)
$ErrorActionPreference='Stop'
try {
Add-Type -AssemblyName @('System.Windows.Forms','System.Drawing','Microsoft.VisualBasic')
[System.Windows.Forms.Application]::EnableVisualStyles()
$required=@('recopilar.ps1','interfaz.ps1','capturas.ps1','catalogos.json')
foreach ($file in $required) {if (!(Test-Path -LiteralPath (Join-Path $PSScriptRoot $file))) {throw "Falta $file. Copia la carpeta Scripts completa."}}
. (Join-Path $PSScriptRoot 'recopilar.ps1')
. (Join-Path $PSScriptRoot 'capturas.ps1')
$script:catalog=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'catalogos.json') -Raw -Encoding UTF8 | ConvertFrom-Json
. (Join-Path $PSScriptRoot 'interfaz.ps1')
}
catch {[void][System.Windows.Forms.MessageBox]::Show($_.Exception.Message,'Características del equipo - Error');exit 1}

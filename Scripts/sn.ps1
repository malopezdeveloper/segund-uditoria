# Características del equipo - PowerShell 5.1. No requiere Python.
param([switch]$Demo,[switch]$Portatil)
$ErrorActionPreference='Stop'
try {
Add-Type -AssemblyName @('System.Windows.Forms','System.Drawing','Microsoft.VisualBasic')
[System.Windows.Forms.Application]::EnableVisualStyles()
. (Join-Path $PSScriptRoot 'diagnostico.ps1')
$logPath=Initialize-AuditLog $PSScriptRoot
if (!$logPath) {[void][System.Windows.Forms.MessageBox]::Show('No se pudo crear el log junto al script ni en la carpeta temporal. Revisa los permisos.','Diagnóstico no disponible')}
[System.Windows.Forms.Application]::add_ThreadException({
    param($sender,$eventArgs)
    Write-AuditLog 'interfaz' 'Error no interceptado en la interfaz.' $eventArgs.Exception 'ERROR'
    [void][System.Windows.Forms.MessageBox]::Show('Se ha producido un error. Consulta el log del equipo en snapshoot.','Error de interfaz')
})
$required=@('recopilar.ps1','recolector_proceso.ps1','trabajador_aislado.ps1','interfaz.ps1','capturas.ps1','catalogos.json','diagnostico.ps1','firmware.ps1','video.ps1','display_native.cs','smbios_ports.cs','perfiles.ps1','modelos.ps1','modelos_puertos.json','pruebas_hardware.ps1','cargar_motor.ps1','motor_fuentes.json','comprobar_activacion.ps1','hardware_tests.cs','keyboard_layout.cs','advanced_tests.cs','gpu_benchmark.cs','audio_levels.cs','hotspot_settings.cs','wifi_test.cs','bluetooth_test.cs','audit_context.cs','optional_hardware.cs','component_info.cs','audit_ports.cs','usb_socket.cs','component_summary.cs','storage_checks.cs','smart.ps1','red_puertos.ps1')
foreach ($file in $required) {if (!(Test-Path -LiteralPath (Join-Path $PSScriptRoot $file))) {throw "Falta $file. Copia la carpeta Scripts completa."}}
. (Join-Path $PSScriptRoot 'recopilar.ps1')
. (Join-Path $PSScriptRoot 'capturas.ps1')
$script:catalog=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'catalogos.json') -Raw -Encoding UTF8 | ConvertFrom-Json
. (Join-Path $PSScriptRoot 'interfaz.ps1')
}
catch {if (Get-Command Write-AuditLog -ErrorAction SilentlyContinue) {Write-AuditLog 'inicio-fallido' 'No se pudo iniciar la interfaz.' $_ 'ERROR'};[void][System.Windows.Forms.MessageBox]::Show($_.Exception.Message,'Características del equipo - Error');exit 1}

# Validación de compilación y separación estéreo; no abre ventanas ni activa cámara/red.
$ErrorActionPreference='Stop'
if ($env:OS -ne 'Windows_NT') {throw 'Esta prueba de compilación requiere Windows PowerShell 5.1 en Windows.'}
$root=Split-Path $PSScriptRoot -Parent
Add-Type -AssemblyName System.Windows.Forms,System.Drawing,System.Management
Add-Type -Path (Join-Path $root 'Scripts/hardware_tests.cs') -ReferencedAssemblies System,System.Windows.Forms,System.Drawing,System.Management,System.Core
$mono=[byte[]]@(1,0,254,255)
foreach ($right in @($true,$false)) {
 $wave=[ChannelAudio]::CreateWave($mono,$right)
 if ([Text.Encoding]::ASCII.GetString($wave,0,4) -ne 'RIFF' -or [BitConverter]::ToInt16($wave,22) -ne 2) {throw 'WAV estéreo no válido'}
 for ($i=0;$i -lt 2;$i++) {
  $silent=44+$i*4+$(if ($right) {0} else {2})
  $audible=44+$i*4+$(if ($right) {2} else {0})
  if ([BitConverter]::ToInt16($wave,$silent) -ne 0) {throw 'El canal opuesto no está en silencio'}
  if ([BitConverter]::ToInt16($wave,$audible) -ne [BitConverter]::ToInt16($mono,$i*2)) {throw 'El canal audible no conserva la muestra'}
 }
}
$bad=$false;try {[void][ChannelAudio]::CreateWave([byte[]]@(1),$true)} catch {$bad=$true}
if (!$bad) {throw 'No se rechazó PCM inválido'}
Write-Output 'Compilación del auxiliar Windows y separación de canales correctas. Falta prueba física de pantalla, audio, teclado, webcam y radio.'

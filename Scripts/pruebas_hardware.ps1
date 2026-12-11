# Pruebas manuales compartidas por EXE y PowerShell. No modificar configuración de hardware.
param(
 [Parameter(Mandatory=$true)][ValidateSet('puertos','touchpad','pantalla','audio','teclado','webcam','wifi','bluetooth','inventario','microfono','avanzada','informe','portwatch')][string]$Mode,
 [Parameter(Mandatory=$true)][string]$LogPath,
 [string]$SessionId='manual',
 [switch]$SnapshotStdin,
 [string]$ReportDirectory
)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'diagnostico.ps1')
Set-AuditLogContext $LogPath $SessionId
try {
 if ([Threading.Thread]::CurrentThread.ApartmentState -ne 'STA') {throw 'Las pruebas requieren Windows PowerShell -STA.'}
 $encodedSnapshot=$null
 if ($Mode -in @('avanzada','puertos','informe','portwatch') -and $SnapshotStdin) {$encodedSnapshot=[Console]::In.ReadLine()}
 Add-Type -AssemblyName System.Windows.Forms,System.Drawing,System.Management
 Add-Type -Path @((Join-Path $PSScriptRoot 'keyboard_layout.cs'),(Join-Path $PSScriptRoot 'hardware_tests.cs'),(Join-Path $PSScriptRoot 'advanced_tests.cs'),(Join-Path $PSScriptRoot 'gpu_benchmark.cs'),(Join-Path $PSScriptRoot 'test_automation.cs'),(Join-Path $PSScriptRoot 'optional_hardware.cs'),(Join-Path $PSScriptRoot 'audit_context.cs'),(Join-Path $PSScriptRoot 'component_info.cs'),(Join-Path $PSScriptRoot 'usb_socket.cs'),(Join-Path $PSScriptRoot 'audit_ports.cs'),(Join-Path $PSScriptRoot 'component_summary.cs'),(Join-Path $PSScriptRoot 'display_native.cs')) -ReferencedAssemblies System,System.Windows.Forms,System.Drawing,System.Management,System.Core,System.Runtime.Serialization,System.Xml
 [PortsTestForm]::CatalogNames=[string[]]@((Get-Content (Join-Path $PSScriptRoot 'catalogos.json') -Raw -Encoding UTF8 | ConvertFrom-Json).ports)
 [AuditTestLog]::PathName=$LogPath;[AuditTestLog]::Session=$SessionId
 if ($Mode -in @('avanzada','puertos','informe','portwatch') -and $SnapshotStdin) {
  try {[AuditContext]::Current=[AuditContext]::ParseBase64($encodedSnapshot);Write-AuditLog 'avanzada-contexto' 'Resumen de pantalla principal recibido sin archivo temporal.'}
  catch {Write-AuditLog 'avanzada-contexto' 'No se pudo recibir el resumen; el panel mostrará que faltan datos.' $_ 'WARN'}
 }
 Write-AuditLog $Mode 'Prueba manual iniciada. No supone PASS automático.'
 $right=$null;$left=$null
 if ($Mode -eq 'audio') {
  Add-Type -AssemblyName System.Speech
  $synth=New-Object System.Speech.Synthesis.SpeechSynthesizer
  try {
   $spanish=@($synth.GetInstalledVoices() | Where-Object {$_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq 'es'})
   if ($spanish.Count) {$synth.SelectVoice($spanish[0].VoiceInfo.Name)} else {Write-AuditLog 'audio' 'No hay voz española; se utiliza la voz de Windows disponible.' $null 'WARN'}
   $format=New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(22050,[System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,[System.Speech.AudioFormat.AudioChannel]::Mono)
   $waves=@()
   foreach ($phrase in @('canal derecho','canal izquierdo')) {
    $stream=New-Object IO.MemoryStream
    try {$synth.SetOutputToAudioStream($stream,$format);$synth.Speak($phrase);$synth.SetOutputToNull();$waves+=,[ChannelAudio]::CreateWave($stream.ToArray(),($phrase -eq 'canal derecho'))}
    finally {$stream.Dispose()}
   }
   $right=$waves[0];$left=$waves[1]
  } finally {$synth.Dispose()}
 }
 if ($Mode -eq 'portwatch') {
  $state=[PortAuditState]::FromContext([AuditContext]::Current)
  while ($true) {
   try {$state.Observe([NativePortConnections]::Read())} catch {Write-AuditLog 'puertos-monitor' 'No se pudieron leer conexiones.' $_ 'WARN'}
   Start-Sleep -Milliseconds 1800
  }
 }
 if ($Mode -eq 'informe') {
  if (!$ReportDirectory) {throw 'Falta directorio del informe.'}
  [void][FullAuditReport]::Write([AuditContext]::Current,$ReportDirectory)
 } else {[AuditHardwareTests]::Run($Mode,$right,$left)}
 Write-AuditLog $Mode 'Ventana de prueba cerrada.'
 if ($Mode -ne 'informe') {exit ([ManualTestVerdict]::Code)}
 exit 0
} catch {
 Write-AuditLog $Mode 'No se pudo ejecutar la prueba.' $_ 'ERROR'
 if ($Mode -ne 'portwatch') {try {[void][System.Windows.Forms.MessageBox]::Show('No se pudo ejecutar la prueba. Consulta el log del equipo en snapshoot.'+[Environment]::NewLine+$_.Exception.Message,'Prueba de hardware')} catch {}}
 exit 1
}

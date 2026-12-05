# Pruebas manuales compartidas por EXE y PowerShell. No modificar configuración de hardware.
param(
 [Parameter(Mandatory=$true)][ValidateSet('pantalla','audio','teclado','webcam','wifi','bluetooth','inventario','microfono','avanzada')][string]$Mode,
 [Parameter(Mandatory=$true)][string]$LogPath,
 [string]$SessionId='manual'
)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'diagnostico.ps1')
Set-AuditLogContext $LogPath $SessionId
try {
 if ([Threading.Thread]::CurrentThread.ApartmentState -ne 'STA') {throw 'Las pruebas requieren Windows PowerShell -STA.'}
 Add-Type -AssemblyName System.Windows.Forms,System.Drawing,System.Management
 Add-Type -Path @((Join-Path $PSScriptRoot 'hardware_tests.cs'),(Join-Path $PSScriptRoot 'advanced_tests.cs')) -ReferencedAssemblies System,System.Windows.Forms,System.Drawing,System.Management,System.Core
 [AuditTestLog]::PathName=$LogPath;[AuditTestLog]::Session=$SessionId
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
 [AuditHardwareTests]::Run($Mode,$right,$left)
 Write-AuditLog $Mode 'Ventana de prueba cerrada.'
 exit 0
} catch {
 Write-AuditLog $Mode 'No se pudo ejecutar la prueba.' $_ 'ERROR'
 try {[void][System.Windows.Forms.MessageBox]::Show('No se pudo ejecutar la prueba. Consulta el log del equipo en snapshoot.'+[Environment]::NewLine+$_.Exception.Message,'Prueba de hardware')} catch {}
 exit 1
}

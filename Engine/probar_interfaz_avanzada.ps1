# Windows UI regression check. Opens test windows with simulated data; no device queries/tests.
param([string]$OutputDirectory=(Join-Path $PSScriptRoot 'build/layout-checks'))
$ErrorActionPreference='Stop'
if ($env:OS -ne 'Windows_NT' -or [Threading.Thread]::CurrentThread.ApartmentState -ne 'STA') {throw 'Ejecuta con Windows PowerShell -STA en Windows.'}
$root=Split-Path $PSScriptRoot -Parent
Add-Type -AssemblyName System.Windows.Forms,System.Drawing,System.Management
$files=@('hardware_tests.cs','keyboard_layout.cs','advanced_tests.cs','gpu_benchmark.cs','test_automation.cs','audit_context.cs','optional_hardware.cs','component_info.cs','audit_ports.cs','usb_socket.cs','component_summary.cs','display_native.cs') | ForEach-Object {Join-Path $root ('Scripts/'+$_)}
Add-Type -Path $files -ReferencedAssemblies System,System.Windows.Forms,System.Drawing,System.Management,System.Core,System.Runtime.Serialization,System.Xml
[AdvancedAuditForm]::LayoutTestMode=$true
$json=@{version=1;serial='PRUEBA-UI';device='Sobremesa';captured='DATOS SIMULADOS';sections=@(@{key='puertos';title='PUERTOS';status='ready';rows=@(@{label='USB-A 1';value='Marcado';tone='normal'})})} | ConvertTo-Json -Depth 8 -Compress
[AuditContext]::Current=[AuditContext]::ParseBase64([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json)))
[void][IO.Directory]::CreateDirectory($OutputDirectory)
try {
 foreach($size in @(@(640,384),@(720,520),@(900,620),@(1024,768),@(1366,768),@(1920,1080))) {
  $form=New-Object AdvancedAuditForm
  try {
   $form.WindowState='Normal';$form.MinimumSize=[Drawing.Size]::Empty;$form.ClientSize=New-Object Drawing.Size($size[0],$size[1]);$form.Show()
   [Windows.Forms.Application]::DoEvents()
   for($index=0;$index -lt [ComponentInfo]::All.Length;$index++) {
    $form.SelectForLayoutValidation($index);[Windows.Forms.Application]::DoEvents()
    $issues=$form.ValidateReadableSegments()
    if($issues.Count) {throw (($size -join 'x')+' | '+[ComponentInfo]::All[$index].Name+' | '+($issues -join '; '))}
   }
   for($index=0;$index -lt [ComponentInfo]::All.Length;$index++) {
    $form.SelectForLayoutValidation($index);[Windows.Forms.Application]::DoEvents()
    $form.RateForValidation(($index % 2) -eq 0);[Windows.Forms.Application]::DoEvents()
    $expected=if($index+1 -lt [ComponentInfo]::All.Length){[ComponentInfo]::All[$index+1].Key}else{'overview'}
    if($form.SelectedComponentForValidation() -ne $expected){throw 'El recorrido no avanza exactamente un componente por valoración'}
   }
   $form.SelectForLayoutValidation([ComponentInfo]::SectionIndex('ports'));[Windows.Forms.Application]::DoEvents()
   $bitmap=New-Object Drawing.Bitmap($form.Width,$form.Height)
   try {$form.DrawToBitmap($bitmap,(New-Object Drawing.Rectangle(0,0,$bitmap.Width,$bitmap.Height)));$bitmap.Save((Join-Path $OutputDirectory (($size -join 'x')+'.png')),[Drawing.Imaging.ImageFormat]::Png)} finally {$bitmap.Dispose()}
   Write-Output ('OK: '+($size -join 'x')+' · 21 fichas, botones y valoración sin recortes')
  } finally {$form.Close();$form.Dispose()}
 }
} finally {[AdvancedAuditForm]::LayoutTestMode=$false}
[PortsTestForm]::LayoutTestMode=$true
try {
 foreach($size in @(@(640,384),@(900,620),@(1366,768))) {
  $context=[AuditContext]::new();$context.Ports=[AuditPort[]]@([AuditPort]@{Label='USB-A 1';Kind='USB-A';Verified=$true;Display='USB';Evidence='DATOS SIMULADOS'},[AuditPort]@{Label='USB-A 2';Kind='USB-A'})
  $form=[PortsTestForm]::new([PortAuditState]::FromContext($context))
  try {$form.MinimumSize=[Drawing.Size]::Empty;$form.ClientSize=New-Object Drawing.Size($size[0],$size[1]);$form.Show();[Windows.Forms.Application]::DoEvents();if(!$form.ValidateSingleList()){throw 'Lista única con recortes o panel de conexiones residual'};Write-Output ('OK: puertos en lista única '+($size -join 'x'))}finally{$form.Close();$form.Dispose()}
 }
}finally{[PortsTestForm]::LayoutTestMode=$false}


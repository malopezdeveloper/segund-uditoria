# Fuentes LAN: no exigir enlace, ConnectorPresent ni adaptador habilitado.
function Get-EthernetCount($adapters,$legacy,$devices) {
 $groups=New-Object Collections.ArrayList
 $byGuid=@{}
 foreach ($a in $legacy) {if ($a.GUID) {$byGuid[([string]$a.GUID).Trim('{}').ToLowerInvariant()]=$a}}
 foreach ($source in @('MSFT','Win32','PnP')) {
  $records=@();switch ($source) {'MSFT' {$records=$adapters} 'Win32' {$records=$legacy} 'PnP' {$records=$devices}}
  foreach ($a in $records) {
   $guid=[string]$a.InterfaceGuid;if (!$guid) {$guid=[string]$a.GUID};$guid=$guid.Trim('{}').ToLowerInvariant()
   $pnp=[string]$a.PnPDeviceID;if (!$pnp) {$pnp=[string]$a.DeviceID};if (!$pnp -and $byGuid[$guid]) {$pnp=[string]$byGuid[$guid].PNPDeviceID};$pnp=$pnp.ToUpperInvariant()
   $reason=''
   if ($a.Virtual -or ([string]$a.Name -match 'virtual|vpn|wi.?fi|wireless|bluetooth|802\.11|wan miniport|hyper.v')) {$reason='inalámbrico o virtual'}
   elseif (($null -ne $a.NdisPhysicalMedium -and $a.NdisPhysicalMedium -in @(1,9)) -or $a.InterfaceType -eq 71 -or $a.AdapterTypeID -eq 9) {$reason='medio inalámbrico'}
   elseif ($pnp -notmatch '^(PCI|ACPI)\\') {$reason='sin evidencia de bus interno (USB/base o id ausente)'}
   elseif ($source -eq 'MSFT' -and !($a.NdisPhysicalMedium -eq 14 -or $a.InterfaceType -eq 6 -or ($null -ne $a.NdisMedium -and $a.NdisMedium -eq 0))) {$reason='medio Ethernet no publicado'}
   elseif ($source -eq 'Win32' -and ($null -eq $a.AdapterTypeID -or $a.AdapterTypeID -ne 0)) {$reason='tipo Ethernet no publicado'}
   elseif ($source -eq 'PnP' -and !(@($a.CompatibleID | Where-Object {$_ -match 'PCI\\CC_0200'}).Count)) {$reason='clase PCI no es Ethernet'}
   if ($reason) {Write-AuditLog 'LAN-descarta' ("fuente=$source; id=$pnp; motivo=$reason");continue}
   $aliases=@{};if ($pnp) {$aliases[$pnp]=$true};if ($guid) {$aliases[$guid]=$true}
   for ($i=$groups.Count-1;$i -ge 0;$i--) {
    $match=$false;foreach ($id in $groups[$i].Keys) {if ($aliases.ContainsKey($id)) {$match=$true;break}}
    if ($match) {foreach ($id in $groups[$i].Keys) {$aliases[$id]=$true};$groups.RemoveAt($i)}
   }
   [void]$groups.Add($aliases);Write-AuditLog 'LAN-candidato' ("fuente=$source; id=$pnp; revisar toma física")
  }
 }
 return $groups.Count
}

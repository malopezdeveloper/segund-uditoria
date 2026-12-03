# Recuperación OEM: consulta independiente WMI y alternativa nativa ACPI/MSDM.
function Convert-MsdmKey([byte[]]$bytes) {
    if ($bytes.Length -lt 56 -or [Text.Encoding]::ASCII.GetString($bytes,0,4) -ne 'MSDM') {throw 'MSDM: cabecera ausente o truncada'}
    $length=[BitConverter]::ToUInt32($bytes,4)
    if ($length -lt 56 -or $length -gt $bytes.Length) {throw 'MSDM: longitud de tabla incoherente'}
    $sum=0;for ($i=0;$i -lt $length;$i++) {$sum=($sum+$bytes[$i]) -band 255}
    if ($sum -ne 0) {throw 'MSDM: checksum incorrecto'}
    $version=[BitConverter]::ToUInt32($bytes,36);$kind=[BitConverter]::ToUInt32($bytes,44);$size=[BitConverter]::ToUInt32($bytes,52)
    if ($version -ne 1 -or $kind -ne 1) {throw 'MSDM: versión o tipo no admitidos'}
    if ($size -ne 29 -or 56+$size -gt $length) {throw 'MSDM: longitud de clave no válida'}
    $key=[Text.Encoding]::ASCII.GetString($bytes,56,$size).ToUpperInvariant()
    if ($key -notmatch '^[A-Z0-9]{5}(-[A-Z0-9]{5}){4}$') {throw 'MSDM: formato de clave no válido'}
    return $key
}
function Read-AcpiMsdm {
    if (-not ('AuditFirmwareRead' -as [type])) {
        Add-Type @'
using System.Runtime.InteropServices;
public static class AuditFirmwareRead {
 [DllImport("kernel32.dll", SetLastError=true)]
 public static extern uint GetSystemFirmwareTable(uint provider,uint table,[Out] byte[] bytes,uint size);
}
'@
    }
    $provider=[uint32]0x41435049;$table=[BitConverter]::ToUInt32([Text.Encoding]::ASCII.GetBytes('MSDM'),0)
    $size=[AuditFirmwareRead]::GetSystemFirmwareTable($provider,$table,$null,0)
    if (!$size) {throw (New-Object ComponentModel.Win32Exception([Runtime.InteropServices.Marshal]::GetLastWin32Error()))}
    if ($size -lt 56 -or $size -gt 1048576) {throw 'MSDM: tamaño de respuesta fuera de rango'}
    $bytes=New-Object byte[] $size
    $read=[AuditFirmwareRead]::GetSystemFirmwareTable($provider,$table,$bytes,$size)
    if (!$read) {throw (New-Object ComponentModel.Win32Exception([Runtime.InteropServices.Marshal]::GetLastWin32Error()))}
    if ($read -gt $size) {throw 'MSDM: tamaño cambiado durante lectura'}
    if ($read -lt $size) {$bytes=$bytes[0..($read-1)]}
    return ,$bytes
}
function Get-OemFirmware {
    $wmiState='empty'
    foreach ($query in @('SELECT OA3xOriginalProductKey FROM SoftwareLicensingService','SELECT * FROM SoftwareLicensingService')) {
        try {
            $items=@(Get-CimInstance -Query $query -OperationTimeoutSec 6 -ErrorAction Stop)
            if (!$items.Count) {Write-AuditLog 'OEM-WMI' 'Consulta sin registros; se intenta MSDM.' $null 'WARN';$wmiState='empty';break}
            $key=([string]$items[0].OA3xOriginalProductKey).Trim().ToUpperInvariant()
            if ($key -match '^[A-Z0-9]{5}(-[A-Z0-9]{5}){4}$') {
                $description=$items[0].OA3xOriginalProductKeyDescription
                if (!$description) {
                    try {$description=(Get-CimInstance -Query 'SELECT OA3xOriginalProductKeyDescription FROM SoftwareLicensingService' -OperationTimeoutSec 6 -ErrorAction Stop | Select-Object -First 1).OA3xOriginalProductKeyDescription}
                    catch {Write-AuditLog 'OEM-descripcion' 'No disponible; la clave recuperada se conserva.' $_ 'WARN'}
                }
                Write-AuditLog 'OEM' 'Recuperada; source=WMI; formato=correcto; valor=oculto'
                return @{Key=$key;Description=$description;Source='WMI';State='ok';WmiState='ok';MsdmState='not_needed'}
            }
            $wmiState='empty';if ($key) {$wmiState='invalid'}
            Write-AuditLog 'OEM-WMI' "state=$wmiState; se intenta ACPI/MSDM; valor=oculto" $null 'WARN';break
        } catch {$wmiState='error';Write-AuditLog 'OEM-WMI' ("Consulta fallida: "+$query) $_ 'WARN'}
    }
    try {
        $bytes=Read-AcpiMsdm
        try {$key=Convert-MsdmKey $bytes}
        catch {Write-AuditLog 'OEM-MSDM' 'Tabla accesible, datos inválidos; no se usa como clave.' $_ 'ERROR';return @{Key=$null;Source='none';State='invalid';WmiState=$wmiState;MsdmState='invalid'}}
        Write-AuditLog 'OEM' ("Recuperada; source=ACPI/MSDM; bytes="+$bytes.Length+"; checksum=correcto; WMI="+$wmiState+'; valor=oculto')
        return @{Key=$key;Source='ACPI/MSDM';State='ok';WmiState=$wmiState;MsdmState='ok'}
    } catch {
        $code=$_.Exception.NativeErrorCode
        if (!$code -and $_.Exception.InnerException) {$code=$_.Exception.InnerException.NativeErrorCode}
        $state='error';$msdm='error';if ($code -in 2,1168) {$msdm='not_exposed';if ($wmiState -eq 'empty') {$state='not_recovered'}}
        Write-AuditLog 'OEM-MSDM' "Lectura no recuperada; state=$msdm; WMI=$wmiState; win32=$code" $_ 'WARN'
        return @{Key=$null;Source='none';State=$state;WmiState=$wmiState;MsdmState=$msdm}
    }
}

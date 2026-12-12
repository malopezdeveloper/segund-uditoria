// One diagnostic command shared by automatic and manual advanced storage tests.
public static class StorageAudit
{
    public const string Command = @"
$ErrorActionPreference='Stop'
$external=@(Get-CimInstance Win32_DiskDrive -OperationTimeoutSec 5 | Where-Object {
 $_.InterfaceType -in @('USB','1394') -or $_.PNPDeviceID -match '^(USBSTOR|USB|SD|MMC)\\' -or $_.MediaType -match 'Removable'
} | ForEach-Object {([string]$_.SerialNumber -replace '\s','').ToUpperInvariant()} | Where-Object {$_})
Get-PhysicalDisk | Where-Object {
 ([string]$_.BusType) -notin @('USB','SD','MMC','1394','7','12','13','4') -and
 (([string]$_.SerialNumber -replace '\s','').ToUpperInvariant()) -notin $external
} | ForEach-Object {
 'DISCO: '+$_.FriendlyName+' | SN: '+$_.SerialNumber+' | Estado: '+$_.HealthStatus
 try { $_ | Get-StorageReliabilityCounter -ErrorAction Stop | Format-List DeviceId,Temperature,Wear,PowerOnHours,ReadErrorsUncorrected,WriteErrorsUncorrected | Out-String }
 catch {'Contadores no disponibles: '+$_.Exception.Message}
}";
}

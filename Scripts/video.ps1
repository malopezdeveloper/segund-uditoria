function Read-VideoTargets {
    if (-not ('AuditVideoNative' -as [type])) {Add-Type -Path (Join-Path $PSScriptRoot 'display_native.cs')}
    return @([AuditVideoNative]::Read())
}
function Get-NativeVideoCounts($records) {
    $counts=@{};$seen=@{};$kinds=@{0='VGA';4='DVI';5='HDMI';10='DisplayPort'}
    foreach ($record in $records) {
        $technology=[int]$record.technology;$kind=$kinds[$technology];if (!$kind -or !$record.connected) {continue}
        if ($technology -eq 0 -and !$record.connected -and !$record.name_valid) {continue}
        $identity="$($record.adapter)|$kind|target|$($record.target)"
        if ($record.name_valid -and $record.connector -ge 0) {$identity="$($record.adapter)|$kind|connector|$($record.connector)"}
        if (!$seen.ContainsKey($identity)) {$seen[$identity]=$true;$counts[$kind]=1+[int]$counts[$kind]}
    };return $counts
}

# Perfiles JSON portables compatibles con la versión Python. Nunca contienen checks/SN.
function Normalize-ProfileText($value) {return (([string]$value -replace '\s+',' ').Trim()).ToUpperInvariant()}
function Get-PortIdentity($manufacturer,$model,$sku='') {
    $bad=@('','N/D','NO DISPONIBLE','UNKNOWN','SYSTEM MANUFACTURER','SYSTEM PRODUCT NAME','DEFAULT STRING','TO BE FILLED BY O.E.M.')
    $manufacturer=Normalize-ProfileText $manufacturer;$model=Normalize-ProfileText $model;$sku=Normalize-ProfileText $sku
    if ($manufacturer -in $bad -or $model -in $bad) {return $null}
    if ($sku -in $bad) {$sku=''}
    return @{manufacturer=$manufacturer;model=$model;sku=$sku}
}
function Same-PortIdentity($a,$b) {return $a -and $b -and $a.manufacturer -eq $b.manufacturer -and $a.model -eq $b.model -and $a.sku -eq $b.sku}
function Get-VideoModelHints($identity) {
    if ($identity -and $identity.manufacturer -in 'DELL','DELL INC.' -and $identity.model -eq 'LATITUDE 5420') {return @{'HDMI'=1}}
    return @{}
}
function Read-PortProfiles($path) {
    if (!(Test-Path -LiteralPath $path)) {return @{version=1;profiles=@()}}
    if ((Get-Item -LiteralPath $path).Length -gt 1048576) {throw 'Archivo de perfiles demasiado grande'}
    $document=Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($document.version -ne 1 -or $null -eq $document.profiles -or $document.profiles -isnot [Array] -or $document.profiles.Count -gt 1000) {throw 'Formato de perfiles no admitido; archivo conservado'}
    return $document
}
function Convert-PortProfile($profile) {
    $identity=Get-PortIdentity $profile.manufacturer $profile.model $profile.sku
    if (!$identity -or $null -eq $profile.counts) {throw 'Identidad o cantidades no válidas'}
    $custom=@($profile.custom_types);if ($custom.Count -gt 100) {throw 'Demasiados tipos personalizados'}
    $seen=@{};foreach ($kind in $custom) {
        if (!$kind -or $kind.Length -gt 40 -or $seen.ContainsKey($kind) -or $script:catalog.ports -contains $kind) {throw 'Tipo personalizado no válido'}
        $seen[$kind]=$true
    }
    $counts=@{}
    if ($profile.counts -is [Collections.IDictionary]) {$keys=@($profile.counts.Keys)} else {$keys=@($profile.counts.PSObject.Properties.Name)}
    foreach ($key in $keys) {
        if ($profile.counts -is [Collections.IDictionary]) {$value=$profile.counts[$key]} else {$value=$profile.counts.$key}
        if ($key -notin $script:catalog.ports -and $key -notin $custom) {throw 'Tipo de puerto no admitido'}
        if (($value -isnot [int] -and $value -isnot [long]) -or $value -lt 0 -or $value -gt 32) {throw 'Cantidad de puerto no válida'}
        if ($value) {$counts[$key]=[int]$value}
    }
    return @{manufacturer=$identity.manufacturer;model=$identity.model;sku=$identity.sku;counts=$counts;custom_types=$custom}
}
function Get-PortProfile($path,$identity) {
    if (!$identity) {return $null}
    $document=Read-PortProfiles $path
    foreach ($profile in $document.profiles) {
        $candidate=Get-PortIdentity $profile.manufacturer $profile.model $profile.sku
        if (Same-PortIdentity $candidate $identity) {return (Convert-PortProfile $profile)}
    };return $null
}
function Move-ProfileFile($source,$target) {
    if ($env:OS -eq 'Windows_NT') {
        if (-not ('AuditProfileFile' -as [type])) {
            Add-Type @'
using System.Runtime.InteropServices;
public static class AuditProfileFile {
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)]
 public static extern bool MoveFileEx(string source,string target,uint flags);
}
'@
        }
        if (![AuditProfileFile]::MoveFileEx($source,$target,9)) {throw (New-Object ComponentModel.Win32Exception([Runtime.InteropServices.Marshal]::GetLastWin32Error()))}
    } else {[IO.File]::Move($source,$target,$true)}
}
function Save-PortProfile($path,$identity,$counts,$custom) {
    $entry=Convert-PortProfile @{manufacturer=$identity.manufacturer;model=$identity.model;sku=$identity.sku;counts=$counts;custom_types=@($custom)}
    $entry.updated=Get-Date -Format 'yyyy-MM-ddTHH:mm:ss'
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($path))
    $lockPath=$path+'.lock';$lock=$null;$temp=$path+'.'+[Guid]::NewGuid().ToString('N')+'.tmp'
    try {
        for ($i=0;$i -lt 20;$i++) {try {$lock=[IO.File]::Open($lockPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None);break} catch [IO.IOException] {if (!(Test-Path -LiteralPath $lockPath)) {throw};Start-Sleep -Milliseconds 50}}
        if (!$lock) {throw 'Perfiles en uso o bloqueo de una sesión anterior (.lock)'}
        $document=Read-PortProfiles $path;$profiles=@()
        foreach ($profile in $document.profiles) {
            if (!(Same-PortIdentity (Get-PortIdentity $profile.manufacturer $profile.model $profile.sku) $identity)) {$profiles+=$profile}
        }
        $profiles+=$entry
        $json=@{version=1;profiles=@($profiles)} | ConvertTo-Json -Depth 10
        [IO.File]::WriteAllText($temp,$json,(New-Object Text.UTF8Encoding($false)))
        if (Test-Path -LiteralPath $path) {[IO.File]::Copy($path,$path+'.bak',$true)}
        Move-ProfileFile $temp $path
        Write-AuditLog 'perfil-puertos' ("Guardado; modelo="+$identity.model+"; SKU="+$identity.sku+'; sin checks')
    } finally {if (Test-Path -LiteralPath $temp) {Remove-Item -LiteralPath $temp};if ($lock) {$lock.Dispose();Remove-Item -LiteralPath $lockPath}}
}

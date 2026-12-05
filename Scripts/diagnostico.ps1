# Registro compartido por los runspaces, sin claves completas ni tablas binarias.
function Protect-LogText($value) {
    return ([string]$value -replace '(?i)\b[A-Z0-9]{5}(-[A-Z0-9]{5}){4}\b','[CLAVE OCULTA]')
}
function Set-AuditLogContext($path,$session,$context=$null) {
    $script:AuditLogPath=$path;$script:AuditSession=$session
    if ($context) {$script:AuditLogContext=$context}
    else {$script:AuditLogContext=[hashtable]::Synchronized(@{Path=$path;Session=$session})}
}
function Write-AuditLog($stage,$message,$errorRecord=$null,$level='INFO') {
    if ($script:AuditLogContext) {$script:AuditLogPath=$script:AuditLogContext.Path}
    if (!$script:AuditLogPath) {return}
    $detail=''
    if ($errorRecord) {
        $ex=$errorRecord.Exception
        if (!$ex) {$ex=$errorRecord}
        $detail=' | type='+$ex.GetType().FullName+' | '+[string]$ex.Message+' | hresult='+[string]$ex.HResult
        if ($ex.NativeErrorCode) {$detail+=' | win32='+[string]$ex.NativeErrorCode}
        if ($errorRecord.FullyQualifiedErrorId) {$detail+=' | id='+$errorRecord.FullyQualifiedErrorId}
        if ($errorRecord.ScriptStackTrace) {$detail+=' | stack='+$errorRecord.ScriptStackTrace}
    }
    $line=Protect-LogText ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss.fff')+" $level pid=$PID session=$script:AuditSession stage=$stage | $message$detail")
    $mutex=$null;$locked=$false
    try {
        $mutex=New-Object Threading.Mutex($false,'SegundaAuditoriaDiagnosticLog')
        try {$locked=$mutex.WaitOne(2000)} catch [Threading.AbandonedMutexException] {$locked=$true}
        if (!$locked) {return}
        if ($script:AuditLogContext) {$script:AuditLogPath=$script:AuditLogContext.Path}
        $stream=New-Object IO.FileStream($script:AuditLogPath,[IO.FileMode]::Append,[IO.FileAccess]::Write,[IO.FileShare]::ReadWrite)
        $writer=New-Object IO.StreamWriter($stream,(New-Object Text.UTF8Encoding($false)))
        try {$writer.WriteLine($line)} finally {$writer.Dispose();$stream.Dispose()}
    } catch {Write-Verbose 'No se pudo escribir el diagnóstico.'}
    finally {if ($locked) {$mutex.ReleaseMutex()};if ($mutex) {$mutex.Dispose()}}
}
function Initialize-AuditLog($directory) {
    $session=[Guid]::NewGuid().ToString('N').Substring(0,12)
    $script:AuditLogStamp=(Get-Date -Format 'yyyyMMdd_HHmmss_fff')+'_'+$session
    $name='SN_NO_DISPONIBLE_'+$script:AuditLogStamp+'.log'
    $paths=@((Join-Path $directory ('snapshoot/'+$name)),(Join-Path ([IO.Path]::GetTempPath()) ('SegundaAuditoria/snapshoot/'+$name)))
    foreach ($path in $paths) {
        try {
            [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($path))
            $stream=[IO.File]::Open($path,[IO.FileMode]::Append,[IO.FileAccess]::Write,[IO.FileShare]::ReadWrite);$stream.Dispose()
            Set-AuditLogContext $path $session
            Write-AuditLog 'inicio' ("PS="+$PSVersionTable.PSVersion+" | arch64="+[Environment]::Is64BitProcess+" | OS="+[Environment]::OSVersion+" | log="+$path)
            if ($path -ne $paths[0]) {Write-AuditLog 'log' 'Directorio de aplicación no escribible; se usa temporal.' $null 'WARN'}
            return $path
        } catch {}
    }
    return $null
}

function Set-AuditSerial($serial) {
    if (($script:reportProcess -and !$script:reportProcess.HasExited) -or ($script:manualProcess -and !$script:manualProcess.HasExited)) {return}
    if (!$script:AuditLogContext) {return}
    $serial=([string]$serial).Trim()
    if (!$serial -or $serial -in @('N/D','CONSULTANDO…','NO DISPONIBLE')) {return}
    $safe=($serial -replace '[<>:"/\\|?*\x00-\x1f]','_').Trim(' ','.')
    if ($safe.Length -gt 100) {$safe=$safe.Substring(0,100)}
    if (!$safe) {return}
    $target=Join-Path ([IO.Path]::GetDirectoryName($script:AuditLogContext.Path)) ($safe+'_'+$script:AuditLogStamp+'.log')
    if ($target -eq $script:AuditLogContext.Path) {return}
    $mutex=New-Object Threading.Mutex($false,'SegundaAuditoriaDiagnosticLog');$locked=$false
    try {
        try {$locked=$mutex.WaitOne(2000)} catch [Threading.AbandonedMutexException] {$locked=$true}
        if (!$locked) {return}
        [IO.File]::Move($script:AuditLogContext.Path,$target)
        $script:AuditLogContext.Path=$target;$script:AuditLogPath=$target
    } catch {Write-AuditLog 'log-SN' 'No se pudo cambiar el nombre del log; se conserva el anterior.' $_ 'WARN'}
    finally {if ($locked) {$mutex.ReleaseMutex()};$mutex.Dispose()}
}

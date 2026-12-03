# Registro compartido por los runspaces, sin claves completas ni tablas binarias.
function Protect-LogText($value) {
    return ([string]$value -replace '(?i)\b[A-Z0-9]{5}(-[A-Z0-9]{5}){4}\b','[CLAVE OCULTA]')
}
function Set-AuditLogContext($path,$session) {$script:AuditLogPath=$path;$script:AuditSession=$session}
function Write-AuditLog($stage,$message,$errorRecord=$null,$level='INFO') {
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
        if ((Test-Path -LiteralPath $script:AuditLogPath) -and (Get-Item -LiteralPath $script:AuditLogPath).Length -gt 2MB) {
            if (Test-Path -LiteralPath ($script:AuditLogPath+'.1')) {Move-Item -LiteralPath ($script:AuditLogPath+'.1') -Destination ($script:AuditLogPath+'.2') -Force}
            Move-Item -LiteralPath $script:AuditLogPath -Destination ($script:AuditLogPath+'.1') -Force
        }
        [IO.File]::AppendAllText($script:AuditLogPath,$line+[Environment]::NewLine,(New-Object Text.UTF8Encoding($false)))
    } catch {Write-Verbose 'No se pudo escribir el diagnóstico.'}
    finally {if ($locked) {$mutex.ReleaseMutex()};if ($mutex) {$mutex.Dispose()}}
}
function Initialize-AuditLog($directory) {
    $session=[Guid]::NewGuid().ToString('N').Substring(0,12)
    $paths=@((Join-Path $directory 'SegundaAuditoria-PowerShell.log'),(Join-Path ([IO.Path]::GetTempPath()) 'SegundaAuditoria/SegundaAuditoria-PowerShell.log'))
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

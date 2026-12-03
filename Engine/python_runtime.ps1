# Selección de Python sin instalar runtimes ni depender del predeterminado de py.
function Test-AuditPython($candidate) {
    $probe=@'
import json,sys,struct,platform,sysconfig
ok=(3,10)<=sys.version_info[:2]<(3,15) and struct.calcsize('P')==8 and platform.python_implementation()=='CPython' and platform.machine().lower() in ('amd64','x86_64') and not sysconfig.get_config_var('Py_GIL_DISABLED')
if ok: print(json.dumps({'executable':sys.executable,'version':platform.python_version()}))
sys.exit(0 if ok else 1)
'@
    $oldAutomatic=[Environment]::GetEnvironmentVariable('PYTHON_MANAGER_AUTOMATIC_INSTALL','Process')
    $oldAllow=[Environment]::GetEnvironmentVariable('PYLAUNCHER_ALLOW_INSTALL','Process')
    try {
        $env:PYTHON_MANAGER_AUTOMATIC_INSTALL='false'
        Remove-Item Env:\PYLAUNCHER_ALLOW_INSTALL -ErrorAction SilentlyContinue
        $invokeArgs=@($candidate.Prefix)+@('-c',$probe)
        $output=@(& $candidate.Command @invokeArgs 2>$null)
        if ($LASTEXITCODE -ne 0) {return $null}
        $info=($output -join "`n") | ConvertFrom-Json -ErrorAction Stop
        if ($info.executable -and (Test-Path -LiteralPath $info.executable -PathType Leaf)) {return $info}
    } catch {return $null}
    finally {
        [Environment]::SetEnvironmentVariable('PYTHON_MANAGER_AUTOMATIC_INSTALL',$oldAutomatic,'Process')
        [Environment]::SetEnvironmentVariable('PYLAUNCHER_ALLOW_INSTALL',$oldAllow,'Process')
    }
    return $null
}
function Get-AuditCandidates($engine) {
    if ($env:AUDITORIA_PYTHON) {@{Command=$env:AUDITORIA_PYTHON;Prefix=@()}}
    $venv=Join-Path $engine '.venv/Scripts/python.exe'
    if (Test-Path -LiteralPath $venv -PathType Leaf) {@{Command=$venv;Prefix=@()}}
    $py=Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($py) {
        foreach ($version in @('3.12','3.13','3.14','3.11','3.10')) {
            @{Command=$py.Source;Prefix=@('-'+$version)}
            @{Command=$py.Source;Prefix=@('-'+$version+'-64')}
        }
    }
    foreach ($name in @('python.exe','python3.exe')) {
        foreach ($command in @(Get-Command $name -CommandType Application -All -ErrorAction SilentlyContinue)) {
            # Un alias de Store puede abrir la tienda aunque no haya ningún runtime.
            if ($command.Source -notmatch '[\\/]Microsoft[\\/]WindowsApps[\\/]') {@{Command=$command.Source;Prefix=@()}}
        }
    }
}
function Find-AuditPython($engine,$probe=${function:Test-AuditPython},$candidates=$null) {
    if ($null -eq $candidates) {$candidates=@(Get-AuditCandidates $engine)}
    foreach ($candidate in $candidates) {
        $result=& $probe $candidate
        if ($result) {return $result}
    }
    return $null
}

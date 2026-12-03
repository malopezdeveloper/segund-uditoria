# Entrada común de los CMD; conserva --onefile, --demo y demás argumentos.
$ErrorActionPreference='Stop'
try {
    $launchArguments=@($args)
    . (Join-Path $PSScriptRoot 'python_runtime.ps1')
    $mode=$launchArguments[0]
    if ($mode -notin 'build','run') {throw 'Modo no válido. Usa compilar.cmd o iniciar.cmd.'}
    $python=Find-AuditPython $PSScriptRoot
    if (!$python) {
        Write-Host 'No se encontró un intérprete CPython x64 compatible (3.10 a 3.14).'
        Write-Host 'Tener py.exe instalado no significa que Python esté instalado.'
        Write-Host 'Si utilizas Python Install Manager, instala el recomendado con: py install 3.12'
        Write-Host 'También puedes instalar Python x64 desde https://www.python.org/downloads/windows/'
        Write-Host 'Después vuelve a ejecutar compilar.cmd. No se ha instalado nada automáticamente.'
        exit 1
    }
    Write-Host ('Python seleccionado: '+$python.version+' | '+$python.executable)
    $forward=@(Join-Path $PSScriptRoot 'preparar.py')+@($launchArguments)
    & $python.executable @forward
    exit $LASTEXITCODE
} catch {Write-Host ('No se pudo iniciar: '+$_.Exception.Message);exit 1}

@echo off
setlocal
set "AUDIT_PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if exist "%SystemRoot%\Sysnative\WindowsPowerShell\v1.0\powershell.exe" set "AUDIT_PS=%SystemRoot%\Sysnative\WindowsPowerShell\v1.0\powershell.exe"
"%AUDIT_PS%" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0lanzar.ps1" build %*
if errorlevel 1 (
 echo La operacion ha fallado. Revisa el mensaje anterior.
 pause
 exit /b 1
)
pause

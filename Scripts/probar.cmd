@echo off
setlocal
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0probar.ps1"
if errorlevel 1 (
 echo Ha fallado la comprobacion.
 pause
 exit /b 1
)
pause

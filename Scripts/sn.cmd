@echo off
setlocal
title Caracteristicas del equipo - PowerShell
if not exist "%~dp0sn.ps1" (
 echo Falta sn.ps1. Copia la carpeta Scripts completa.
 pause
 exit /b 1
)
set "PS_EXE=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if exist "%SystemRoot%\Sysnative\WindowsPowerShell\v1.0\powershell.exe" set "PS_EXE=%SystemRoot%\Sysnative\WindowsPowerShell\v1.0\powershell.exe"
"%PS_EXE%" -NoLogo -NoProfile -STA -WindowStyle Hidden -ExecutionPolicy Bypass -File "%~dp0sn.ps1" %*
if errorlevel 1 pause

@echo off
setlocal
where py >nul 2>nul
if not errorlevel 1 (
 py -3.12 -c "import sys" >nul 2>nul
 if not errorlevel 1 (
  py -3.12 "%~dp0preparar.py" build %*
  goto resultado
 )
 py -3 "%~dp0preparar.py" build %*
 goto resultado
)
where python >nul 2>nul
if errorlevel 1 (
 echo Instala Python 3.12 de 64 bits y vuelve a ejecutar este archivo.
 pause
 exit /b 1
)
python "%~dp0preparar.py" build %*
:resultado
if errorlevel 1 (
 echo La operacion ha fallado. Revisa el mensaje anterior.
 pause
 exit /b 1
)
pause

@echo off
rem Instala el Buscador en Windows: doble clic aqui.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalar_windows.ps1" %*
echo.
pause

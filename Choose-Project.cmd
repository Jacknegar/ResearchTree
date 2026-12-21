@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".work\" mkdir ".work"
set "TEMP=%CD%\.work"
set "TMP=%TEMP%"
set "TMPDIR=%TEMP%"
set "PY=python"
if exist "runtime\python.exe" set "PY=%CD%\runtime\python.exe"
"%PY%" -X utf8 -B scripts\launch.py %*
if errorlevel 1 pause

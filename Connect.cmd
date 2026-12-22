@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".work\" mkdir ".work"
set "TEMP=%CD%\.work"
set "TMP=%TEMP%"
set "TMPDIR=%TEMP%"
set "PY=python"
if exist "runtime\python.exe" set "PY=%CD%\runtime\python.exe"
chcp 65001 >nul
"%PY%" -X utf8 -B scripts\launch.py --setup all %*
set "RESULT=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RESULT%

@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".work\" mkdir ".work" || goto failed
set "TEMP=%CD%\.work"
set "TMP=%TEMP%"
set "TMPDIR=%TEMP%"
set "PYTHONUTF8=1"
set "PY=python"
if exist "runtime\python.exe" set "PY=%CD%\runtime\python.exe"
set "PROJECT=%~1"
if not defined PROJECT set "PROJECT=."
set "OPEN="
if /i "%~2"=="--no-open" set "OPEN=--no-open"
"%PY%" -X utf8 -B scripts\launch.py "%PROJECT%" %OPEN% || goto failed
exit /b 0
:failed
echo Could not open Yanji. Check Python and the error above.
pause
exit /b 1

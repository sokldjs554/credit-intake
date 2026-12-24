@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PY=python"
where py >nul 2>&1
if not errorlevel 1 set "PY=py -3"
%PY% -X utf8 -B -S check71.py
if errorlevel 1 goto failed
%PY% -X utf8 -B -S check71b.py
if errorlevel 1 goto failed
%PY% -X utf8 -B -S check71c.py
if not errorlevel 1 goto done
:failed
echo Check the message above. Python 3.10 or newer required.
:done
pause

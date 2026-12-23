@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
where py >nul 2>&1
if errorlevel 1 goto python
py -3 -X utf8 -B -S check69.py
goto finish
:python
python -X utf8 -B -S check69.py
:finish
if errorlevel 1 echo Check the message above. Python 3.10 or newer required.
pause

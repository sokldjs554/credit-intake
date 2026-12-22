@echo off
setlocal
set "HERE=%~dp0"
set "BASE=%USERPROFILE%\Desktop"
for %%d in ("%HERE%.." "%HERE%..\.." "%HERE%..\..\.." "%HERE%..\..\..\..") do if exist "%%~fd\credit36\.venv\Scripts\python.exe" set "BASE=%%~fd"
set "PY=%BASE%\credit36\.venv\Scripts\python.exe"
if not exist "%PY%" goto location
set "PYTHONPATH=%USERPROFILE%\credit42-pdf-v1;%USERPROFILE%\credit40-onnx-v1"
set "PYTHONHOME="
set "PYTHONNOUSERSITE=1"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "OMP_NUM_THREADS=1"
set "OMP_THREAD_LIMIT=1"
set "MKL_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
echo PDF 42.1 - offline CPU. No AI Hub files or retraining.
"%PY%" -B -u "%HERE%replay.py" "%BASE%"
if errorlevel 1 goto failed
start "" explorer.exe "%USERPROFILE%\credit33-results"
pause
exit /b 0
:location
echo Extract this folder beside credit36 and the original credit42 folder.
:failed
pause
exit /b 1

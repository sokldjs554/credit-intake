@echo off
setlocal
set "KIT=%~dp0"
set "BASE=%USERPROFILE%\Desktop"
for %%d in ("%KIT%.." "%KIT%..\.." "%KIT%..\..\..") do if exist "%%~fd\credit36\.venv\Scripts\python.exe" set "BASE=%%~fd"
set "PY=%BASE%\credit36\.venv\Scripts\python.exe"
if not exist "%PY%" goto location
set "PYTHONHOME="
set "PYTHONNOUSERSITE=1"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "OMP_NUM_THREADS=1"
set "OMP_THREAD_LIMIT=1"
set "OPENBLAS_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
set "PYTHONPATH=%USERPROFILE%\credit42-pdf-v1;%USERPROFILE%\credit40-onnx-v1;%BASE%\credit33-replay"
echo Stage 44 - existing FP32 model and four synthetic PDFs only.
"%PY%" -B -u "%KIT%run44.py"
if errorlevel 1 goto failed
start "" explorer.exe "%USERPROFILE%\credit33-results"
pause
exit /b 0
:failed
echo Do not upload models or documents. Check the message above.
pause
exit /b 1
:location
echo Extract credit44 beside credit36 and credit42 on the PC used for stage 43.1.
pause
exit /b 1

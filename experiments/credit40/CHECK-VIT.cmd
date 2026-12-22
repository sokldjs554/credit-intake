@echo off
setlocal
set "KIT=%~dp0"
set "PYTHONHOME="
set "PYTHONNOUSERSITE=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "OPENBLAS_NUM_THREADS=1"
set "OMP_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
set "BASE=%USERPROFILE%\Desktop"
if exist "%KIT%..\credit36\.venv\Scripts\python.exe" set "BASE=%KIT%.."
if exist "%KIT%..\..\credit36\.venv\Scripts\python.exe" if not exist "%BASE%\credit36\.venv\Scripts\python.exe" set "BASE=%KIT%..\.."
if not exist "%BASE%\credit36\.venv\Scripts\python.exe" goto location
if not exist "%BASE%\credit33-replay\run\logs\freeze.json" goto location
pushd "%BASE%\credit33-replay" || goto location
set "CREDIT40_DEPS=%USERPROFILE%\credit40-onnx-v1"
set "PYTHONPATH=%CREDIT40_DEPS%;%CD%"
"%BASE%\credit36\.venv\Scripts\python.exe" -B -u "%KIT%install40.py"
if errorlevel 1 goto failed
echo Credit 40 - CPU fine-tuning and independent evaluation - 632 VS1 / VL1, then 71301 VS / VL
"%BASE%\credit36\.venv\Scripts\python.exe" -B -u "%KIT%run40.py" --hands-on --check-only
set "rc=%errorlevel%"
popd
pause
exit /b %rc%
:failed
popd
echo ONNX preparation failed. No documents have been opened.
pause
exit /b 1
:location
echo Place the credit40 folder next to credit36 and credit33-replay, then try again.
pause
exit /b 1

@echo off
setlocal
set "KIT=%~dp0"
set "SKIP_PDF42="
set "BASE=%USERPROFILE%\Desktop"
for %%d in ("%KIT%.." "%KIT%..\.." "%KIT%..\..\..") do if exist "%%~fd\credit36\.venv\Scripts\python.exe" set "BASE=%%~fd"
set "PY=%BASE%\credit36\.venv\Scripts\python.exe"
if not exist "%PY%" goto location
if not exist "%BASE%\credit33-replay\credit33.py" goto location
set "PYTHONHOME="
set "PYTHONNOUSERSITE=1"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "OMP_NUM_THREADS=1"
set "OMP_THREAD_LIMIT=1"
set "OPENBLAS_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
set "PYTHONPATH=%USERPROFILE%\credit42-pdf-v1;%USERPROFILE%\credit40-onnx-v1;%BASE%\credit33-replay"
pushd "%BASE%\credit33-replay" || goto location
echo Step 42 - Checking files. First run installs two verified PDF libraries from PyPI.
"%PY%" -I -B -u "%KIT%stage42\prepare.py"
if errorlevel 2 goto failed
if errorlevel 1 goto deps
goto run
:deps
echo PDF setup failed. Numeric work can run offline. Recheck PDF later using PDF-ONLY.cmd.
set "SKIP_PDF42=1"
if /i "%~1"=="--pdf-only" goto failed
:run
"%PY%" -B -u "%KIT%stage42\run.py" %1
set "rc=%errorlevel%"
if not "%rc%"=="0" goto failed
popd
start "" explorer.exe "%USERPROFILE%\credit33-results"
pause
exit /b 0
:failed
popd
echo See the error above. Do not send any source archive, key or model.
pause
exit /b 1
:location
echo Extract beside credit36 and credit33-replay on the same Windows PC.
pause
exit /b 1

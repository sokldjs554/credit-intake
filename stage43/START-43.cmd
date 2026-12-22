@echo off
setlocal
set "KIT=%~dp0"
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
echo Stage 43.1 - local CPU. Do not close the window.
"%PY%" -B -u "%KIT%start43.py" "%BASE%" %1
if errorlevel 1 goto failed
popd
start "" explorer.exe "%USERPROFILE%\credit33-results"
pause
exit /b 0
:failed
popd
echo Check the message above. Do not upload training data or models.
pause
exit /b 1
:location
echo Extract the folder beside the original credit36 and credit33-replay directories.
pause
exit /b 1

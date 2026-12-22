@echo off
setlocal
set "KIT=%~dp0"
set "BASE=%USERPROFILE%\Desktop"
for %%d in ("%KIT%.." "%KIT%..\.." "%KIT%..\..\..") do if exist "%%~fd\credit36\.venv\Scripts\python.exe" set "BASE=%%~fd"
if not exist "%BASE%\credit36\.venv\Scripts\python.exe" goto location
if not exist "%BASE%\credit33-replay\run\logs\freeze.json" goto location
set "PYTHONHOME="
set "PYTHONNOUSERSITE=1"
set "OMP_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
set "PYTHONPATH=%USERPROFILE%\credit40-onnx-v1;%BASE%\credit33-replay"
pushd "%BASE%\credit33-replay" || goto location
echo Diagnostic 41 - local CPU only. Select 632 VS1 / VL1 then 71301 VS / VL.
"%BASE%\credit36\.venv\Scripts\python.exe" -B -u "%KIT%check.py"
set "rc=%errorlevel%"
popd
pause
exit /b %rc%
:location
echo Place the extracted folder beside credit36 and credit33-replay on the same Windows PC.
pause
exit /b 1

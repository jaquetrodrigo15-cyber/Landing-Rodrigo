@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH="
set "PYTHONNOUSERSITE=1"
set "PY=python"
python -c "import sys;sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 goto setup
for /f "delims=" %%p in ('powershell.exe -NoProfile -Command "(Get-Item (Get-Command node).Source).Directory.Parent.Parent.FullName"') do set "PY=%%p\python\python.exe"
:setup
if not exist ".deps\monti-ready" (
  "%PY%" -m pip install --disable-pip-version-check --target .deps -r requirements.txt
  if errorlevel 1 goto problem
  echo ok>.deps\monti-ready
)
set "PYTHONPATH=%CD%\.deps"
if /i "%~1"=="pruebas" (
  "%PY%" -m unittest -v test_monti
  exit /b
)
if /i "%~1"=="clave" (
  "%PY%" local_monti.py --mostrar
  exit /b
)
"%PY%" local_monti.py
if not errorlevel 1 exit /b
:problem
echo Verifica Python, internet y que no haya otra ventana de MONTI abierta.
pause
exit /b 1

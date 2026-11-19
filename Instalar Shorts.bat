@echo off
rem Instala lo necesario para los Shorts automaticos. Doble clic y esperar.
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo No encuentro Python. Instalalo desde https://www.python.org/downloads/
  echo marcando "Add python.exe to PATH", y vuelve a abrir este archivo.
  pause
  exit /b 1
)
if not exist .venv\Scripts\python.exe (
  echo [1/2] Creando el entorno...
  py -m venv .venv
)
echo [2/2] Instalando (tarda unos minutos)...
.venv\Scripts\python.exe -m pip install --upgrade pip >nul
.venv\Scripts\python.exe -m pip install -r requirements-shorts.txt
if errorlevel 1 (
  echo Ha habido un error. Haz una foto de esta ventana y enviasela a Claude.
  pause
  exit /b 1
)
echo.
echo === Listo. Ahora abre "Shorts.bat" ===
pause

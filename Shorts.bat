@echo off
rem Shorts automaticos para YouTube. Sin argumentos abre el menu.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Primero haz doble clic en "Instalar Shorts.bat".
  if not "%1"=="diario" pause
  exit /b 1
)
.venv\Scripts\python.exe -m shorts_auto %*
if errorlevel 1 if not "%1"=="diario" pause

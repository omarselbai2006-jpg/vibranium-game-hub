@echo off
chcp 65001 >nul
setlocal
set PYTHONUTF8=1
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Алдымен setup.bat іске қосыңыз.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" scripts\start.py %*
if errorlevel 1 pause

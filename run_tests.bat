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
rem Мысалы: run_tests.bat, run_tests.bat api, run_tests.bat load
set "TASK=%~1"
if "%TASK%"=="" set "TASK=all"
cd backend
"..\.venv\Scripts\python.exe" -m app.qa %TASK%
set "CODE=%errorlevel%"
if not "%~2"=="--no-pause" pause
exit /b %CODE%

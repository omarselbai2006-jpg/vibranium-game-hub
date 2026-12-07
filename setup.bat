@echo off
chcp 65001 >nul
setlocal
set PYTHONUTF8=1
cd /d "%~dp0"

set "PY="
for %%V in (3.12 3.13 3.14) do if not defined PY (
  py -%%V -V >nul 2>&1 && set "PY=py -%%V"
)
if not defined PY (
  echo Python 3.12 табылмады: https://www.python.org/downloads/
  goto fail
)
where node >nul 2>&1
if errorlevel 1 (
  echo Node.js 24 табылмады: https://nodejs.org/
  goto fail
)

echo [1/6] Python ортасы
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
if errorlevel 1 goto fail
echo [2/6] Python кітапханалары
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r backend\requirements-dev.txt
if errorlevel 1 goto fail
echo [3/6] Frontend кітапханалары
call npm ci --prefix frontend --no-fund --no-audit
if errorlevel 1 goto fail
echo [4/6] E2E тесттерге арналған Chromium
".venv\Scripts\python.exe" -m playwright install chromium
if errorlevel 1 goto fail
echo [5/6] Баптаулар және деректер қоры
".venv\Scripts\python.exe" scripts\setup_env.py
if errorlevel 1 goto fail
pushd backend
"..\.venv\Scripts\python.exe" -m app.seed
set "CODE=%errorlevel%"
popd
if not "%CODE%"=="0" goto fail
echo [6/6] Frontend құрастыру
call npm run build --prefix frontend
if errorlevel 1 goto fail

echo.
echo Дайын. Енді start.bat іске қосыңыз.
if not "%~1"=="--no-pause" pause
exit /b 0

:fail
echo.
echo Орнату аяқталмады. Жоғарыдағы қатені қараңыз.
if not "%~1"=="--no-pause" pause
exit /b 1

@echo off
chcp 65001 >nul
cd /d "%~dp0.."
where python >nul 2>nul
if errorlevel 1 (
  echo ⚠️ Python 3 belum terpasang. Pasang dulu: https://www.python.org/downloads/
  pause
  exit /b 1
)
set MONDAY_PORT=8765
if "%MONDAY_HOST%"=="" set MONDAY_HOST=127.0.0.1
set URL_HOST=%MONDAY_HOST%
if "%URL_HOST%"=="0.0.0.0" set URL_HOST=127.0.0.1
echo 🌐 Menyalakan Monday di http://%URL_HOST%:%MONDAY_PORT%
start "Monday Server" /min python antarmuka\server.py --host %MONDAY_HOST% --port %MONDAY_PORT% %*
timeout /t 2 >nul
start "" http://%URL_HOST%:%MONDAY_PORT%
echo ✅ Buka http://%URL_HOST%:%MONDAY_PORT%. Tutup jendela "Monday Server" untuk berhenti.
pause

@echo off
title AUTOTRADE 15 (PAPER)
cd /d "%~dp0"
where py >nul 2>nul || goto nopython
if not exist .venv\Scripts\python.exe py -3.12 -m venv .venv || goto failed
.venv\Scripts\python.exe -m pip install -q -e . || goto failed
if not exist config.toml (
  copy config.example.toml config.toml >nul
  echo Set symbol and commission_per_lot, save, close Notepad.
  notepad config.toml
)
.venv\Scripts\python.exe -m autotrade15
pause
exit /b
:nopython
echo Python is missing. Install Python 3.12 from https://www.python.org and run this file again.
pause
exit /b 1
:failed
echo Setup failed, see the messages above. Python 3.12 is required.
pause
exit /b 1

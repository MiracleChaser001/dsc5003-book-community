@echo off
rem Start the API and the frontend, then open the application in a browser.
rem Double-click this file, or run it from a terminal with optional flags:
rem     run.bat --no-browser
setlocal
cd /d "%~dp0"

set "PY=python"
if exist "app\.venv\Scripts\python.exe" set "PY=app\.venv\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"

"%PY%" scripts\run_dev.py %*
if errorlevel 1 pause

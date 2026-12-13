@echo off
setlocal
cd /d "%~dp0"
set "MURTEKA_URL=https://murteka.pythonanywhere.com"
".venv\Scripts\python.exe" main.py
if errorlevel 1 pause

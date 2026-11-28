@echo off
rem Nightly 0050 scan for Windows. Works from any current folder.
chcp 65001 >nul
cd /d "%~dp0.."
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -I -W ignore scripts\monitor_email.py data_live scripts\vendor data
exit /b %ERRORLEVEL%

@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "RUNPY=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not exist "%RUNPY%" set "RUNPY=python"
if exist "..\.venv\Scripts\python.exe" set "RUNPY=..\.venv\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "RUNPY=.venv\Scripts\python.exe"
if exist ".runtime\python.exe" set "RUNPY=.runtime\python.exe"
"%RUNPY%" -B library.py --reset-code
pause

@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "RUNPY=%~dp0.runtime\python.exe"
if exist "%RUNPY%" goto start
if not defined LIBRARY_VENV set "LIBRARY_VENV=%~dp0.venv"
set "RUNPY=%LIBRARY_VENV%\Scripts\python.exe"
if exist "%RUNPY%" goto start
echo Первый запуск. Загружаю Python и библиотеки в папку приложения. Не закрывайте окно.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-library.ps1"
if errorlevel 1 goto failed
set "RUNPY=%~dp0.runtime\python.exe"
if exist "%RUNPY%" goto start
:failed
pause
exit /b 1
:start
set "PYTHONHOME="
set "PYTHONPATH="
set "PIP_NO_INDEX=1"
set "STREAMLIT_BROWSER_GATHER_USAGE_STATS=false"
set "STREAMLIT_SERVER_FILE_WATCHER_TYPE=none"
"%RUNPY%" -B launch.py
if not errorlevel 1 exit /b 0
echo Не удалось открыть библиотеку. Проверьте, что архив полностью распакован.
pause
exit /b 1

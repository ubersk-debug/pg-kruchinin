@echo off
setlocal
chcp 65001 >nul
set "LIBRARY_EMPTY=1"
set "LIBRARY_DB=%~dp0.library-data\work.sqlite3"
set "STREAMLIT_SERVER_PORT=8502"
if exist "%~dp0..\.venv\Scripts\python.exe" set "LIBRARY_VENV=%~dp0..\.venv"
call "%~dp0Сброс пароля.cmd"

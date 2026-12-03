@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Run Cyberpunk Forge from this folder without installing it.
set "CPFORGE_ROOT=%~dp0"
rem src always goes first on PYTHONPATH: the venv's editable install records an absolute
rem path to src, which breaks once this folder is moved or renamed.
if defined PYTHONPATH set "PYTHONPATH=%CPFORGE_ROOT%src;%PYTHONPATH%"
if not defined PYTHONPATH set "PYTHONPATH=%CPFORGE_ROOT%src"
rem No parenthesised block around the python call: %ERRORLEVEL% inside one is expanded
rem before python runs, which would return the old errorlevel instead of python's.
if not exist "%CPFORGE_ROOT%.venv\Scripts\python.exe" goto :system
"%CPFORGE_ROOT%.venv\Scripts\python.exe" -m cpforge %*
exit /b %ERRORLEVEL%
:system
python -m cpforge %*
exit /b %ERRORLEVEL%

@echo off
rem Double-click: starts the local server and opens the page in the default browser.
rem Python 3.11 is the version the project packages and the fitted models use.
cd /d "%~dp0"
title GitHub star bands - close this window to stop the site
set "PY=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
if exist "%PY%" (
  "%PY%" webapp\server.py
) else (
  py -3.11 webapp\server.py
)
if errorlevel 1 pause

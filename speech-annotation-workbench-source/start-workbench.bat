@echo off
setlocal
powershell -ExecutionPolicy Bypass -File "%~dp0start-workbench.ps1" %*
exit /b %errorlevel%

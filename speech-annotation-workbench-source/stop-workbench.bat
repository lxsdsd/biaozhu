@echo off
setlocal
powershell -ExecutionPolicy Bypass -File "%~dp0stop-workbench.ps1" %*
exit /b %errorlevel%

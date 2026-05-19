@echo off
setlocal
powershell -ExecutionPolicy Bypass -File "%~dp0reset-workbench.ps1" %*
exit /b %errorlevel%

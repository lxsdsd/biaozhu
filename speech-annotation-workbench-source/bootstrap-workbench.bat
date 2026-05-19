@echo off
setlocal
powershell -ExecutionPolicy Bypass -File "%~dp0bootstrap-workbench.ps1" %*
exit /b %errorlevel%

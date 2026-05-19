@echo off
setlocal
powershell -ExecutionPolicy Bypass -File "%~dp0healthcheck-workbench.ps1" %*
exit /b %errorlevel%

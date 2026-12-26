@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_naver_poster.ps1" %*
exit /b %ERRORLEVEL%

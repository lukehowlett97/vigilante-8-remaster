@echo off
setlocal
call "%~dp0play_stability.cmd" "%~1" "%~2" --remaster
exit /b %errorlevel%

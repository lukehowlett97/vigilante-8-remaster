@echo off
setlocal
set "RECOMPONE_CLYDE_2026=1"
call "%~dp0play_remaster.cmd" "%~1" "%~2"
exit /b %errorlevel%

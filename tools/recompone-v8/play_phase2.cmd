@echo off
setlocal
set "RECOMPONE_OIL_2026=1"
call "%~dp0play_clyde.cmd" "%~1" "%~2"
exit /b %errorlevel%

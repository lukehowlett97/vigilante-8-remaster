@echo off
setlocal
set "RECOMPONE_RALLY_2026=1"
call "%~dp0play_phase3.cmd" "%~1" "%~2"
exit /b %errorlevel%

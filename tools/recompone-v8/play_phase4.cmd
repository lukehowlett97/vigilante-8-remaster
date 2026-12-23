@echo off
setlocal
set "RECOMPONE_RALLY_2026=1"
call "%~dp0play_phase3_standard.cmd" "%~1" "%~2"
exit /b %errorlevel%

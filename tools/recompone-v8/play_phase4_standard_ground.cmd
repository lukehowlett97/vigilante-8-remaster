@echo off
setlocal
set "RECOMPONE_GROUND_HD=0"
call "%~dp0play_phase4.cmd" "%~1" "%~2"
exit /b %errorlevel%

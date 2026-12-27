@echo off
setlocal
if not defined RECOMPONE_GROUND_HD set "RECOMPONE_GROUND_HD=1"
set "RECOMPONE_RALLY_2026=1"
call "%~dp0play_phase3.cmd" "%~1" "%~2"
exit /b %errorlevel%

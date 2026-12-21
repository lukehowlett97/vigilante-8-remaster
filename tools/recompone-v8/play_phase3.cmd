@echo off
setlocal
set "RECOMPONE_DISTANCE_2026=1"
set "RECOMPONE_LIGHTS_2026=1"
call "%~dp0play_phase2.cmd" "%~1" "%~2"
exit /b %errorlevel%

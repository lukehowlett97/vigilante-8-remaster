@echo off
setlocal
set "RECOMPONE_ORIGINAL_RENDERER_ORACLE=1"
set "RECOMPONE_GRAPHICS_PRESET=Original"
set "cue=C:\Games\Vigilante 8\Vigilante 8.cue"
if not "%~1"=="" set "cue=%~1"
"%~dp0Vigilante8PC.exe" --no-loose "%cue%"
if errorlevel 1 pause

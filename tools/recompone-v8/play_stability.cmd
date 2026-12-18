@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "cue=C:\Games\Vigilante 8\Vigilante 8.cue"
if not "%~1"=="" set "cue=%~1"
if not exist "logs" mkdir "logs"
if not exist "logs\" exit /b 1
for /f %%i in ('powershell.exe -NoProfile -NonInteractive -Command "Get-Date -Format yyyyMMdd-HHmmss-fffffff"') do set "session=%%i"
if not defined session exit /b 1
set "RECOMPONE_LOG_PATH=%~dp0logs\session-%session%.log"
set "RECOMPONE_ORIGINAL_RENDERER_ORACLE=1"
set "RECOMPONE_GRAPHICS_PRESET=Original"
if /i "%~3"=="--remaster" (
    if not exist "%~dp0pack\manifest.json" (
        echo Missing remaster pack in "%~dp0pack"
        exit /b 2
    )
    set "RECOMPONE_ORIGINAL_RENDERER_ORACLE=0"
    set "RECOMPONE_GRAPHICS_PRESET=Enhanced"
    set "RECOMPONE_TEXTURE_PACK_DIR=%~dp0pack"
)
set "RECOMPONE_TRACE_REV1_POOL=1"
set "RECOMPONE_TRACE_RESULTS=1"
set "RECOMPONE_SOAK_HEARTBEAT_TICKS=300"
if /i "%~2"=="--probe" (
    "%~dp0Vigilante8PC.exe" --probe-source --probe-file SLUS_005.10 "%cue%"
    exit /b
)
echo Session log is "%RECOMPONE_LOG_PATH%"
"%~dp0Vigilante8PC.exe" --no-loose "%cue%"
set "rc=%errorlevel%"
>>"%RECOMPONE_LOG_PATH%" echo [Launcher] exit=%rc%
if not "%rc%"=="0" (
    echo Game exited with code %rc%. Log saved in "%RECOMPONE_LOG_PATH%"
    pause
)
exit /b %rc%

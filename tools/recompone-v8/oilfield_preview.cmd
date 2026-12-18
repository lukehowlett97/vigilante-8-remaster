@echo off
setlocal
cd /d "%~dp0"
set "RECOMPONE_ORIGINAL_RENDERER_ORACLE=0"
set "RECOMPONE_GRAPHICS_PRESET=Enhanced"
set "RECOMPONE_TEXTURE_PACK_DIR=%~dp0oilfield"
if /i "%~1"=="control" set "RECOMPONE_TEXTURE_PACK_DIR=%~dp0empty"
if /i not "%~1"=="control" if not exist "%RECOMPONE_TEXTURE_PACK_DIR%\manifest.json" (
  echo Oil Fields preview pack missing.
  pause
  exit /b 1
)
"%~dp0Vigilante8PC.exe" --no-loose "C:\Games\Vigilante 8\Vigilante 8.cue"
if errorlevel 1 pause

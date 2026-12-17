# Original PS1 USA Rev 1 development build

Use Python 3.12 and .NET 10 x64 on Windows. From the repository root on the same drive as the disc, run the following in PowerShell. Use a clean build directory. Keep the original data outside Git.

```powershell
$cue = 'C:\Games\Vigilante 8\Vigilante 8.cue'
python tools/recompone-v8/prepare_rev1.py $cue
if ($LASTEXITCODE) { throw 'Profile generation failed' }
Push-Location build-rev1
dotnet run --project tools/recompone-reference/RecompOne.Recompiler -c Release -- reference/generated/v8.recompone.json
if ($LASTEXITCODE) { throw 'Recompilation failed' }
dotnet build reference/generated/recompiled/Vigilante8PC.csproj -c Debug -o run
if ($LASTEXITCODE) { throw 'Build failed' }
& ./run/Vigilante8PC.exe $cue
Pop-Location
```

All derived maps, staging copies and output stay under ignored build-rev1. The source checkout and original profile are independent. The generator verifies the Rev 1 boot hash, reruns the structural audit, checks the startup extent, DLL entry pointers, patch addresses and renderer dispatch sites, and records the selected constants in reference/generated/profile.json inside that tree. GP offsets come from matched instructions. Review artifacts in reference/generated/audit. This is a CUE-only development build. Do not use the older loose manifest or the optional guest and Dreamland postprocessors.

The first Windows build accepted all 96 patch declarations and 40 SDK replacements. RecompOne reports a duplicate pre-hook at 80020358, where the upstream projectile tracing hook supersedes owner tracking. The initial run exited the startup clear loop, initialized GP and reached ResetGraph. This is partial validation only.

## Startup regression

A forward branch to a block beyond the original Ghidra extent caused the first build to fall through into an unmapped continuation at 8005400C inside the SDK print routine. The revised extent walker includes the continuation and delay slot. The next replay completed ResetGraph, read the 13-track TOC and loaded SHELL. Card state pointers come from the matched wait routine. The pinned heap reservation uses the aligned local SHELL file length.

For diagnosis only, run `python tools/recompone-v8/trace_rev1.py` after code generation and before compiling to sample generated branch labels and return addresses. Regenerating removes instrumentation from the game methods.

## Main menu

The Rev 1 callback registration loads the VBlank routine in a JAL delay slot. Including that entry allowed oilfield_physics_smoke.txt to reach the original menu, accept Arcade, select Oil Fields, choose the player and enemies, and request Terrain/OilField.exp. Verified the menu capture visually. The first level load exposed an indirect factory callback in the executable's leading name/pointer table.

## Oil Fields entry

The first pair in Rev 1's executable name/callback table identifies 80022D3C. Generating dispatch entries from this table resolved the level factory failure. The PS1 profile omits three optional Dreamland selector hooks that wrote to SHELL even without a Dreamland overlay. With the original renderer and the Oil Fields physics fixture the game reached 2,200+ physics ticks within a bounded 60-second run. Framebuffer captures at 180 and 900 ticks showed the refinery, vehicle, radar and subsequent combat.

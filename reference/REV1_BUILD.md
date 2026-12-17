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

## Windows handoff and evidence checks

From the repository root in PowerShell, run `./tools/recompone-v8/build_rev1.ps1 -Publish`. This builds the self-contained Windows x64 host and checks the boot hash through the published host. Use `build-rev1/standalone/play_rev1.cmd` to select the Original renderer and the CUE in C:\Games\Vigilante 8. An optional first argument specifies a different path to the same disc. Copy the executable and CMD together to a writable Windows folder. Keep saves, settings and disc files local. Launching the bare EXE uses the upstream Enhanced default.

To collect evidence from a bounded replay, use separate output folders for each process, select the Original renderer and use an absolute path for every environment variable that names a file. These instructions assume the build-rev1 working directory.

```powershell
$env:RECOMPONE_ORIGINAL_RENDERER_ORACLE = '1'
$env:RECOMPONE_GRAPHICS_PRESET = 'Original'
$env:RECOMPONE_DISABLE_LIVE_INPUT = '1'
$env:RECOMPONE_WINDOW_VISIBLE = '0'
$env:RECOMPONE_TRACE_VEHICLE = '1'
$env:RECOMPONE_TRACE_WEAPONS = '1'
$env:RECOMPONE_TRACE_RESULTS = '1'
$env:RECOMPONE_VALIDATE_HEAP = '1'
$env:RECOMPONE_INPUT_FILE = (Resolve-Path ../tools/recompone-v8/input-scripts/oilfield_match_smoke.txt).Path
$env:RECOMPONE_STATE_TRACE_PATH = "$PWD/match.jsonl"
$env:RECOMPONE_AUDIO_CAPTURE = "$PWD/match.wav"
python -c "import subprocess,sys; f=open('match.log','wb'); subprocess.run([r'standalone\Vigilante8PC.exe',sys.argv[1]],stdout=f,stderr=subprocess.STDOUT,timeout=300)" $cue
python ../tools/recompone-v8/check_rev1_run.py match.log match.jsonl --combat --audio match.wav
```

The game continuously runs after the fixture, so the test process stops at the time limit. A timeout alone is not a pass. Review the log for progression and any stalls. Use oilfield_physics_smoke.txt and --physics instead of --combat for the steering and braking checks. Use a fresh shell for normal play.

The 2,238-tick physics capture verified active-low inputs at ticks 240, 360 and 480, increased horizontal speed during acceleration, rotation during steering, lower speed after braking, and collision pre/post callbacks. A separate match with heap validation recorded projectile creation, registration, hit, retirement and damage to both sides. A collision with a kind-2 vehicle occurred at tick 499. During an additional passive replay the AI attacked without player input. The existing audio checker passed 96.223 seconds of stereo 44.1 kHz PCM at -9.00 dBFS RMS with zero clipped samples at that checkpoint. These are behavioral smoke checks, not comparison with console output or subjective listening tests.

One earlier match stopped advancing near tick 2557. The optional label sampler repeatedly reported PC 8001EB6C with RA 8001EF3C in the collision shape walk. The unknown-shape path branches back without advancing S1. The source of a possible bad shape pointer or tag is unconfirmed. No collision checks have been bypassed. A second run with different game RNG progressed beyond this point.

## Retail arena regression

Run the upstream test in build-rev1 with the Original renderer variables above and a fresh environment for the suite (no custom input or trace paths).

```powershell
python ../tools/recompone-v8/run_reference_soak.py --exe standalone/Vigilante8PC.exe --cue $cue --maps oil_fields,ski_resort,canyonlands,casino_city,valley_farms,hoover_dam,ghost_town,aircraft_graveyard --seconds 14 --continue-on-failure --output retail-soak
```

The upstream all preset includes the N64 Dreamland arena, which timed out as expected on the retail selector. The explicit list avoids it. Six retail maps passed initially. Valley Farms and Hoover Dam failed before their first tick with missing dispatch entries at linked 801000E8 and 80100190. Both were direct local JALs to frame prologues hidden within an inferred DLL entry span. The generator now scans terrain calls for these targets. Both failed arenas passed the 14-second retest. These checks cover eight selectable arenas across builds, excluding the two locked bonus arenas.

## Results and menu return

The upstream oilfield_match_smoke.txt drives and fires, then sends Circle at result poll 320. This replays the match. In the heap-validated run a defeat at tick 4261 was followed by a second OILFIELD load. To verify quitting, select oilfield_rev1_return.txt instead, set RECOMPONE_DISPLAY_PROBE_INTERVAL=120 and use check_rev1_run.py with --return-to-menu. This fixture leaves the player idle and allows the original opponents to defeat the player. It sends Cross at result poll 320. No game state is written by the fixture.

The published host reached defeat at tick 4372 and emitted both stock teardown markers. A diagnostic repeat reached defeat at tick 4335. The Cross input led to resident SHELL reuse, the menu sound bank at LBA 1472, title music at LBA 109500 and changing 640x480 frames. The last framebuffer was visually verified as the original 1 PLAYER / 2 PLAYER / OPTIONS menu. This route does not visit PRESS START again, so a second press_start stage is not a valid completion condition. The instrumentation leaves the game running until the external timeout. Victory, manual controls and the bonus arenas remain unverified.

## Collision data and active match regression

Oil Fields publishes linked box addresses 80100064 and 801000A8 in object field +5C. Casino City does the same with 80100094. The main collision walker accesses the heap object outside the arena memory wrapper. At those linked addresses the resident SHELL can supply unrelated text. The generator checks both DLL relocation entries, the address construction and store, the box tag and the terminator. Three inline hooks resolve the pointer before the original store. No contact or damage response is skipped. The optional trace_rev1.py diagnostic also traps unexpected shape tags. It is absent from the published build.

For an active match that exits after defeat, use the evidence settings above in a fresh process, with these changes before starting the host. The replay uses the same inputs as the upstream combat test until the result screen.

```powershell
(Get-Content $env:RECOMPONE_INPUT_FILE).Replace('320+2=CIRCLE','320+2=CROSS') | Set-Content -Encoding ascii combat.txt
$env:RECOMPONE_INPUT_FILE = (Resolve-Path combat.txt).Path
$env:RECOMPONE_DISPLAY_PROBE_INTERVAL = '90'
$env:RECOMPONE_TRACE_MENU_TEXT = '1'
$env:RECOMPONE_TRACE_LEVEL_LOAD = '1'
Remove-Item Env:RECOMPONE_VALIDATE_HEAP,Env:RECOMPONE_AUDIO_CAPTURE -ErrorAction SilentlyContinue
```

Check the output with `python ../tools/recompone-v8/check_rev1_run.py match.log match.jsonl --combat --return-to-menu`. The updated standalone passed both checks in a 145-second run with 5,629 distinct physics ticks, weapon hits, damage on both sides, defeat, Cross and changing menu frames.

Earlier extended runs stalled in the shape walker. A separate diagnostic run also reached an invalid callback 27808080 around tick 863 after an Oil Fields object was retired and queued again. The pointer change addresses a specific relocation error. Different game RNG across runs prevents attributing either earlier failure conclusively to this error. Keep the invalid callback open for further lifetime tracing and repeat long sessions before claiming stability. There is no fallback that silently ignores the callback.

Both affected arenas passed the updated standalone regression at 1,080 ticks each with the 18-second setting. The deployed executable matched the tested SHA-256 695C3F9F71FD8CA815A89ABCC6E681D651EB8DFBD4B0C62DCBE8F03C9BF3175C and passed the local disc probe.

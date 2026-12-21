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

## Frozen baseline and recovery

The local annotated tag `original-usa-rev1-playable-1` points at 9949b9f. It predates the following candidate changes. A separate directory named after the tag beside this checkout holds the original EXE, launcher, SHA256SUMS and a self-contained Git bundle. The archive omits settings, cards and discs. Keep this directory private and outside source control.

From the backup directory run `sha256sum -c SHA256SUMS` under WSL. For binary recovery copy only the EXE and CMD into a new writable Windows directory and run the CMD. Use the original CUE. For independent source recovery run the following from the backup directory.

```sh
git clone -b original-usa-rev1-playable-1 source.bundle ../restored-rev1
git -C ../restored-rev1 rev-parse --short HEAD
```

## Regression after the tag

The original passcode test failed at the Game Status screen. A local JAL at SHELL 801075EC calls 80107330 immediately after a return and delay slot. Profile generation now detects this boundary from a stack frame and saved RA. The next run reached the original keyboard, both passcodes, the selector and gameplay.

In Oil Fields co-op the tagged build lost dispatch to 80039E18 after tick 720. The original LUI/ADDIU at 8003A1EC builds this address and the branch delay slot at 8003A204 stores it as the callback at object offset 64 hex. It is a short leaf routine. The generator checks the store, surrounding instructions and return boundaries. With this change, separate 100-second co-op and versus runs reached heartbeat 5940, match modes 4 and 3, changing second-player positions and distinct split-screen halves. Both ran before the particle fix below. Reproduce with the original renderer settings and the following from build-rev1 in a clean shell.

```powershell
foreach ($mode in 'coop','versus') {
    python ../tools/recompone-v8/run_reference_soak.py --exe standalone/Vigilante8PC.exe --cue $cue --maps oil_fields --mode $mode --seconds 100 --output "check-$mode"
}
```

The original 300-second Arcade budget ended early by design after natural defeat, dismissal and successful match relaunch at 141.82 gameplay seconds. The last heartbeat was 8280. This is local multiplayer evidence only. SDL reported zero connected controllers. Replay oilfield_rev1_gamepad.txt with the Classic bindings and --physics to exercise the host PHYS mapping. Start, D-pad, A, stick right and X produced the expected PS1 inputs, acceleration, rotation, braking and collision callbacks in both Original and Enhanced. Physical dead zones, disconnects, vibration and latency remain untested.

## Oil Fields particle lifetime

The passcode run reproduced the stale callback with a different invalid value (8) at scheduling tick 1612. Both faults showed the same history. Callback 801002B0 retired via 80100408, freed via 80020588, then the parent scheduled its stale +74 pointer via 80100640. The emitter retires when the child chain empties. The parent can still hold it.

The particle initializer at 80041418 receives a pointer to the list head. It stores that pointer at +78 on each of 128 particles. The return callback at 800415D0 reads it from main memory. RelocatedMemory translates addresses on access but leaves stored pointer values unchanged. This allowed recycled particles to go to the synthetic address instead of the arena pool. Generation now checks the DLL relocation entries, list head, allocation arguments and original JAL before resolving A0 at setup. Set RECOMPONE_TRACE_REV1_POOL=1 for the address pair. In one run 80101148 resolved to 800A73A0. The original allocation, update, damage, scheduling and retirement routines remain in place.

The same dual_cheat_victory_smoke.txt fixture with heap validation then produced over 19,000 ticks in a bounded 360-second diagnostic run. No fatal event was logged. This run did not reach a result. Different RNG and asynchronous loading limit causal conclusions. A genuine pool exhaustion case remains possible. Do not skip invalid callbacks. Preserve the complete history on recurrence. The separate autopilot test without passcodes ended in defeat at tick 3320.

## Replaying post-tag stability runs

Use the candidate EXE with the files from its own publish folder. From the repository root in Windows PowerShell run the following. Each output path must be new. replay_rev1.py stages the binary and dependencies without memory cards, runs hidden and writes its input file, game.log, states.jsonl and captures. Exit code 2 is the external time limit. The script stops at menu music after a result if reached first. Review the actual result and player status separately.

~~~powershell
$exe = 'build-rev1/standalone/Vigilante8PC.exe'
$cue = 'C:\Games\Vigilante 8\Vigilante 8.cue'
$run = 'tools/recompone-v8/replay_rev1.py'
python $run $exe $cue build-stock stock --seconds 220
python $run $exe $cue build-versus versus --fast --seed 1998 --seconds 325
python $run $exe $cue build-passcodes passcodes --fast --seed 1998 --seconds 500
~~~

Stock and versus use the existing V8 victory autopilot to steer and fire through the controls. Versus holds the second controller idle. The passcodes fixture enters I_WILL_NOT_DIE and DEADLY_MISSILE through the original menu, then hands control to the same autopilot. This case exercises game events under altered damage rules and cannot certify ordinary difficulty. The fast option removes presentation throttling. It is inappropriate for audio quality or elapsed gameplay timing measurements.

For the post-tag model and renderer checks see [Asset inventory](REV1_ASSETS.md) and [Oil Fields graphics](REV1_GRAPHICS.md). The candidate EXE and the experimental preview remain outside the frozen installation.

### Verified outcomes

The accelerated seed-1998 passcode run ended at the 500-second bound with 68,469 complete consecutive physics records, equivalent to about 19 minutes at 60 ticks per second. No fatal, heap-corruption or unmapped-call diagnostic appeared. This is useful stress evidence for the pool relocation. AI repairs prolonged combat and the run did not reach an Arcade victory. The previous normal-speed passcode fixture recorded 19,187 complete ticks.

The longer seed-1998 Versus run reached a player-one win at tick 21,362 with normal damage and an idle second player. The first player had 675 health and the second had zero. The original VICTORY.XA stream started, the captured results read PLAYER 1 WINS! and Cross returned to the moving 640×480 player-count menu. Both the result and menu captures were visually checked. The log contained 21,683 complete consecutive states. Verify a new run with the following command.

~~~powershell
python tools/recompone-v8/check_rev1_run.py build-versus/game.log build-versus/states.jsonl --versus-win --return-to-menu
~~~

This confirms the local Versus path only. It does not establish a single-player Arcade or Quest win. The dated observations above span multiple candidate builds. Recheck all arenas on a single build before promoting another baseline.

## Stability launcher for interactive testing

Keep the tagged PC installation intact. Copy play_stability.cmd next to a separately published Rev 1 game with the Oil Fields pool relocation (7d92625 or later). Use a clean folder with its own cards and settings. The locally tested multi-file build came from victory3, with Vigilante8PC.dll SHA-256 f05c48d7f370b39503d9b0e0c7b442d91e0aa3166feb55ba16bffb4b7436f050. Its Oil Fields pool trace showed 80101148 resolving to 800A73A0. This build retains the original graphics preset.

Run play_stability.cmd with an optional CUE path. Each gameplay launch selects a new logs/session-*.log via RECOMPONE_LOG_PATH and records periodic gameplay ticks, pool setup, result traces and process exit status. The launcher leaves live input and the game's RNG alone. A forced termination can omit the exit marker. To check only the source, pass the CUE path and --probe as the second argument. Probe mode exits before gameplay logging starts.

The Dec 18 Oil Fields Arcade crash has no surviving stack trace. The baseline replaces v8_latest.log at launch. A subsequent Aircraft Graveyard session showed malformed ordering-table packets. Track that separately. Neither finding establishes the cause of the prior crash.

### Quest briefing input

The location confirmation leads to a static briefing. The retail loop calls
800126f0 without DrawSync. Rev 1 staging verifies the JAL, Cross mask and
back edge and maps the return PC to distinguish this loop from SHELL calls.
Present once per iteration to service host input. The retail branch still
requires Cross. Run input-scripts/quest_rev1_smoke.txt and require
quest_continue, a delayed Cross at stage poll 90, gameplay with mode 0
and moving coordinates, then pause_quit. Inspect the briefing capture.
The Enhanced Chassey Blue test on Ski Resort reached these stages and
completed at poll 2020. This test does not exercise ending movies.

### Rev 1 widescreen terrain regression

The Ski Resort crash reproduced after tick 2280. A memory watch showed
8002623c writing a G3 tag (060A2A20) to physical A2FD0, the first word
after the second G3 bank. The later bad address came from a corrupted
marker count. In single-view Enhanced widescreen, start the three ground
LODs at the first bank initialized by 800251fc. The two display lists remain live across
ground builds. Save each list's G3 links, payloads and precise GTE vertices
before the other bank reuses them. Restore the offset for the original usage
calculation. Split screen retains the native ground width. The cursor
check runs after each LOD and cannot prevent an arbitrary oversized write
within that LOD. Recheck capacity if widening beyond the tested 16:9.

Use isolated run directories with RECOMPONE_INPUT_FILE pointing to the
fixture, RECOMPONE_SOAK_HEARTBEAT_TICKS=120, RECOMPONE_UNTHROTTLED=1,
RECOMPONE_DISABLE_LIVE_INPUT=1 and RECOMPONE_VALIDATE_HEAP=1. Capture
stdout and stderr together. Set RECOMPONE_SCRIPT_EXIT_AFTER_POLLS=2020
for quest_rev1_smoke.txt. For Slick Clyde insert 5+2=RIGHT immediately
under [choose_player]. For Arcade use the run_reference_soak.py Ski Resort
fixture for Slick Clyde with --seconds 14, target character and location
set accordingly, Enhanced at 16:9, RECOMPONE_DETERMINISTIC_GAME_RNG_SEED=1998
and RECOMPONE_SCRIPT_EXIT_AFTER_POLLS=4700. Routes can vary. Run

    python tools/recompone-v8/check_rev1_transitions.py --quest blue.log clyde.log --ski ski1.log ski2.log ski3.log

Three Arcade runs reached sample 3960 and exited normally. Two logged
first crossings at 1165 and 1203 packets against a previous limit of
1152. Enhanced Quest passed with both drivers and Original with Blue.

### Intermittent terrain loss in Rev 1 widescreen

On Ski Resort the native ground builder produced a complete 4096-bucket
list, still intact after scenery and sky. The next wide ground pass reused
the G3 addresses before the list was read. At tick 159, a link from 6E444
through 93FA0 crossed to 68A4C in the other table. Only 2691 buckets and
87 G3 faces reached the renderer. The same failure occurred without the
triangle seam repair. The corrected trace at tick 159 contained 4096
buckets and 626 G3 faces.

GroundPackets associates the two sets of ground words and GTE projections
with their respective OT heads. The initial queued native bank also needs
protection. DetailRenderer retains matching vehicle and prop poses, contacts,
lights and camera axes until submission. Ordinary guest reads and writes
still see the original memory. The OT walk validates the reverse bucket
chain for these queued lists and records a temporary redirect on repeated
or invalid links. The count and draw passes use the same redirect.

Use RECOMPONE_TRACE_TERRAIN_TABLES=1 in the single-player Arcade fixtures.
Run python tools/recompone-v8/check_ground_tables.py --minimum 4000 ski.log
for the 4700-poll Ski Resort test. Inspect TerrainRecovery messages separately.
The checker verifies ordering and counts. A recovered list can have 4096
buckets and still lack a packet. Frame timing during unthrottled runs
with captures does not establish normal play performance.

The Arcade checker rejects recovered chains too. Quest adds zero-word
markers outside the table and can report more than 4096 empty tags. The
expected link advances only at a real bucket. Use check_rev1_transitions
for the briefing, driving and pause/quit path instead of applying the
Arcade count to Quest. ClydeContract exercises independent bank retirement,
same-XY projection changes, repeated links, markers and scene reset.

The installed frame-check/index.html compares eight consecutive Windows
frames per scene from Ski Resort, starting at 945 and 1295. The older
runtime had the triangle gap fix enabled. The revised runtime keeps the
hillside and cabins visible. The two runs use the same scripted inputs,
but the simulation can diverge, especially after collisions.

The installed DLL passed 4041 consecutive Ski Resort and 2063 Oil Fields
Arcade tables with no recoveries or malformed packets. Ski Resort used
1170 G3 packets at its first crossing. The Slick Clyde Quest script passed
the delayed Cross and pause/quit checks. The cycle safeguard passed a
synthetic self-link test. A late loop observed in an intermediate build
did not recur on the final drives, so its initiating write is unresolved.
One post-startup Ski Resort frame took 122 ms. Longer runs and split
screen remain unverified. For unattended tests use RECOMPONE_MUTE=1,
SDL_AUDIODRIVER=dummy and RECOMPONE_WINDOW_VISIBLE=0 in the test process.

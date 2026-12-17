# Original Vigilante 8 Windows baseline

17 December 2026 · [upstream 282e998](https://github.com/GTTeancum/Vigilante-8-recomp/tree/282e998b88f859a75645630d0fe3a8dd5cb2cfba) · **Blocked before the menu**

Upstream announced end of support at this commit. Pin it for reproducible comparisons. Use the original PS1 reference project under tools/recompone-v8. The root release is a separate Second Offense host that imports V8 music and engine sounds. Its two-disc requirement does not apply here. The native C and Xbox work under src and platform is a separate implementation.

## Disc decision

The supplied CUE at `C:\Games\Vigilante 8\Vigilante 8.cue` references one MODE2/2352 track and twelve audio tracks. SYSTEM.CNF boots SLUS_005.10. The executable header says North America. Both hashes match the USA Rev 1 record in [OriginalV8EngineDonor.cs](../tools/recompone-reference/RecompOne.Runtime/Cdrom/OriginalV8EngineDonor.cs). This identifies the executable and audio bank without certifying every sector.

| Item | Local result |
|---|---|
| Track 01 SHA-256 | f39b7ba3cb3bbdc4c19ba121a9af8af425cfd4e1706fbe6ff0af850ea96bfe49 |
| SLUS_005.10 SHA-256 | 48feba840d7e16e134bd0a12d6d50a29c7febc29023e2a02840c3a583b190e60 |
| HUD/ARMS.EXP SHA-256 | fc6636a88a6eae4f8ab9c28a2acf61dd606f73f528a694fd7e081a8887e0b641 |
| Boot size at LBA 24 | 358,400 bytes versus 354,304 in V8LooseManifest.json |
| Layout | 77 of 81 file records differ. All 13 track records differ. Track 1 ends at 109354 versus 109355 exclusive. |
| Main executable | 0 of 1,962 distinct mapped direct calls match at their recorded addresses |

**Target the earlier US SLUS_005.10 pressing, likely Rev 0.** Its exact identity and playability still need confirmation against a matching dump. The current lane requires a compatible code layout. Neither a USA filename nor the serial proves compatibility. No European disc was present to test. There is no PAL map in the original preparation path. Renaming a PAL executable or regenerating loose metadata cannot relocate compiled calls, globals, or hooks. A separate revision profile could support Rev 1 or PAL.

## What ran

An isolated Windows copy of tracked sources was built under `%TEMP%\V8Baseline282e998` with an official SHA-512-verified local SDK. Logs are build.log, generate.log, publish.log and launch.log. The game folder was read only. The temporary probe executable is unsuitable for play.

1. PS1-only preparation produced 2,419 main and 511 overlay function records. Release tool build completed with 20 warnings. Generation read all 12 DLLs, including ten arenas.
2. The vehicle patch reported zero new function hooks. The location script failed to find its loading-card site after writing the selector change. **Discard that generated tree before any baseline build.** Publishing continued solely to diagnose startup. Release produced a self-contained win-x64 EXE with unreachable-code and trimming warnings.
3. The published source probe independently confirmed the boot size and hash. A hidden 45-second run used oilfield_stage_smoke.txt with live input disabled. OpenGL 4.5 on Radeon RX 6600 XT and SDL stereo initialized. The last event loaded main. The timeout stopped the process. No menu, gameplay, or audible mix was verified.
4. Generated Entry.cs dispatches to 0x80011768. The memory-clear loop at 0x80011780 branches back with an unchanged pointer. The disc increments it in the delay slot at 0x8001178C. The checked-in inventory starts a separate function there, splitting the loop. This explains the stall before any arena selection. A local loop fix would leave extensive address mismatches. The vehicle stats tool independently records a moved table at 0x8005FBC0 versus 0x8005EA60.
5. The upstream ISO reader extracted TERRAIN/OILFIELD.EXP locally. tools/exp_dump.py recognized a 553,682-byte TERR container including XLSC, HEAD and nested XOBF chunks. Full loose deployment was deferred because the embedded layout differs.

## Build requirements and repeatable checks

Use a fresh Windows checkout or an isolated source export on the same drive as the CUE for relative paths. Git, Python 3.12 (tested, standard library), .NET 10 x64 SDK (tested 10.0.405), NuGet access or a populated cache, and the complete mixed-mode disc are sufficient for this build. The Windows host requests OpenGL 4.5 core and uses bundled GLFW and SDL2. A self-contained publish includes .NET. FFmpeg with libvorbis is needed for loose music conversion. Ghidra is relevant when redoing analysis. No Visual Studio C++ toolchain, CMake, second disc, N64 files or submodule initialization was needed.

Direct NuGet references are LibObjectFile 2.1.1, RabbitizerSharp 0.1.0, NVorbis 0.10.5, OggVorbisEncoder 1.2.2, Silk.NET and Silk.NET.OpenGL.Extensions.ImGui 2.22.0, and Silk.NET.SDL 2.23.0. See [resolved inventory](WINDOWS_PACKAGES.txt) for transitive packages. Release also restores .NET runtime, apphost and trimming packs.

Run from the repository root in PowerShell with the SDK on PATH. The first check intentionally stops on the supplied revision. It compares track boundaries, ISO records and direct JAL encodings from the existing disassembly. It cannot certify overlay behavior.

```powershell
$cue = 'C:\Games\Vigilante 8\Vigilante 8.cue'
$tools = 'tools/recompone-v8'
$rc = 'tools/recompone-reference/RecompOne.Recompiler'
$gen = 'reference/generated'
python "$tools/check_reference_disc.py" $cue
if ($LASTEXITCODE) { throw 'Disc mismatch' }
python "$tools/prepare_reference.py" --skip-dreamland --cue $cue
if ($LASTEXITCODE) { throw 'Preparation failed' }
dotnet build $rc -c Release
if ($LASTEXITCODE) { throw 'Tool build failed' }
dotnet run --project $rc -c Release --no-build -- "$gen/v8.recompone.json"
if ($LASTEXITCODE) { throw 'Generation failed' }
python "$tools/apply_vehicle_engine_patches.py"
if ($LASTEXITCODE) { throw 'Vehicle patch failed' }
python "$tools/apply_native_location_patches.py"
if ($LASTEXITCODE) { throw 'Location patch failed. Regenerate before retrying.' }
dotnet publish "$gen/recompiled/Vigilante8PC.csproj" -c Release -o artifacts/v8
if ($LASTEXITCODE) { throw 'Publish failed' }
& ./artifacts/v8/Vigilante8PC.exe --probe-source --probe-file SLUS_005.10 $cue
if ($LASTEXITCODE) { throw 'Source probe failed' }
& ./artifacts/v8/Vigilante8PC.exe --no-loose $cue
```

These follow the upstream patch sequence. The location script adds an eleventh slot even though --skip-dreamland omits the N64 overlay. Audit that combination and isolate extension patches before declaring retail parity. Keep candidate builds in separate folders to avoid persisted settings, memory cards and mods.

## Runtime architecture and asset boundaries

- **Generation.** prepare_reference.py converts checked-in Ghidra analysis and overlay_paths.json into function maps, callback extents and address-specific patches. It copies the host template. RecompOne reads the CUE and writes C# dispatch tables and methods for main, SHELL, LOAD and ten terrain overlays. Overlays share base 0x80100000. Active dispatch selects the correct code for each load.
- **Execution.** Program.cs resolves sources, settings and optional packages. Entry initializes PS memory, registers dispatch tables and enters the boot PC. CpuContext, PSMemory, BIOS, GTE, DMA, CD, MDEC and SPU services support the original code. V8Compat and generated pre/post/replacement calls bridge known runtime differences. Audit these hooks for behavior changes.
- **Media.** CueFs supports direct CUE, partial exact-path overrides with --overrides, or independent --loose trees identified by SYSTEM.CNF. Use --no-loose for disc control runs. For a matching disc run prepare_loose_media.py with --cue, --manifest reference/generated/local.json and --loose-root "PS1 game". Compare against embedded V8LooseManifest.json before use. The external JSON is for comparison, the runtime embeds its own layout at build time. Normal files use 2048-byte payloads, STR/XA retain 2336-byte sectors, and twelve named stereo 44.1 kHz Ogg tracks replace Red Book audio. Keep RAW placeholders. Probe both modes.
- **Replacement.** Relaunch with a separate copy of the exact retail path, such as COMMON.EXP, HUD/ARMS.EXP, SHELL/VEHICLES.EXP or TERRAIN/OILFIELD.EXP. Preserve internal chunk sizes, offsets and palette relations when repacking. Loose edits to executable data do not regenerate translated instructions. See [loose files](LOOSE_FILES.md).
- **Presentation.** GpuCommands and GpuRaster handle PS1 packets and software drawing. GpuHle forwards packets to EnhancedGlBackend with scaled VRAM and a separate presentation pass. HostWindow initializes this backend and falls back on shader failure. The tested host defaulted to Enhanced with widescreen and 2x MSAA. No visual settings or assets were changed. For future controlled comparisons the source gates the Original preset behind RECOMPONE_ORIGINAL_RENDERER_ORACLE=1 and RECOMPONE_GRAPHICS_PRESET=Original.
- **Extensions.** TextureReplacementAtlas supports manifest-driven loose DDS packs keyed by decoded texels, palette effects, dimensions and transparency. VramImageReplacements matches whole uploads by content and destination. Native vehicle and arena registries expose guest selectors. These paths were inspected only. Contrary to older reference documentation, ModCompiler returns null and HookManager ignores detours in this checkout, including development builds. Use existing data paths or reviewed generation-time hooks.

## Roadmap and acceptance criteria

1. **Resolve revision.** Screen a matching earlier dump, or build a separate Rev 1 profile using the supplied data. Recover function boundaries, branch delay slots, overlay relocations, callbacks, SDK hooks and global addresses. Validate the boot loop and all patch sites before publishing. Keep the existing profile intact.
2. **Prove playability.** Start clean from CUE. Require intro, menu, arena load, working movement, weapons, AI, pause, result and return. Exercise oilfield_stage_smoke, oilfield_physics_smoke, oilfield_weapon_smoke and oilfield_match_smoke. Save local RECOMPONE_STATE_TRACE_PATH traces and compare repeated runs with compare_state_traces.py. Check audio, controllers and saves manually.
3. **Freeze the baseline.** Run run_reference_soak.py across ten retail arenas, test multiplayer, verify loose versus direct loads, and record version, settings, hashes and first divergent tick. Compare against original hardware or emulator observations where available. Prior upstream sign-off cannot certify this build.
4. **Only after sign-off**, test reversible presentation changes individually against the frozen traces and native captures. Require unchanged game state, input timing and collision outcomes. Keep stock fallback.
5. **Later extensions.** Isolate optional packages, version their manifests, and regression-test vanilla saves and stock matches with all extensions disabled.

Keep images, extraction, generated C#, binaries, logs, traces and captures local under ignored reference/generated, reference/traces, artifacts or PS1 game, or outside Git. Never force-add these directories. Review git status and staged paths before commits.

# Oil Fields presentation feasibility

## What to try

The frozen playable installation still uses the Original renderer. The Windows lab at `C:\Games\Vigilante 8 Rev 1 Lab` has separate settings and cards. Choose one launcher, enter single-player Arcade, move right once from Chassey Blue to Slick Clyde, and select Oil Fields. The selector text trace confirmed Slick Clyde and the 1970 Clydesdale.

| Launcher | Purpose |
|---|---|
| oilfield_control.cmd | Enhanced preset with an empty pack path |
| oilfield_preview.cmd | Same preset plus Oil Fields ground, roads and Clyde texture regions |

The two PNGs named screenControl and screenTest show the presentation at gameplay poll 300. Both have a visible discontinuity at the right edge. A vertical break in the sky occurs around column 1748 of 1858. Geometry also ends unevenly at the right. Inspect the backdrop wrap and terrain coverage independently before extending widescreen further. No new artwork, vehicle models, collision geometry or game logic was installed by the pack. It is a reuse experiment with the existing Classic assets. It does not claim final art quality.

## Reproduce the isolated pack

Use a fresh directory with a copy of the [candidate build](REV1_BUILD.md). The tests used a self-contained Release publish with trimming and single-file packaging disabled. Use these commands after profile generation and recompilation in the build guide. Keep source data and all generated files local.

~~~powershell
$cue = 'C:\Games\Vigilante 8\Vigilante 8.cue'
$classic = 'C:\Games\Vigilante8Classic\mods\enhanced_textures_2x'
$lab = 'build-rev1/lab'
dotnet publish build-rev1/reference/generated/recompiled/Vigilante8PC.csproj -c Release -o $lab -p:PublishTrimmed=false -p:PublishSingleFile=false
python tools/recompone-v8/inspect_oilfield_pack.py $cue $classic "$lab/oilfield" --tiles --clyde
Copy-Item tools/recompone-v8/oilfield_*.cmd $lab
~~~

The script reads the original CUE plus the locally installed Classic format-3 manifest and DDS files. No sequel executable or code runs. It refuses an existing output directory. Omit --clyde to isolate terrain. Omit both switches for the diagnostic atlas and road-only pack. The launcher sets RECOMPONE_TEXTURE_PACK_DIR for one process. The game still reads the supplied original CUE with --no-loose. Close the preview and launch the control to remove all replacements. Keep the original launcher for the unenhanced baseline. Avoid enabling the entire sequel mod collection.

## Texture and rendering pipeline

1. The CUE reader supplies the original sectors. EXP banks, standalone model banks and TIMs are decoded by the game and uploaded to PS1 VRAM. The separate Python [asset inventory](REV1_ASSETS.md) uses the existing CUE reader, IFF walker, original V8 model parser and shared color decoders. RGB and the STP plane can be reassembled without disc edits. Direct native slot edits constrain palette and dimensions. Use a texture pack for high-resolution images.
2. The GTE projects vertices. Ordering tables and GPU commands describe triangles, sprites, quads, palette, texture window and blending. GpuRaster handles software drawing. GpuHle associates packets with geometry and materials. EnhancedGlBackend batches primitives and tracks scaled VRAM, framebuffer dependencies, mask behavior and readbacks. The shader sources in Gpu/Enhanced/GlShaders.cs use GLSL 330 core. Separate fullscreen presentation and 24-bit paths coexist with primitive vertex and fragment programs. HostWindow and PresentationRenderer compose the display. A raw PS1 framebuffer capture can miss Enhanced effects. Use presentation captures.
3. TextureReplacementAtlas accepts format 2 or 3 manifests. It searches the explicit pack directory, an enabled mods/enhanced_textures_2x pack or the loose textures/2x fallback. It packs DDS images with gutters and resolves source regions by dimensions and FNV-1a over expanded RGB plus STP. Runtime placement in VRAM can change. A full allocation match does not guarantee a polygon crop match. Particle, additive, subtractive, reflection and some UI draws take separate paths. File fonts and HUD overlays also use different provenance. RECOMPONE_TEXTURE_DUMP_DIR records decoded runtime regions. Do not put dumps into Git.
4. The existing Enhanced preset requests 3× internal rendering, 2× MSAA, FXAA, 4× anisotropy, smoothing, mipmaps, perspective-correct textures and colors, geometry correction, precise culling, enhanced depth, true color and no PS1 dithering. It requests widescreen, HUD anchoring, fog, softer shadows, particles and vector UI. Actual coverage depends on primitive classification and companion assets. The logs showed original font fallback without HD sidecars. Tested presentation used 3072×1536 scaled VRAM and a 1284×720 gameplay source displayed at 1858×1045. The nominal 640×480 menu stayed 4:3. Settings live in Config/ViewConfig.cs and Host/Window/Settings/Sections/DisplaySettingsSection.cs.
5. Widescreen changes the horizontal projection and temporarily widens object and terrain frusta. The native width went from 320 to 427 at 16:9. Preserve BSP traversal and ordering. Stock mesh detail remains the V8 preset. ExtendedDrawDistance is reported in the UI but its range logic is in V82Compat. No verified original V8 increase in far distance follows from that setting. Missing distant submissions cannot be recovered by changing a shader far plane. Check model bounds, terrain chunk residency, fog, background repeat and split-screen viewport edges separately. Do not replay every BSP leaf or widen gameplay activation ranges.

## What actually matched

The original Oil Fields archive has 89 XOBF slots, a 432×192 ground atlas, a 256×92 backdrop, two 64×32 roads and four 320×112 loading pictures. The sequel's LEVELS/V8/OILFIELD.EXP port shares 56 decoded records including ground, both roads and backdrop. Its separate LEVELS/OILFIELD.EXP is a different arena. The local Classic v1.1 pack includes a 1728×768 DDS for the port and two 256×128 roads.

- Raw ground index hashes differed (30e22882b027229e versus 5aa54721ea4451a6) and 251 palette positions differed. All 82,944 resolved 16-bit colors matched including STP. The tool checks every pixel before writing original indices, palette, origin and hash to the local manifest.
- The first probe loaded all three DDS files. Both routes resolved (95db4a6299b1f609 and af80f10645f9295e), but the specialized terrain lookup reported 0/42. That code is gated by the TerrainRoute material. Its misses were rectangular road-like windows. The general dump independently contained 32 of 36 exact 48×48 base-color cells. The native atlas matcher also supports 24×24 quadrants and palette transforms. Coverage in the original game needs further packet tracing.
- The --tiles option adds 36 normal region entries pointing at 192×192 cells in the same 4× DDS. The renderer reported 95 hits among 11,346 overall lookups versus only the two route hits in the initial probe. The specialist counter stayed zero. Hits include repeat lookups. This is partial ground coverage. Unmatched distance palettes stay native, so inspect near/far transitions and seams.
- The Classic pack contains converted original vehicles in addition to sequel material. All 30 gameplay and six selector slot keys for Clyde were present. The tool reconstructs polygon UV bounds from original V8 packets and emits only 4× regions from matching backings. It excludes hashes seen in other COMMON and selector banks. This produced 160 dedicated vehicle keys. Content hashes are global, so audit for reuse by other archives. The combined pack contained 30 DDS files and 198 regions. The 893-tick drive logged 56 distinct vehicle hits and 151 total hits out of 7,275 lookups. Neither count measures percent of the vehicle surface. Windows, reflections, shared wheels and damage variants warrant separate review.

## Replays and causal limits

Use fresh output folders. Each run copies only runtime binaries and .NET metadata from the chosen build, leaves user settings and cards alone and clears inherited RecompOne environment overrides. The input, JSONL states, captures and log stay local. The tests used seed 1998. The following commands are for Windows from the repository root after staging the lab above.

~~~powershell
$exe = "$lab/Vigilante8PC.exe"
$run = 'tools/recompone-v8/replay_rev1.py'
python $run $exe $cue build-clyde-control clyde --seed 1998
python $run $exe $cue build-clyde-pack clyde --seed 1998 --pack "$lab/oilfield"
python tools/recompone-v8/compare_state_traces.py build-clyde-control/states.jsonl build-clyde-pack/states.jsonl
~~~

Use --polls 1000 to reproduce the short capture budget. The tiles mode uses the default driver and 1,850 polls. To isolate the ground, create the pack with only --tiles. Renderers, control inputs and test durations should match within each pair. The captures in the lab were taken before packaging these diagnostics into replay_rev1.py. Timings may differ with capture overhead.

| Pair | Ticks each | First RNG difference | First P1 difference |
|---|---:|---:|---:|
| Two Enhanced controls without replacements | 1,371 | 482 | 768 |
| Enhanced control vs ground and roads | 1,371 | 513 | 771 |
| Enhanced control vs combined Clyde and ground | 893 | 622 | 891 |
| Combined comparison with presentation capture | 513 | 269 | None in sample |

The inputs and modes matched throughout. The final pair had identical recorded player fields through tick 513. All four full comparisons diverged. Matching a seed is insufficient to guarantee deterministic replay. Control divergence establishes a confounder, and cannot exonerate or implicate a texture change. Before promotion, trace the first extra RNG call with its caller, VBlank counter, CD completion and input poll. Repeat a control twice and demand matching states before interpreting a pack difference. A successful host exit only means the scripted poll budget finished. Vehicle hits and terrain hits are separate from gameplay equivalence.

## Reversible next steps

1. **Coverage and edge quality.** Capture the same camera and vehicle state at 4:3 and 16:9. Compare the XBGM repeat interval separately from the terrain side planes. Record material kind, packet owner, CLUT and native index hash for missed 48×48 ground cells. Prefer a positively identified terrain packet path through the existing palette-aware resolver. Reject arbitrary square texture matches. Verify seams and fog over a full circuit, vehicle destruction, night lighting and split-screen. Keep an original color fallback per draw.
2. **Vehicle and props.** Review Clyde at rest, steering, airborne and damaged, including the selector. Keep authentic decals, windows, reflective polygons and damage transitions. Audit the existing 4× regions against the source, then author replacements only where needed. Preserve atlas gutters, UV endpoints, STP and original mip boundaries. Add tank and rig textures by explicit source match. Do not replace shared wheels globally. Check per-object ownership before any higher-detail display mesh experiment.
3. **Lighting.** Existing COLS and SUNA data, vertex colors and distance CLUTs carry lighting. Other maps contain LGHT records with per-object attenuation. Oil Fields has no equivalent set of placed LGHT records in this scan. Start with a reversible per-draw tint or emissive mask for identified refinery lights. Dynamic headlights and explosions need reliable positions and normals. Use already captured transforms and read-only events. If material or depth is ambiguous, leave the draw alone. A general physical lighting model would require architectural work beyond this prototype.
4. **Shadows and particles.** The Enhanced shader softens edges of classified shadow quads using barycentric derivatives. It already treats contours and particle blends separately. Test vehicle contact shadow softness before considering a depth pass. A real shadow map requires coherent world-space casters, terrain receivers and transparent exclusions. For dust and smoke, use render-only sprites driven by copied spawn and velocity samples, a separate visual RNG and a capped budget per viewport. Keep PS1 particle pool, hitboxes, AI visibility, audio and damage authoritative. Never let an effect allocate a gameplay object.
5. **Frame rate.** Host/FrameClock.cs targets 60 Hz. Runtime.PresentFrame presents, ends projection tracking, resets frame GTE correlation, attaches audio and throttles. The tests observed gameplay ticks and frame heartbeats advancing together. Turning off throttling accelerates simulation. It does not implement independent rendering. First profile CPU, GPU and readback costs. A safe high-refresh experiment keeps the original update, pad, CD, SPU and VBlank cadence and re-presents immutable snapshots. Interpolate only stable transforms when object identity, camera and viewport agree. Snap on spawn, destruction, teleports, damage swaps and menus. Exclude HUD, ordering-table side effects and VRAM feedback. Check wall-clock speed, collision ticks, results and audio sync. No interpolation is implemented here.

## Comparing the captured frames

Copy tools/recompone-v8/compare_oilfield.html alongside screenControl.png and screenTest.png and open it locally. The viewer defaults to synchronized side-by-side views. Use Wipe view for full-width inspection. Both inputs are Enhanced captures from gameplay poll 300. In this pair all pixels in the upper-right rectangle x=1748–1857, y=0–504 were identical. The gap survives disabling replacements. Inspect the backdrop coverage separately from the jagged terrain boundary.

## Oil Fields release sequence

Keep the art scope to Oil Fields and the Clydesdale until this slice meets the following checks.

1. Compare 4:3 and 16:9 at fixed camera positions across a full turn. Fill the backdrop and terrain edges without stretching the centre or moving HUD targets.
2. Track the same ground cells across lighting and distance changes. Verify original palette response, road joins and fallback behavior.
3. Establish repeatable control runs, then compare inputs, RNG, vehicle states, collisions and results with presentation changes toggled.
4. Complete the Oil Fields environment pass. Review refinery structures, animated rigs, props, roads, skyline and destructible stages together.
5. Test a higher-detail display mesh on Clyde, retaining the native collision, damage, wheel and weapon transforms.
6. Add lighting, shadows, reflections and particle presentation one feature at a time. Review gameplay readability and frame pacing.
7. Package the verified workflow into a repeatable import, validation and rollback process before expanding to other arenas.

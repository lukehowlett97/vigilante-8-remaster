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

## Game-wide workflow

The earlier Oil Fields comparison is historical. Use all ten original retail arenas and the full vehicle roster as the scope. The frozen playable tag and the separate stability launcher remain independent of this work.

From the checkout root in PowerShell with Pillow installed, choose new paths outside Git for generated files. Use the Rev 1 build procedure in REV1_BUILD.md. Keep the executable, its dependencies and any saves in a separate test folder.

```powershell
$cue = 'C:\Games\Vigilante 8\Vigilante 8.cue'
$pack = "$env:TEMP\V8WorldPack"
python tools/recompone-v8/build_remaster_pack.py $cue $pack
$env:RECOMPONE_GRAPHICS_PRESET = 'Enhanced'
$env:RECOMPONE_TEXTURE_PACK_DIR = $pack
$env:RECOMPONE_TRACE_BACKDROP_COVERAGE = '1'
$env:RECOMPONE_TRACE_TERRAIN_ATLAS_FRAGMENTS = '1'
$env:RECOMPONE_TRACE_VEHICLE_TEXTURE_REPLACEMENTS = '1'
$env:RECOMPONE_TRACE_MESHES = '1'
$exe = 'build-rev1/standalone/Vigilante8PC.exe'
$maps = 'oil_fields,valley_farms,casino_city,ski_resort,sand_factory,canyonlands,hoover_dam,ghost_town,aircraft_graveyard,secret_base'
python tools/recompone-v8/run_reference_soak.py --exe $exe --cue $cue --maps $maps --seconds 14 --entry-timeout 100 --continue-on-failure --output "$env:TEMP\V8WorldSoak"
python tools/recompone-v8/check_remaster_soak.py "$env:TEMP\V8WorldSoak"
python tools/recompone-v8/index_rev1_meshes.py $cue "$env:TEMP\V8MeshIndex.json" --trace "$env:TEMP\V8WorldSoak\01_arcade_oil_fields.stderr.log"
```

Close the test shell to discard these environment settings. The checker also accepts several campaign folders. It exits 0 for complete passing evidence, 1 for errors and 2 for missing runs. Use --maps followed by space-separated arena keys for a subset. The checker expects the listed traces in one-player widescreen gameplay. Validate split-screen separately. Run test_remaster.py with Pillow for offline checks. Run test_panorama_gl.py with ModernGL and Mesa EGL on Linux for a CPU-only test of the actual GLSL primitive shaders.

### Texture identity and lighting

The builder reads XOBF slots and authored UV bounds from COMMON, selector and terrain archives. XBGM panoramas, XRTP roads and XBMP atlases remain separate. Add --classic with a local format-3 donor directory to reuse matched regions. Terrain comparison requires matching original color words including STP even when palette indices differ. The local 4× fallback filters RGB and samples STP separately. It adds no authored detail. For art iteration, use report.json to identify backing files and manifest.json to inspect sharing before changing a DDS. Keep dimensions, crop boundaries, neighboring regions and native cutouts intact. Never commit generated packs.

The disc-only and donor-assisted builds produced byte-identical manifests with 11,424 region keys and ten native atlases. The donor run used 330 donor and 1,091 local backings. The disc-only run generated all 1,421 locally. Two road records with short palettes and 33 conflicting crops were withheld. The large combined GPU atlas measured 9216 × 9216, so check hardware limits and memory before distribution.

The indexedGround option lets ordinary alpha-tested 8-bit ground cells use the terrain palette transform. It requires an exact index hash for a 48-square cell or 24-square quadrant in one atlas. It preserves the draw's original material and leaves ambiguous atlas matches unresolved. The approximation uses channel scale and bias. Nonlinear palette effects still need visual review.

### Findings and remaining tests

Seven 14-second Arcade runs passed the overlay, heartbeat, audio, framebuffer, vehicle-hit and lighting checks. Slick Clyde ran Oil Fields, Valley Farms, Casino City and Ski Resort. Sheila ran Canyonlands, Hoover Dam and Ghost Town. Aircraft Graveyard and Sand Factory had partial traces. Secret Base had no result. The completed runs had 329–536 unique vehicle hits each and many unmatched keys. These figures do not measure visible surface area. The tests do not establish deterministic gameplay equivalence, a full match or extended stability.

All 6,139 logged panorama spans covered both edges. The geometry trace cannot reveal clamped texture samples. Earlier control and indexed Oil Fields captures had constant color along x=1770–1839 at y=50, 150, 250 and 310. Deferred sky triangles now flag extended full-page U ranges for horizontal repetition. Native texture taps wrap within the page and DDS coordinates wrap within their region. Software GL confirmed two repeating borders and an unchanged central strip on synthetic data. Verify the compiled change on hardware at both edges through a full turn, with and without DDS, before promotion.

### Display geometry and effects

V8Compat.TraceMeshRenderPre reads a mesh at A0, matrix at A1 and object at S0. It follows object parents to classify vehicles. TraceMeshRenderPost registers packet ranges using the live buffer. The indexer reproduces MeshVertexHash over eight bytes per vertex including padding and compares vertex, polygon and texture counts. Of 2,202 EXP groups, 1,725 had unique static signatures. The remaining 477 shared 141 signatures. Extra normal count, shift and extent fields only raised unique groups to 1,728. Existing captures lacked V8Mesh records. Verify live hashes before selecting replacements. The runtime logs the first observation per mesh address, so reuse across loads and animation needs further instrumentation.

1. Capture transforms and group ownership in a read-only render list scoped by viewport, model, part and frame. Verify wheel, suspension, damage, LOD and destructible transitions. Draw a substitute only after identifying every packet it replaces. Preserve native collision shapes, object flags, AI, terrain heights, emitter lifetime and simulation timing.
2. Treat XBGM as a repeating cylindrical strip. The 256 × 92 sources have 1024 × 368 backings. Author seamless panoramas with matching horizon and fog color. A six-face cubemap needs additional art and camera orientation. Test environment reflections first on identified vehicle-reflection faces, respecting glass and STP.
3. Use recovered normals and read-only light positions on identified replacement meshes. Start with bounded headlight and explosion lights. Test contact shadows against terrain before attempting shadow maps. Shadow maps need stable world-space casters and receivers across each viewport. Exclude transparent sprites and the HUD.
4. Drive visual particles from copied events with their own budget and random stream. Keep original particle objects, damage and audio authoritative. Test fill rate and visibility in split-screen. Continue the clock and reproducibility checks above before decoupling rendering.

## Remaster Preview and authored artwork

The Dec 18 preview is a separate multi-file Rev 1 build. Its runtime DLL SHA-256 is 54384f607e6a790b39c885e9c1ff257db9dbe325509a87af9bf210202b6eb5b2. Both play_remaster.cmd and play_stability.cmd must sit beside Vigilante8PC.exe. The preview looks for pack/manifest.json beside the launcher. Each run has its own session log. The two launchers in that folder share cards with each other. They have separate cards from the frozen baseline and the Stability installation. Use play_remaster.cmd for Enhanced and play_stability.cmd for a stock-looking control. Either launcher takes a CUE path and an optional second argument --probe to check the disc without playing.

New packs request worldTrueColor. With TrueColor enabled this keeps eight bits of replacement RGB through native modulation. Stock textures retain the old precision and the native mask and transparency tests remain authoritative. Remove the manifest flag to compare against the old quantization. An indexed ground match with a mip rectangle now uses the dedicated tile mip atlas when mipmapping is on, independent of the road material. Regular object textures have no mip rectangle. Software GL tests exercise modulation, original fallback, the palette offset after mip sampling and sky edges. The local Windows build passed compilation and the disc check. Hardware gameplay verification remains separate.

Use --art with a dedicated PNG directory. Mirror the paths from report.json under that directory, changing .dds to .png. For example, images/sky/e7c3e31e3ca1395a.png is the Oil Fields panorama for this disc. Start with a full backing image, preserving its original layout. Use the backing filename when a runtime key selects only a subrectangle. The generated sources table identifies other consumers of the same texture.

```powershell
python tools/recompone-v8/build_remaster_pack.py $cue "$env:TEMP\V8ArtPack" --art "$env:USERPROFILE\V8Artwork"
```

Use a fresh output folder. The builder prioritizes supplied PNGs, then compatible --classic donors if supplied, then the local filter. World, sky and route PNGs accept 2×, 4× or 8× along both axes with a maximum dimension of 4096. Terrain atlases stay at 4× because the largest cell determines the mip allocation for all arenas. A 256×92 sky can therefore use a 2048×736 painted strip. Only RGB is imported. Original STP flags are restored per texel. Incorrect dimensions, duplicate paths, external links and unknown keys fail the build. A failed output folder may be incomplete. Only deploy a successful pack. Keep all generated packs and game artwork outside Git.

The offline integration test used three temporary solid-color PNGs at 2×, 4× and 8×. All 11,424 entry keys, source labels and the ten terrain index records were unchanged. All 19 regions referencing the 2× backing and the one 8× sky entry were rescaled. The three output STP planes matched the native masks. These fixtures are excluded from the Windows preview.

### 2026 material preview

Use Python with NumPy and Pillow. Start with the unmodified format-3 pack
from build_remaster_pack.py. Choose a fresh output outside the checkout.

```powershell
python tools/recompone-v8/build_materials_2026.py $pack "$env:TEMP\V8Materials2026"
python tools/recompone-v8/test_materials_2026.py
```

The compiler bakes seeded cloud lighting, stars for Casino City, aggregate
and vegetation detail, snow shading, local contrast and vehicle contour
highlights into the existing BGRA8 DDS layout. Material selection uses
source bank labels and pixel colors. Authored PNG overrides marked in the
source report pass through unchanged. Retain the original pack for rebuilds.
Copy the completed output as pack beside the Quest Fix build in a separate
folder. Keep all local assets and captures outside Git.

The Dec 18 donor-assisted pack changed 1,415 of 1,421 files. An offline
comparison verified identical DDS headers, STP bytes, RGB zero masks and
manifest. The control and 2026 Oil Fields replays both completed poll 1350
on the RX 6600 XT. Enhanced captures at gameplay poll 300 show the changed
sky and ground. Both have a flat upper sky band. The 2026 run matched
505/547 unique terrain queries. This measures lookups, not screen area.
Other arenas, extended play and split screen remain unverified with this pack.

### Oil Fields refinery sunset

Run with Node 22 and sharp available to Node. Use the 2026 material pack
as input and a fresh output directory. The local PNG and pack stay outside Git.

```powershell
node tools/recompone-v8/pack_refinery.cjs $pack2026 $panoramaPng $sunsetPack
```

The packer expects the single opaque 1024 × 368 Oil Fields sky entry from
the original material pass. It fits the new art to 2048 × 736, matches
the horizontal edges and keeps the native texture key. Only this DDS and
its metadata change. The offline layout check uses the runtime shelf
packing order and two-pixel gutters. The tested pack fits 9216 × 9216.

The local Windows preview's optional play_refinery.cmd selects sunset-pack.
It shares settings and cards with play_remaster.cmd. The comparison page
projects the two DDS textures at the approximate opening angle derived from
the previous capture. The new sky has only been checked offline.

### Phase 1 Clydesdale

The separate Windows Phase 1 preview uses the refinery pack as pack.
Open model/index.html to inspect the offline turntable. The 36 camera
positions use the runtime's mesh generator and vertex lighting, the observed
wheel group 5, and slot offsets from COMMON bank 1. The preview omits
game postprocessing, the arena, weapon models and damage. It is not
gameplay evidence.

play_clyde.cmd enables RECOMPONE_CLYDE_2026 for one Enhanced session.
play_remaster.cmd in a fresh shell leaves the feature off. All launchers in
a folder use that folder's cards. Keep the Rev 1 address substitutions from
prepare_rev1.py when rebuilding the runtime. A checkout build without that
staging step has the wrong packet buffer address for Rev 1.

ClydeRenderer identifies intact front, cabin, rear and spare groups by
the original vertex hash. It associates shared wheel draws with the
vehicle ancestor that submitted an intact panel during the same gameplay
tick. The GTE observer records the matrix and projection without changing
the guest registers. The first Enhanced triangle must have an anchor that
agrees with a transformed source vertex. Stale, missing and inconsistent
observations fall back to native geometry. A matched draw submits a
Gouraud mesh once per packet range. The wheel depth conversion accounts
for the 10-bit local scale versus the 8-bit body scale. Glass is tinted,
opaque and uses analytic reflections like the paint and chrome. It does
not reflect actual nearby cars or scenery. Damaged groups, weapon meshes,
attachment logic, physics and collision remain native.

For offline checks, use a clean scratch working directory outside Git.
Set $tools to the absolute checkout tools directory. Use .NET 10, Python,
Pillow, ModernGL and Mesa EGL. Run the renderer script on Linux if needed.

```powershell
python "$tools/recompone-v8/clyde_fixture.py" $cue clyde.fixture
dotnet run -c Release --project "$tools/recompone-v8/tests/ClydeContract" -- clyde.fixture
python "$tools/recompone-v8/render_clyde.py" clyde.bin model
```

The fixture is optional and local. It exercises 20 original vertex groups
through synthetic objects, the mesh pre/post hooks, an RTPT rotation and
a recording backend. The test checks RAM equality, ownership, projection,
depth, duplicate suppression, damage fallback and scene reset. The 10,092
triangle turntable uses a separate depth-tested rasterizer. The first live
test exposed two issues that the original fixture missed. The gameplay
heartbeat advances before the preceding ordering table is consumed. Accept
that one-tick difference until the next mesh build retires the old table.
Use the packet anchor's draw offset for the replacement viewport. Generated
geometry requires its own depth test and cannot reuse the trigger triangle's
winding. The intact rear includes the spare in group 10. The separate group
12 was absent from the intact player draw.

On Dec 21, the isolated Windows build rendered the Clydesdale in Oil Fields
and Ski Resort. Both traces showed groups 3, 8, 10 and four group 105 wheels.
Oil Fields ended normally at poll 1300 and Ski Resort at poll 4700 with a
last sample at tick 3960. Neither logged a fatal error or malformed gameplay
packet. The Ski Resort run did not log a crossing of the original terrain
bank limit. The captured Ski Resort frame shows the roof weapon. Live
damage transitions, split screen and sustained frame rate remain unverified.
See gameplay/index.html in the Phase 1 folder for the Windows captures.
The earlier runtime and turntable are in backup-before-live21.

### Phase 2 Oil Fields

Run play_phase2.cmd and choose Oil Fields in Arcade. The launcher sets
RECOMPONE_OIL_2026=1 and chains through play_clyde.cmd. Launch play_clyde.cmd
directly for the vehicle-only version. The separate Phase 2 folder has its
own copies of both cards and settings. Later saves are independent.

DetailRenderer shares the Phase 1 packet, pose and depth handling. OilField.cs
maps twelve original vertex signatures to eight local models. Groups 31
and 32 follow separate pumpjack pivots. Group 41 replaces the derrick, 49
the pipeline, 14 and 160 the towers, and 15 and 23 the desert vegetation
and rocks. The game still owns visibility, collision and damage. The models
use procedural geometry and material colours. The ground combines the
existing DDS atlas with simulated relief, distance haze and up to sixteen
soft contact shadows. The distant ground uses the Rev 1 camera at 0x80070890
and G3 bank at 0x933d0. Verify those addresses before using another revision.
The widescreen sky fades to the stock background above the panorama.
A steep rollover can still show a large plain area.

The Windows Release build passed the original 20-group disc fixture
and eight scenery geometry checks. The three Mesa tests in test_panorama_gl.py
include terrain isolation and contact shading. In separate Windows runs
with seed 1998, Oil Fields recorded all eight groups and finished at polls
1960 and 2350. The first logged 28 generic "not implemented" messages
during gameplay. The longer repeat completed without those messages.
Ski Resort finished at 1530 with no Oil2026 draws. These short unthrottled
runs do not establish long-session stability or split-screen behaviour.
The installed comparison/index.html uses lossless 2340 by 1316 captures
at presentation frames 1010 and 1120 with Phase 2 disabled and enabled.

### Phase 3 lighting

Run play_phase3.cmd to enable RECOMPONE_LIGHTS_2026 and chain through
play_phase2.cmd. Run play_phase2.cmd directly for the previous appearance.
Use comparison/index.html for paired Windows captures at frames 930, 1010
and 1120. The two replays share an input script and seed but can differ
in individual effects and AI movement.

The renderer inverts the nearest intact Clydesdale nose pose each tick.
Two forward beams and rear spill affect identified terrain and route
surfaces. There is no light occlusion pass or connection to braking.
The rear lenses have three thin light bars each. Oil Fields supports four
nearby work lights. Paint and glass use a camera-relative view of a
procedural sky, with sunset colours for Oil Fields and a daylight palette
elsewhere. The reflections omit other vehicles and buildings. Original
physics, visibility, game state and input timing remain under guest control.

The isolated Windows build passed ClydeContract including the inverse
transform and next-tick reset. Mesa checks include headlight symmetry,
range, road and terrain admission, tail colour and isolated work lighting.
The Oil Fields Arcade replay finished at poll 1960. Slick Clyde's Quest
briefing accepted Cross at briefing poll 90 and progressed to driving,
pause/quit and title. The transition checker passed at sample 840 and
the script exited at poll 2020. This covers the introductory briefing.
No ending movie, full campaign, split screen or extended session was tested.
Ski Resort finished at poll 1390 with reduced glare and no refinery lights.

### Phase 3 terrain repair

The enhanced renderer tracks Rev 1 GT3 and G3 ground faces by exact view
position within the same projection and frame. Before near terrain it looks
for triangular openings bounded by three singly owned edges, excludes
existing triangles and requires a coarse vertex. It submits depth-tested
faces using the surrounding vertex colours. The guest terrain, collision
and ordering tables are unchanged. Phase 3 enables this by default.
Set RECOMPONE_GROUND_STITCH=0 before launching to disable the repair.

The Windows fixture passed tests for an opening, intact geometry, different
depths and textured-only boundaries. In 2340 by 1316 Ski Resort captures,
three measured regions at presentation frames 1200 and 1300 went from
177, 352 and 631 bright pixels to zero. Oil Fields frames 980 and 1120
show the repaired hillside and ground below a tree. See the installed
terrain-comparison/index.html. The Ski Resort replay reached poll 1940
with 16 generic "not implemented" messages. Oil Fields reached poll 1960
without them. No fatal or malformed gameplay packets appeared in either
log. The repair does not extend the terrain horizon beneath distant props.
Split screen, longer sessions and other maps remain unverified.

### Phase 3 extended terrain

Run play_phase3.cmd for the higher settings. Run play_phase3_standard.cmd
for the previous range and quality while keeping Phase 3 lighting. Both
launchers use the same saves in the same folder. The new launcher sets
RECOMPONE_DISTANCE_2026=1 for its child process. In Enhanced, this requests
4x internal scale, 4x MSAA and 16x anisotropic filtering. It leaves the
saved preset values alone. The menus still offer the standard presets.

In single-view widescreen gameplay, the Rev 1 hook rebuilds only the two
outer corners of the last terrain pass. The 80-cell camera rays can reach
96 cells, with independent limits for signed coordinates and map edges.
The grid still rounds to eight cells. The target is a projection distance,
so the visible change varies with the camera, hills and fog. The hook
adjusts the native depth cue for this pass and restores it afterwards.
It reserves the sky bucket by limiting the far terrain sorting index.
The earlier terrain passes, object visibility, physics and timing are
unchanged. The enhancement leaves split-screen terrain at native range.

For a single-view scripted Arcade run set RECOMPONE_TRACE_DISTANCE=1 and
RECOMPONE_TRACE_TERRAIN_TABLES=1. Run the checker from the checkout.

```sh
python3 tools/recompone-v8/check_ground_tables.py --distance skiD3.log oilD3.log
```

The first range experiment reverted both corners on diagonal views. The
second kept independent limits but recorded link repairs on 231 Ski Resort
ticks starting at tick 3279. The next build bounded the sorting index.
Ski Resort completed 4700 input polls with 4041 complete tables, a mean
target of 94.79 cells and a peak of 1422 of 2304 G3 packets. The replay
took a different late route and never hit the sorting bound. This test
does not establish the cause of the earlier repairs. Check future logs
for TerrainRecovery and capture the vehicle position when it appears.

Oil Fields completed 2100 input polls with 1513 complete tables, a mean
target of 94.33 cells and a peak of 1276 G3 packets. Neither final trace
needed link recovery. On the RX 6600 XT the median of 60-frame mean times
after frame 900 rose from 11.8 to 15.1 ms on Ski Resort and from 14.0 to
15.4 ms on Oil Fields. These are unthrottled samples from different runs
with different output sizes. They do not predict live frame pacing.
Both installed launchers passed the SLUS_005.10 source probe. The previous
DLL and launcher are in backup-before-distance in the Phase 3 folder.

## Phase 4 plan — models, materials and combat

Proposed for original USA Rev 1 from d76bdcb. The first deliverable is
a playable comparison of two upgraded vehicles driving and fighting on
Ski Resort and Oil Fields. Judge it from the chase camera as well as
close up. Keep the Phase 3 installation and fallback intact.

### How to choose the work

Rank upgrades by how often players see them, how much screen area or
silhouette they change, and how many vehicles or maps can reuse them.
Charge for authoring time, visual regressions and frame time. These are
initial estimates. Reorder after the first matched gameplay captures.

| Priority | Upgrade | Expected reach and payoff | Effort |
|---|---|---|---|
| 1 | Vehicle geometry and shared parts | The player's car stays in view across every arena. A second car tests reuse. | Medium for shared parts, high per full body |
| 2 | Road, ground and sky materials | Large areas in every chase view. Existing atlas and panorama tools reduce work. | Medium |
| 3 | Contact shadows, paint, glass and lights | Ground upgraded cars and carry one material treatment across them. | Medium |
| 4 | Repeated scenery meshes | Replace the most visible flat or angular props on each route. | Medium per family |
| 5 | Weapon models and combat effects | Reuse the same weapons and effects across drivers and arenas. | Medium, with high overdraw risk |

### 4A — Make the cars visibly different

1. Capture Phase 3 controls at fixed output size. Use the existing
   Clydesdale as the reference and Sheila's vehicle as the proposed
   second body. Verify live group ownership with index_rev1_meshes.py
   and mesh traces before deciding which parts can be shared.
2. Extract reusable wheel, tyre, rim, lamp and trim construction from
   the Clyde path. Preserve per-car proportions, wheel offsets and
   steering. Prioritise rear silhouettes, arches, bumpers, exhausts,
   spare wheels and roof attachments visible while driving. Spend
   bespoke modelling time on the second body before detailing interiors.
3. Extend the existing paint, glass, chrome, headlight and tail-light
   support to both vehicles. Add a soft contact shadow under the wheels
   and body. Check slopes, jumps, landings and tunnels for floating
   shadows or light leaking through the ground.
4. Test both as player and opponent, with weapons attached and parts
   damaged. Keep native models for unverified parts and damage states.
   Reject duplicate wheels, detached lamps, ghost panels and stale poses.
   Count verified parts per vehicle and record the time to adapt car two
   before committing to a roster-wide conversion.

### 4B — Upgrade the view around the car

- Start with snow, road edges and trees on Ski Resort, then gravel,
  asphalt and the refinery skyline on Oil Fields. Compare against the
  existing Phase 2 refinery meshes. Use Casino City to check night
  contrast, bright signage and reflections.
- Confirm the loaded texture regions in gameplay. Prioritise by visible
  area and reuse. Author tileable detail at driving scale, preserve
  markings, palette lighting and cutouts, and check mip transitions in
  motion. Review each panorama through a full turn for seams and horizon
  alignment. Reuse the pack builder across all ten arenas.
- Rank scenery by visible size and repetition. Start with snow-covered
  pines and gates, then pick the next family from actual captures.
  Preserve destruction states and use cheaper distant models. Check that
  silhouettes agree with the original collision boundaries.
- Deliver a ten-arena contact sheet with a coverage list identifying
  upgraded materials, new models and remaining native assets per arena.

### 4C — Make combat easier to read

- Upgrade one frequently visible mounted weapon and its projectile first.
  Verify attachment, recoil, pickup and removal on both pilot cars.
- Add short explosion lighting, sparks, smoke and surface-specific dust
  or snow spray using copied events and a separate visual random stream.
  Cap overlapping particles and lights per view. Preserve the original
  hit timing, damage, projectile path, audio and visibility of the HUD.
- Compare one quiet drive and one heavy firefight with each feature
  toggled independently. Cut effects that obscure opponents or cause
  stutter before reducing vehicle detail.

### Scope and evidence

Deliver the two-car comparison first, then expand shared upgrades using
measured coverage. For each step include matched chase-view stills, a
short moving comparison and frame-time results. Match camera pose,
location, output size and lighting. Label divergent routes. A change
visible only in a turntable or zoomed crop has low priority.

Defer full interiors, individual rebuilds of every structure, real-time
scene reflections, further resolution increases and a complete HUD
redesign. Revisit these after the first comparison. The existing 4x
internal scale, 4x MSAA and 16x filtering are the quality baseline.

### 4.1 — Terrain stability alongside the art work

Keep this investigation independent so modelling can proceed. Preserve
the original simulation, input timing, object logic and collision data.
Use read-only render transforms and fall back on uncertain matches.

#### Find the first broken frame

- Preserve the failing skiD2 trace if available. Start around tick 3279
  and match vehicle position, camera heading and pitch against the trace
  where available. A matching poll number alone is insufficient.
- Add a rolling diagnostic capture of the preceding and following frames.
  Record table head, packet bank, first unexpected link, near and far
  packet counts, sorting clamps, both range targets and frame time.
  Compare the queued data when built and when drawn. Trigger on a bad
  link, a missing ground region or a sudden change in triangle coverage.
- Separate the distance switch from the quality settings in the test
  harness. Compare 80 cells and adaptive 80–96 at identical quality.
  If links stay intact, isolate culling, depth ordering, fog and seam
  filling one at a time using the same camera views.
- Accept a fix when a known failing view reproduces on the control and
  passes on the candidate across three repeats. Require complete tables
  and inspect consecutive images for flashing. If the failure cannot be
  reproduced, keep it open and ship diagnostics separately if useful.

#### Check distant scenery during the model rollout

- Measure when trees, gates, pumpjacks, towers and pipes disappear versus
  the surrounding ground. Distinguish a missing object from an early
  low-detail mesh switch or a fog transition.
- Prototype a longer detail range for already submitted props. For props
  culled earlier, investigate a display-only path using verified positions
  and destruction state. Fall back to native visibility where those are
  unavailable. Preserve native ordering and avoid extra simulation calls.
- Match the haze transition to terrain range. Check approach and retreat
  clips for floating props, double images, hard cutoffs and visible seams.
  Keep 96 cells as the initial terrain ceiling and leave near terrain alone.

### Phase 4 release checks

- Run hidden and muted in an isolated copy with disposable cards. Check
  for an existing game first. Set RECOMPONE_WINDOW_VISIBLE=0,
  RECOMPONE_MUTE=1 and SDL_AUDIODRIVER=dummy only for test processes.
- At fixed output size on the RX 6600 XT, compare Phase 3 and the candidate
  in three normal-speed runs per focus map. Report median, 95th and 99th
  percentile frame times and stalls over 50 ms. Proposed budget for the
  default profile is within 5% of Phase 3 at the 95th percentile with no
  extra long stalls. Reduce optional effects first if over budget.
- Run at least 4700 polls on Ski Resort and 2100 on Oil Fields. Validate
  extended runs with check_ground_tables.py --distance and use the plain
  checker for standard range. Require zero link repairs, malformed tables
  or buffer overruns. Review matched clips alongside the trace results.
- Smoke-test all ten arenas, split-screen at native terrain range, Quest
  briefing to driving, pause, quit and menu return. Check simulation
  divergence against repeat control runs. Document any untested paths.
- Publish a separate Phase 4 launcher with a standard fallback only after
  these checks. Include matched before/after footage and measured costs.
  Keep experimental scenery optional if stability remains unresolved.

## Phase 4A prototype — Clydesdale rally kit

This first prototype covers Slick Clyde's intact Clydesdale. The previous
vehicle and group checks still decide whether to replace each packet.
RallyParts.cs supplies an axle-relative wheel shared across the existing
ten wheel sizes and the spare, a curved ivory roof, flared arches, a rack,
rear louvres, twin exhausts, a hood intake and auxiliary lights. The lamps
are modelled lenses. They do not cast additional beams. The central roof
pair leaves more space for the original weapon mounts than the first
four-lamp prototype. Other drivers and damaged groups keep their previous
rendering. No collision, suspension or damage logic changed.

### Build the comparison without game data

Use a Linux machine with .NET 10 SDK, Python 3.10 or newer, and Mesa EGL
with software OpenGL 3.3. The initial package restore needs NuGet and pip
access or populated caches. From the checkout root run

```sh
python3 -m venv /tmp/v8studio
/tmp/v8studio/bin/python -m pip install moderngl pillow
/tmp/v8studio/bin/python tools/recompone-v8/rally_studio.py ../phase4/index.html
```

Open index.html locally in a browser. The single file contains both sets
of 36 rendered views. It can be copied to another machine by itself.
Use Split to compare a fixed angle and the slider to move the divider.
The floor shadow is part of the studio. Gameplay uses the existing renderer.
For separate Windows and Linux builds, run ClydeContract without arguments
in two scratch folders with RECOMPONE_RALLY_2026 set to 0 and 1. Transfer
the resulting clyde.bin files to the rendering machine and pass
`--models path/to/before.bin path/to/after.bin` after the output path.

A clean source build without the disc produced byte-identical model dumps
to the Rev 1 staged build with the local 20-group disc fixture. The
standard model matched the previous dump exactly at 10,164 triangles.
The rally fixture uses 14,732 triangles with wheel group 105. The template
checks wheel and complete vehicle budgets and verifies unit normals.
Keep all dumps, generated HTML and gameplay captures outside Git.

### Windows preview and limits

Run play_phase4.cmd in the separate Phase 4 Preview folder for the rally
model with Phase 3 standard settings. It chains through play_phase3_standard.cmd.
Use play_phase4_extended.cmd to opt into the experimental longer terrain
range and higher sampling. The original Phase 3 folder stays independent.
The preview starts with copies of both cards. Progress is separate thereafter.
The model folder has the comparison page and gameplay.jpg showing Phase 3
on the left and the new model on the right at Oil Fields frame 1010 and
Ski Resort frame 1295. Those images use the extended profile.

The final extended Oil Fields replay completed 1513 consecutive terrain
tables. The final extended Ski Resort replay completed 4700 polls but
failed the terrain check with link recovery on 279 ticks, starting at
1831 and concentrated around 3084–3338. The sorting limit never fired.
The standard runs passed 4041 consecutive Ski Resort tables and 1513 Oil Fields tables. The standard
and extended profiles also change sampling and the routes can diverge,
so these runs do not isolate the cause. Preserve the logs under the local
Studio4/test scratch directory. This remains a model preview pending
the Phase 4.1 investigation, broader map coverage and damage checks.

### Phase 4A second vehicle — Sheila

Select Sheila in the standard play_phase4.cmd launcher. The rally switch
now also enables the intact buggy. Live Oil Fields traces matched COMMON
bank 2 groups 0, 6 and 8. Runtime model IDs 30–32 use nine fractional
bits. The wheel group IDs are 100 at the front and 106 at the rear with
ten fractional bits. Keep the native anchor comparison ahead of depth
normalization. The new body features orange panels, a cage, a rear wing,
tubular wishbones and twin exhausts. These details are visual. The game
continues to supply steering and suspension transforms. Unmatched damaged
panels and weapons use the original renderer.

Running rally_studio.py from source now adds a Sheila view automatically.
For the prebuilt dump workflow add --sheila path/to/sheila.bin alongside
--models. The split view compares the Clydesdale versions. Sheila has a
separate 36-angle model and a matched Oil Fields gameplay comparison in
model/sheila.jpg. Left shows the previous version and right the new model,
at frames 945 and 1010. The first two camera poses match closely. The
replays diverge later, so avoid using later frames for visual comparisons.

The source-only build matched all three model dumps from the staged build.
ClydeContract checked 27 native groups, damage fallback, wheel ownership,
lamp placement, depth and unchanged guest memory. Sheila uses 12,240
triangles in the studio. Both previous Clydesdale dumps were byte-identical.
The standard Oil Fields replay completed 2100 polls with 1491 complete
terrain tables. A verbose Ski Resort trace ended after 3574 tables without
a completion marker. The cause is unknown.
The repeat without verbose mesh tracing completed 4700 polls and recorded
4019 tables. It failed the terrain check with link repairs on 23 ticks
between 3275 and 3304, even with the standard 80-cell range. Do not
attribute the earlier flashing solely to extended range. See the local
Studio4/test/s3_ski_resort.log. The previous preview runtime and viewer
are in backup-before-sheila. The updated launcher passed the source probe.

### Phase 4 offline iteration and HD terrain

See [the studio guide](../tools/recompone-v8/studio/README.md) for the standalone mesh viewer and the four-channel 2048² ground generator. Place ground-hd.rgba alongside the runtime. The Phase 4 launchers enable RECOMPONE_GROUND_HD by default. Use play_phase4_standard_ground.cmd for an A/B test. Missing or incorrectly sized files fall back to the previous ground. Keep Phase 4 lighting enabled for the world transforms.

The shader layers world-space detail over existing ground, fades it with distance and estimates asphalt from route colour. Ski Resort and Sand Factory have separate profiles. This changes surface appearance only. It does not extend the visible range or repair terrain links.

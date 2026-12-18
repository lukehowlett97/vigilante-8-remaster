# USA Rev 1 image and geometry inventory

The read-only scan used the local SLUS_005.10 Rev 1 CUE and the separate PS1 2nd Offense CUE. The original disc supplies every exported image. Open index.html directly in a browser. No server or network access is needed. Use the archive and type filters together to isolate Oil Fields XBMP, or search for a texture key. Expand Source to find model groups and matching sequel records. Indices start at zero.

## Reproduce

Use Python 3.12 with Pillow. The optional FFmpeg executable needs the MDEC decoder. This run used Pillow 13.0.0 and FFmpeg 9.0.2. Run from the repository root and use an empty local output folder. These commands assume the Windows installation paths.

~~~powershell
$cue = 'C:\Games\Vigilante 8\Vigilante 8.cue'
$second = 'C:\Games\Vigilante 8 - 2nd Offense\Vigilante 8 - 2nd Offense.cue'
python -m pip install Pillow
python tools/recompone-v8/inspect_assets.py $cue build-catalogue --compare $second --ffmpeg ffmpeg
python tools/recompone-v8/verify_catalogue.py build-catalogue
Start-Process build-catalogue/index.html
~~~

Omit --compare and its path for a single-disc export. Omit --ffmpeg and its value for textures only. The page embeds the inventory for offline use. inventory.json also contains each source offset within the archive, bank, slot, dimensions, depth, geometry associations, hashes and a histogram of all 710 dimension pairs. The folders are ignored by Git. Keep exports and packs private.

The verifier reopens every distinct PNG, recombines its mask, checks the SHA-256 and applicable runtime key, then compares the page data against the JSON. All 2,095 records and 1,554 distinct exports passed. Chromium also passed page navigation, Oil Fields and sequel filters and opening the 432-pixel-wide atlas.

## Coverage

| Source | Records | Format and dimensions |
|---|---:|---|
| XOBF and standalone SHELL model slots | 1,992 | 1,895 indexed 4-bit, 42 indexed 8-bit, 55 direct 16-bit. 689 dimension pairs |
| XBMP ground | 10 | Indexed 8-bit, 432×192 or 480×192 |
| XBGM backgrounds | 10 | Indexed 8-bit, 256×92 |
| XRTP roads | 19 | Three 4-bit and 16 8-bit. 16×32, 64×32 or 64×64 |
| XLSC loading art | 34 | MDEC v2, 320×112 |
| Menu TBL and MAP.BSD | 30 | MDEC v2, including thirteen 92×92 portraits and three 256×480 panels |

The 2,031 texture records include repeated allocations. They yield 1,490 distinct previews. Common sizes include 40×40 (96 records), 1×1 (55), 32×32 (44), 20×20 (43), 16×16 and 32×30 (37 each). One allocation can serve many polygons. Counts exclude streaming movies, standalone LEGAL.BS without a dimension header, FNT glyphs, procedural effects, runtime palette variants and unrecognised menu records. MDEC decodes are RGB previews and carry no PS1 texture key.

Each indexed texel uses a CLUT. Four-bit indices use the low nibble first. PS1 colors have five bits per RGB channel and a high mask or semi-transparency bit (STP). Normal RGB PNGs keep dark colors readable. Separate monochrome PNGs preserve that bit. It is not ordinary alpha. Preserve zero-color rejection, polygon blend flags and the original blend mode. Two short CLUTs in Hoover Dam and Ski Resort reference index 14 despite declaring 14 entries each. The tool marks 35 unresolved pixels per road preview in magenta and withholds both replacement keys. Source bytes are untouched.

## Archive inventory

Matches count source records with an identical decoded texture anywhere in the sequel EXP scan, including dimensions and STP. The match test uses SHA-256 over the dimensions and expanded RGBA. Only EXP assets on the sequel are considered. MDEC is excluded from matching. The table includes loading cards in the image column. Another 30 backplates and menu images appear separately in the JSON.

| Archive | Banks | Groups | Packets | Images | Matches |
|---|---:|---:|---:|---:|---:|
| COMMON.EXP | 16 | 316 | 10446 | 549 | 56 |
| SHELL/CURSOR.BIN | 1 | 1 | 52 | 3 | 0 |
| SHELL/LOCATNS.BIN | 1 | 12 | 26 | 12 | 0 |
| SHELL/OPTIONS.BIN | 1 | 39 | 5527 | 46 | 0 |
| SHELL/VEHICLES.EXP | 14 | 31 | 2602 | 132 | 10 |
| HUD/ARMS.EXP | 13 | 13 | 1623 | 26 | 1 |
| TERRAIN/AIRGRAVE.EXP | 2 | 163 | 4072 | 138 | 81 |
| TERRAIN/CANYNLND.EXP | 2 | 248 | 5234 | 152 | 104 |
| TERRAIN/CASNOCTY.EXP | 2 | 238 | 5961 | 192 | 140 |
| TERRAIN/HOOVRDAM.EXP | 2 | 182 | 3703 | 131 | 91 |
| TERRAIN/OILFIELD.EXP | 2 | 180 | 3809 | 97 | 56 |
| TERRAIN/SANDFACT.EXP | 2 | 154 | 3682 | 95 | 64 |
| TERRAIN/SCRTBASE.EXP | 2 | 162 | 4168 | 116 | 85 |
| TERRAIN/SKIRESRT.EXP | 2 | 163 | 2225 | 103 | 65 |
| TERRAIN/VALLYFRM.EXP | 2 | 114 | 2807 | 118 | 83 |
| TERRAIN/WILDWEST.EXP | 2 | 238 | 4878 | 155 | 98 |

A total of 934 original texture records, representing 688 distinct images, have an exact match. This answers a different question from coverage in the installed Classic DDS pack. That pack also contains author-converted original vehicles and cropped texture regions.

## Geometry and ownership

The scan counted 66 banks, 2,254 render groups, 40,433 vertex records, 20,901 normals and 60,815 primitive packets across these archives. These are stored records, including menu geometry, detail variants and shared resources. Frame counts and triangle counts differ.

- EXP uses nested IFF FORM containers with big-endian chunk lengths and even-byte alignment. XOBF/BIN holds model data. The repository's Blender add-on reads the original V8 packet dialect. Its render descriptors locate vertex, normal and packet streams, scale shift and extent. Vertices use signed 16-bit XYZ plus padding. Polygons reference indices, colors, UVs and texture slots. Preserve per-kind packet layouts and slot flags. The sequel dialect has different packet sizes and texture reference fields.
- Local part transforms, sibling and child links, obstacle references, animation and collision streams form separate contracts. COMMON.EXP contains the gameplay bodies, bank 13 serves shared wheels and bank 14 shared effects. SHELL/VEHICLES.EXP holds selector versions. The first prototype uses Slick Clyde's 1970 Clydesdale, index 1 in both. This follows the add-on's guest_audio.py and tests/build_v8_to_v82_guest_roster.py mapping. Keep both bodies, stats, damage stages, mounts, wheel pivots, collision and audio native.
- Oil Fields contains 2,568 vertices, 1,736 normals, 180 groups and 3,809 packets across two XOBF banks. There are 144 OBJ placements, six ZONE chunks, 26 JUNC nodes and 27 RSEG road segments. A 32×32 big-endian ZMAP selects zones. Each zone holds 64×64 four-byte source cells. TINF describes materials, XBMP supplies ground texels, XRTP supplies road images and XBGM supplies the backdrop. The BSP controls visibility and ordering. AIMP and object obstacles contribute navigation and collision. Keep all these data structures intact when swapping visuals.
- Inspect tools/terrain_runtime_decode.py, notes/formats/terrain_exp_runtime.md, tools/blender_addons/vigilante8_vehicle_tools/xobf.py and the existing Blender import/export tests before geometry work. Model.replace_texture supports constrained in-place edits for indexed assets. Repacking should be a separate round-trip experiment. The [renderer prototype](REV1_GRAPHICS.md) needs no disc changes.

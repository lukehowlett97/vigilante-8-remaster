# Original Vigilante 8 USA Rev 1 feasibility

**Recommendation — proceed with a separate Rev 1 profile and a boot-only milestone.** The current evidence supports automated recovery of most function locations. It does not establish playable compatibility. Keep the existing profile unchanged. This supersedes the earlier suggestion to seek another disc and the interpretation of the fixed-address call check.

Investigated upstream 282e998b88f859a75645630d0fe3a8dd5cb2cfba, original PS1 reference lane only. No build scripts, runtime, renderer, analysis exports or disc contents changed. No game launch was attempted during this investigation.

## Reproduce

From the repository root with Python 3.12, after the PS1-only preparation described in [the baseline report](ORIGINAL_BASELINE.md), run

```powershell
$cue = 'C:\Games\Vigilante 8\Vigilante 8.cue'
python tools/recompone-v8/audit_rev1.py $cue
```

For a fresh checkout first run `python tools/recompone-v8/prepare_reference.py --skip-dreamland --cue $cue` in a clean workspace. Preparation stages host templates, so avoid running it over edited generated files. The [audit](../tools/recompone-v8/audit_rev1.py) uses the standard library, existing ISO reader and DLL relocator, and checks the Rev 1 boot SHA-256. It writes only local metadata under ignored reference/generated/audit. No extra Ghidra installation is needed for this pass.

| Output | Purpose |
|---|---|
| [functions.csv](generated/audit/functions.csv) | All 2,419 main and 511 overlay starts, old sizes, candidate PCs, evidence, and number of distinct offsets within each old extent |
| [patches.csv](generated/audit/patches.csv) | Every configured hook, mode, old and prospective new address |
| [calls.csv](generated/audit/calls.csv) | Direct call target votes, including conflicting destinations |
| [overlays.csv](generated/audit/overlays.csv) | Relocated sizes, entry points and comparison counts per DLL |
| [strings.csv](generated/audit/strings.csv) | 112 unique literal anchors, no string contents |
| [literals.csv](generated/audit/literals.csv) | File and line review queue for address literals in tools and shared runtime |

Two runs produced identical SHA-256 checksums for all six files. The CSVs are evidence for review, never direct recompiler input.

## What moved

The original 0/1,962 check required both the call instruction and its destination to remain at their old addresses. It measured fixed-address compatibility only. I parsed Ghidra MIPS listings into instruction tokens, retaining registers, shifts and operations for supported instructions, normalizing common aliases and masking immediate values and jump targets. I paired contiguous ten-instruction windows unique in both token streams, discarding positions with competing offsets. The source material is incomplete, especially for GTE and indirectly invoked code. Unmatched instructions do not imply changed behavior.

- 42,188 of 49,088 parsed main instruction positions anchored. 1,782 of 1,962 exported JAL sites (90.8%) fell in anchored spans. This measures structural similarity, not semantic equivalence.
- A 16-instruction sensitivity pass anchored 42,844 positions. All 41,304 shared offsets agreed. Both passes share the same decoder, so this is a stability test, not independent proof.
- Combining main and DLL calls produced votes for 682 old main targets. 517 also agree with entry fingerprints, 164 have only call evidence, and one has competing destinations. The old 800435C0 has four votes for 80044720 and one for 800177B4. Inspect the callers before treating either as equivalent.
- Of 1,117 main assembly exports, 884 have entry fingerprints. The larger generated inventory includes switch cases, callback starts, tails and internal labels. Of its 2,419 entries, 1,691 have entry fingerprints, 164 call-only, nine indirect/structure-only, 289 provisional interpolation and 266 unresolved including the conflict. Of 265 unknowns, 111 are caseD labels. An interpolated start requires equal offsets on either side within 512 bytes. Never apply interpolation blindly.
- An entry fingerprint requires the first four instruction positions to have a consistent unique-window offset. It does not prove a whole function. Twenty main extents span multiple offsets. Old 80018618 and 800187E4 both suggest 800186D4 by different methods. Reject duplicate destinations pending review. Regenerate boundaries from Rev 1 control flow, including branch delay slots.

### Why the file is 4,096 bytes larger

| Landmark | Reference | Rev 1 | Shift |
|---|---|---|---|
| Load base | 80010000 | 80010000 | 0 |
| Entry | 800116B4 | 80011768 | +B4 |
| Startup global pointer | 80065304 | 80066464 | +1160 |
| Renderer routine | 8001BE5C | 8001BEC0 | +64 |
| Before the large gap | 80022CD0 | 80022D5C | +8C |
| After the large gap | 80022E38 | 80023EC8 | +1090 |
| Last anchored main instruction | 80056770 | 800578E8 | +1178 |
| Last matched string | 800658BC | 80066A60 | +11A4 |
| Startup clear start | 800658D8 | 80066A80 | +11A8 |
| Startup clear limit constant | 800A4F10 | 800A60C0 | +11B0 |

Addresses and shifts in the table are hexadecimal. The Ghidra start listing and Rev 1 startup agree on the clear-loop structure. Old 8001178C maps to 80011840 with eleven call votes. In Rev 1 the old address falls inside startup, explaining the incorrect split seen during launch.

The offset change across 80022CD0–80022E38 is 0x1004 (4,100 bytes). The candidate for intervening 80022D54 is 80023DDC by a mapped caller. Between the preceding return/delay slot and this candidate, Rev 1 has a **4,092-byte code-like interval** [80022DE0, 80023DDC). It contains 73 JALs, six stack-frame allocations and six returns. Five of the six apparent starts occur as pointers at 8001000C–8001002C. Seed analysis at 80022DE0, 8002353C, 8002381C, 80023954, 80023B3C and 80023DAC. Check for moved implementations elsewhere before classifying them as new features.

The reference manifest gives 354,304 bytes, versus 358,400 now. Assuming both include the standard 2,048-byte PS-X header and contiguous load image, their implied end addresses are 80066000 and 80067000. The latter agrees with the Rev 1 header. The clear-start marker moves 4,520 bytes while the remaining space to those ends contracts from 1,832 to 1,408 bytes. Thus 4,520 − 424 = 4,096. Rev 1 actually ends in 1,415 zero bytes. This supports code growth or movement plus data shifts and sector rounding. The earlier binary is absent, so its exact padding, section divisions and origin of the intervening code cannot be proved from exports alone.

## Overlay audit

Relocated each local DLL independently at 80100000 using tools/dll_preproc.py and compared its image with analysis/dll_pre. Historical exports contain apparent local J/JAL words with the known extra 0x20000000 from unbounded shift arithmetic. For comparison only, subtract that value from matching 2804/2C04 high halves with in-image target offsets. This heuristic can mistake data for instructions. Counts below describe normalized words across entire images, including data. Zero differences still permit different operands and main call targets.

| DLL | Image size change | Finding |
|---|---:|---|
| SHELL | +376 | Entry 8010C784 → 8010C8F0. Major offsets 0, +50, +B8, +16C hexadecimal. Remap selector, card callbacks, stream hooks and data. |
| LOAD | 0 | Entry unchanged. One normalized difference at 80107D8C. Recheck external calls and tail data. |
| AIRGRAVE | +20 | Entry unchanged. Internal shifts and 13 multi-offset extents. |
| HOOVRDAM | +32 | Entry and hook at 80100A18 stable. Rebuild switch targets 8010149C, 80101530 and 80101560. |
| SANDFACT | 0 | Two normalized differences at 80100C88 and 80100CFC. Review before reuse. |
| CANYNLND, CASNOCTY, OILFIELD, SCRTBASE, SKIRESRT, VALLYFRM, WILDWEST | 0 each | Zero normalized differences each. Reuse starts provisionally, regenerate code from local DLLs. |

Overall 484 of 511 overlay starts have entry fingerprints, 24 are bracketed, three unresolved. Only SHELL has a moved entry. Validate jump targets and indirect callbacks per module since all DLLs share the same base.

## Patch and runtime work

The 96 configured rows cover 71 distinct sites. **91 rows move**, comprising all 82 main and nine SHELL hooks. LOAD, CASNOCTY and HOOVRDAM retain their five rows at current PCs. Of 71 sites, 46 have both call and fingerprint evidence, 14 fingerprints only, two calls only, and nine indirect or shape candidates. No patch was applied.

| Area | Candidate changes and checks |
|---|---|
| Boot and heap | Alloc 80045004 → 80046178, Free 80045088 → 800461FC, heap head 8005ED4C → 8005FEAC via the allocator load. Audit saved return-PC checks separately. |
| RNG | Seed routine 8001714C → 80017208. Address pair yields 80057A34 in place of 800568D4. Confirm carry at +4 and update trace readers. |
| Renderer dispatch | JumpTableAnalyzer.cs special case 8001BE5C → 8001BEC0. Candidate dispatches 8001C13C and 8001CD68 contain indirect jumps. Candidate tables 8001CDC4 and 8001CE04 contain local code pointers. Validate extents and all targets. No presentation changes. |
| Vehicle patch script | Review generated signatures 80018124 → 800181E0, 800183EC → 800184A8, 80021E5C → 80021EE8 and 800227A4 → 80022830. Constructor candidate stores callback and bank at +64/+58 hex and calls the mapped clone function. Recheck wheel-bank replacement patterns. |
| Loading card | LOAD label 80101EB8 and return 80101EC0 survive. The script expects FUN_80015a00. Rev 1 generated Dispatcher.Call to 80015ABC, independently supported by five call votes and a fingerprint. Match by resolved target and module, not emitted C# spelling. Keep the extra arena disabled for stock testing. |
| Callbacks | The six joint descriptors from src/gameplay/vehicle_init_joints.c match one table at 800105E8. The 13-entry lookup at 8003E348 points to 8005FE10. Slot 12 suggests 80037108 for 8003607C. Slot 9 suggests 80038970 for 800378D0 and event 5 leads to a cursor clear at the expected relative offset. Confirm identities in traces. The stored tick pointer moves 8002B98C → 8002CA1C. |

The literal scan found 417 occurrences across 322 values including comments, optional features, shared code and unrelated constants. It is an initial review queue, not a count of edits. Prioritize prepare_reference.py extents, explicit starts, tails and SHELL card ranges, V8Compat.cs globals and return addresses, V8ArenaRegistry.cs, V8VehicleRegistry.cs, host probes, and both post-generation scripts. Do not globally replace numbers. V8OriginalSpecials.cs includes sequel ABI calls. Also review computed addresses, strings and dynamic lookups that a regex misses. Use the local disc layout for a separate embedded loose manifest only after direct CUE mode works.

## Proposed scope and stop conditions

Estimated focused engineering time for one developer, assuming the current Windows toolchain. These are planning ranges, not measured completion times.

1. **2–4 days for profile generation and validation.** Select by boot hash. Use headless Ghidra on Rev 1, seeded with entry, direct targets, pointer tables, DLL entries and strong candidates. Reuse functions.json, symbols.txt, xrefs.json and disassembly for names and graph checks. Recover switch cases and internal entries from their parent blocks. Reject overlaps, ambiguous mappings, duplicate targets and delay-slot splits.
2. **2–5 days for a boot and menu proof.** Scope compatibility hooks to the original game, validate heap, CD, RNG, renderer dispatch and SHELL. Rebuild from clean generated output. Require the clear loop to terminate, shell load and responsive menu input. Re-estimate if core hooks diverge.
3. **4–10 days for first playable match and stabilization.** Validate LOAD and Oil Fields, trace vehicle construction, physics, weapons, event callbacks, results and return to menu. Then check the three shifting DLLs and remaining arenas independently.
4. **3–7 more days for broader regression.** Exercise all retail arenas, saves, controllers, audio, multiplayer and loose-media parity. Preserve state traces and a build manifest. Defer visual changes until baseline acceptance.

Total rough range **11–26 engineering days** through initial regression. The largest uncertainty is indirect dispatch and global state in poorly exported code. A successful menu alone will not settle that risk. No earlier disc is required for the proposed next milestone.

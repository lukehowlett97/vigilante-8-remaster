"""Read-only V8 reference disc screen. Exit 1 for layout or code mismatch."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from prepare_loose_media import DataTrack, add_music_sources, catalog_files, parse_cue

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "tools/recompone-reference/RecompOne.Runtime/Cdrom/V8LooseManifest.json"
CALL = re.compile(r"^([0-9a-f]{8}):\s+jal\s+0x([0-9a-f]{8})\s*$", re.M | re.I)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cue", type=Path)
    tracks = parse_cue(parser.parse_args().cue.resolve())
    if not tracks or tracks[0]["mode"] != "MODE2/2352" or tracks[0]["startLba"]:
        parser.error("Expected a raw Mode 2 data track starting at LBA 0")
    expected = json.loads(MANIFEST.read_text())
    disc = DataTrack(tracks[0]["file"])
    try:
        volume, files, _ = catalog_files(disc)
        add_music_sources(files, tracks)
        index = {item["path"]: item for item in files}

        def read(name):
            item = index[name]
            return disc.read_extent(item["lba"], item["size"])

        print(volume, read("SYSTEM.CNF").splitlines()[0].decode("ascii"))
        if "SLUS_005.10" not in index:
            print("Missing US executable required by the reference maps")
            return 1
        boot = read("SLUS_005.10")
        for name in ("SLUS_005.10", "HUD/ARMS.EXP"):
            print(name, index[name]["size"], hashlib.sha256(read(name)).hexdigest())
    finally:
        disc.close()

    reference = {item["path"]: item for item in expected["files"]}
    changed = [p for p in index.keys() | reference.keys() if index.get(p) != reference.get(p)]
    toc = [{k: t[k] for k in ("number", "index0Lba", "startLba", "endLba")}
           for t in tracks]
    toc_ok = toc == [{k: t[k] for k in ("number", "index0Lba", "startLba", "endLba")}
                     for t in expected["tracks"]]
    print(f"{len(changed)} file layout differences, {len(toc)} tracks, TOC match={toc_ok}")
    # Compare independently known direct call sites, without emitting any game bytes.
    base = int.from_bytes(boot[24:28], "little")
    sites = {}
    for source in (ROOT / "analysis/SLUS_005.10/mips").glob("*.s"):
        for address, target in CALL.findall(source.read_text(encoding="utf-8")):
            sites[int(address, 16)] = 0x0C000000 | ((int(target, 16) >> 2) & 0x03FFFFFF)
    matches = 0
    for address, instruction in sites.items():
        offset = 2048 + address - base
        if 2048 <= offset <= len(boot) - 4:
            matches += int.from_bytes(boot[offset:offset+4], "little") == instruction
    print(f"Matching main JAL instructions at mapped addresses: {matches}/{len(sites)}")
    if changed or not toc_ok or not sites or matches != len(sites):
        print("Mismatch. Do not use this build as a gameplay baseline.")
        return 1
    print("Screen passed. Overlay code and gameplay still require validation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Read completed run_reference_soak campaigns and check Enhanced render traces."""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path, PureWindowsPath

from run_reference_soak import ARENA_BY_KEY

RETAIL = tuple(k for k, a in ARENA_BY_KEY.items() if a.overlay != 'DREAMLND')


def inspect_run(row, text):
    expected = ARENA_BY_KEY[row['arena']].overlay
    atlas = 'terrain/' + expected.lower() + '.exp'
    errors = []
    for marker in ('[Fatal]', 'rejected malformed gameplay OT packet', 'unmapped call'):
        if marker.lower() in text.lower():
            errors.append(marker)
    if not row['passed']:
        errors.append(row['reason'])
    if (not row['overlay_seen'] or not row['audio_ready'] or not row['character_seen']
            or row['framebuffer_changes'] < 2 or row['heartbeats'] < 2
            or row['heap_exhaustion_count']):
        errors.append('incomplete gameplay evidence or heap exhaustion')
    if f'loaded relocated overlay: {expected} ' not in text:
        errors.append('wrong or missing overlay')
    frames = [line for line in text.splitlines() if line.startswith('[BackdropCoverage]')]
    bad = sum(not line.endswith('wrong-side=0 covered=1') for line in frames)
    if bad or not frames:
        errors.append(f'backdrop failures {bad}/{len(frames)}')
    active = set(re.findall(r'active terrain atlas=(\S+)', text))
    lighting = defaultdict(set)
    for name, size, scale, bias, key in re.findall(
            r'\[TerrainAtlasFragment\] hit .*?atlas=(\S+) .*?size=(\S+) .*?'
            r'scale=(\S+) bias=(\S+) indexHash=(\w+)', text):
        active.add(name)
        lighting[size, key].add((scale, bias))
    if active != {atlas}:
        errors.append(f'expected {atlas}, found {sorted(active)}')
    varied = sum(len(values) > 1 for values in lighting.values())
    if not varied:
        errors.append('no repeated native tile under distinct palette transforms')
    hits = set(re.findall(r'\[TexturePack\] vehicle hit key=(\w+)', text))
    misses = set(re.findall(r'\[TexturePack\] vehicle miss key=(\w+)', text))
    if not hits:
        errors.append('no vehicle hits')
    return dict(arena=row['arena'], player=row['player'], mode=row['mode'],
                frames=len(frames), varied_tiles=varied, vehicle_hits=len(hits),
                vehicle_misses=len(misses), errors=errors)


def audit(directories, required):
    results = []
    for directory in directories:
        rows = json.loads((directory / 'summary.json').read_text(encoding='utf-8-sig'))
        for row in rows:
            if row['arena'] not in required:
                continue
            # Saved absolute paths are often Windows paths on a WSL reader.
            paths = [directory / PureWindowsPath(row[k]).name for k in ('stdout_log', 'stderr_log')]
            text = '\n'.join(p.read_text(errors='replace') for p in paths if p.is_file())
            results.append(inspect_run(row, text))
    return dict(runs=results, missing=sorted(set(required) - {r['arena'] for r in results}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directories', type=Path, nargs='+')
    parser.add_argument('--maps', nargs='+', choices=RETAIL, default=RETAIL)
    args = parser.parse_args()
    report = audit(args.directories, args.maps)
    print(json.dumps(report, indent=2))
    raise SystemExit(1 if any(r['errors'] for r in report['runs']) else 2 if report['missing'] else 0)

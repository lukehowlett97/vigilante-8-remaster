"""Index original XOBF groups against the runtime's read-only V8Mesh trace."""
import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from inspect_assets import DataTrack, Model, catalog_files, parse_cue, walk_iff


def vertex_hash(raw):
    """V8Compat.MeshVertexHash includes each signed XYZ triplet's padding."""
    if not raw or len(raw) % 8 or len(raw) > 4096 * 8:
        return 0
    value = 14695981039346656037
    for byte in raw:
        value = ((value ^ byte) * 1099511628211) & 0xffffffffffffffff
    return value


def signature(digest, vertices, polygons, textures):
    return f'{digest:016X}/{vertices}/{polygons}/{textures}'


def index_disc(cue):
    groups = defaultdict(list)
    skipped = []
    disc = DataTrack(parse_cue(cue)[0]['file'])
    try:
        for entry in catalog_files(disc)[1]:
            path = entry['path']
            if not path.endswith('.EXP'):
                continue
            data = disc.read_extent(entry['lba'], entry['size'])
            bank = 0
            for _, _, _, tag, parent, body in walk_iff(data):
                if (tag, parent) != (b'BIN ', b'XOBF'):
                    continue
                for group in Model(body, 'V8').groups():
                    address = f'{path}/bank{bank}/group{group.index}'
                    start = group.vertex_offset
                    digest = vertex_hash(body[start:start + 8 * group.vertex_count])
                    if not digest:
                        skipped.append(address)
                        continue
                    key = signature(digest, group.vertex_count, group.polygon_count,
                                    group.texture_slot_count)
                    groups[key].append(dict(source=address, normals=group.normal_count,
                                            scale_shift=group.scale_shift, extent=group.render_extent))
                bank += 1
    finally:
        disc.close()
    return dict(groups=dict(groups), skipped=skipped)


TRACE = re.compile(r'\[V8Mesh\] mesh=(0x[\da-fA-F]+) .*?vertexCount=(\d+) '
                   r'vertexHash=0x([\da-fA-F]+) polygonCount=(\d+) textureCount=(\d+)')


def match_trace(groups, lines):
    for line in lines:
        if '[V8Mesh]' not in line:
            continue
        match = TRACE.search(line)
        if not match:
            raise ValueError('Unexpected V8Mesh log format')
        address, vertices, digest, polygons, textures = match.groups()
        key = signature(int(digest, 16), int(vertices), int(polygons), int(textures))
        candidates = groups.get(key, [])
        status = 'unique' if len(candidates) == 1 else 'ambiguous' if candidates else 'unknown'
        yield dict(mesh=address, signature=key, status=status,
                   source=candidates[0]['source'] if status == 'unique' else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cue', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--trace', action='append', type=Path, default=[])
    args = parser.parse_args()
    report = index_disc(args.cue)
    groups = report['groups']
    counts = Counter(len(rows) for rows in groups.values())
    print('Indexed groups', sum(k*n for k, n in counts.items()), 'unique', counts[1],
          'ambiguous signatures', len(groups)-counts[1], 'skipped', len(report['skipped']))
    report['traces'] = []
    for path in args.trace:
        with path.open(encoding='utf8', errors='replace') as stream:
            rows = list(match_trace(groups, stream))
        if not rows:
            raise ValueError(f'{path} has no V8Mesh records. Enable RECOMPONE_TRACE_MESHES=1')
        print(path.name, Counter(row['status'] for row in rows))
        report['traces'].append(dict(log=path.name, matches=rows))
    with args.output.open('x', encoding='utf8') as out:
        json.dump(report, out, indent=2, sort_keys=True)


if __name__ == '__main__':
    main()

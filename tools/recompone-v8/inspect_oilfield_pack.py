"""Check a local Classic format-3 pack and stage matching Oil Fields DDS files for a probe."""
import argparse
import base64
import json
import shutil
import struct
from pathlib import Path

from inspect_assets import DataTrack, parse_cue, catalog_files, walk_iff, pack


def clyde_regions(disc, files, manifest):
    """Match authored packet rectangles against installed Classic 4x backings."""
    from inspect_assets import Model

    lookup = {e['key']: e for e in manifest['entries']}
    selected, others = {}, set()
    for path in ('COMMON.EXP', 'SHELL/VEHICLES.EXP'):
        f = next(f for f in files if f['path'] == path)
        data = disc.read_extent(f['lba'], f['size'])
        banks = [body for _, _, _, tag, parent, body in walk_iff(data)
                 if tag == b'BIN ' and parent == b'XOBF']
        for bank, body in enumerate(banks):
            model = Model(body, 'V8')
            images = [pack['decode_texture'](slot) for slot in model.textures()]
            boxes = {(i, 0, 0, img.width, img.height) for i, img in enumerate(images)}
            for group in model.groups():
                for packet in group.packets:
                    if packet.texture_slot is None or len(packet.uv) < 3:
                        continue
                    i = packet.texture_slot & 255
                    if i >= len(images):
                        continue
                    u, v = zip(*packet.uv)
                    right = min(max(u)+1, images[i].width)
                    bottom = min(max(v)+1, images[i].height)
                    if min(u) < right and min(v) < bottom:
                        boxes.add((i, min(u), min(v), right, bottom))
            for i, x, y, right, bottom in sorted(boxes):
                crop = images[i].crop((x, y, right, bottom))
                key = f"{pack['runtime_hash'](crop):016x}"
                if bank != 1:
                    others.add(key)
                    continue
                full_key = f"{pack['runtime_hash'](images[i]):016x}"
                backing = lookup.get(full_key)
                if (not backing or backing['width'] != images[i].width*4
                        or backing['height'] != images[i].height*4):
                    continue
                selected.setdefault(key, dict(key=key, image=backing['image'],
                    x=backing['x']+4*x, y=backing['y']+4*y,
                    width=crop.width*4, height=crop.height*4))
    return [e for k, e in selected.items() if k not in others]


def stage(cue, source, dest, tiles=False, clyde=False):
    manifest = json.loads((source / 'manifest.json').read_text(encoding='utf-8-sig'))
    if manifest['format'] != 3:
        raise ValueError('Expected Classic format 3')
    disc = DataTrack(parse_cue(cue)[0]['file'])
    try:
        files = catalog_files(disc)[1]
        car = clyde_regions(disc, files, manifest) if clyde else []
        file = next(f for f in files if f['path'] == 'TERRAIN/OILFIELD.EXP')
        data = disc.read_extent(file['lba'], file['size'])
    finally:
        disc.close()
    terrain, roads, regions = [], [], []
    for _, size, _, tag, _, payload in walk_iff(data):
        if tag == b'XBMP':
            image = pack['decode_tim_image'](payload, 'Oil Fields')
            if payload[4] != 9 or payload[16:20] != bytes.fromhex('00010100'):
                raise ValueError('Expected single 256-color CLUT')
            palette = list(struct.unpack_from('<256H', payload, 20))
            indices = payload[20 + int.from_bytes(payload[8:12], 'little'):]
            for entry in manifest['terrainAtlases']:
                if (entry['width'], entry['height']) != image.size or entry['depth'] != 1:
                    continue
                old = base64.b64decode(entry['indices'], validate=True)
                colors = [int(v, 16) for v in entry['palette']]
                # Equality includes the high STP bit. Index order differs across discs.
                if (len(old) == len(indices) == image.width * image.height
                        and all(palette[a] == colors[b] for a, b in zip(indices, old))):
                    if tiles:
                        # Original terrain may bypass the TerrainRoute atlas resolver.
                        # Match complete unshaded cells only. Other CLUTs stay stock.
                        for y in range(0, image.height, 48):
                            for x in range(0, image.width, 48):
                                tile = image.crop((x, y, x+48, y+48))
                                regions.append(dict(key=f"{pack['runtime_hash'](tile):016x}",
                                                    image=entry['image'], x=x*4, y=y*4,
                                                    width=192, height=192))
                    index_hash = pack['byte_hash'](indices, *image.size)
                    print(entry['name'], entry['indexHash'], '->', f'{index_hash:016x}')
                    x, y = struct.unpack_from('<HH', payload, len(payload)-len(indices)-8)
                    terrain.append(dict(entry, name='terrain/oilfield', imageX=x, imageY=y,
                                        indices=base64.b64encode(indices).decode('ascii'),
                                        palette=[f'{v:04x}' for v in palette],
                                        indexHash=f'{index_hash:016x}'))
        if tag == b'XRTP' and size > 12:
            image = pack['decode_tim_image'](payload[12:], 'Oil Fields road')
            key = f"{pack['runtime_hash'](image):016x}"
            roads.append(next(e for e in manifest['entries'] if e['key'] == key))
    if len(terrain) != 1 or len(roads) != 2:
        raise ValueError('Expected one matching terrain atlas and two road records')
    if tiles and (len(regions) != 36 or len({e['key'] for e in regions + roads}) != 38):
        raise ValueError('Expected 36 distinct cells and two roads')
    if clyde:
        print('Exclusive Clyde regions', len(car))
        if not car or {e['key'] for e in car} & {e['key'] for e in regions + roads}:
            raise ValueError('Missing or ambiguous vehicle keys')
    dest.mkdir(parents=True, exist_ok=False)
    (dest / '.gitignore').write_text('*\n')
    for entry in terrain + roads + car:
        rel = Path(entry['image'])
        if rel.is_absolute() or rel.drive or '..' in rel.parts or rel.suffix.lower() != '.dds':
            raise ValueError(rel)
        path = (source / rel).resolve()
        if not path.is_relative_to(source.resolve()):
            raise ValueError(path)
        with path.open('rb') as stream:
            header = stream.read(128)
        height, width = struct.unpack_from('<II', header, 12)
        if entry in car:
            if (min(entry['x'], entry['y']) < 0 or entry['x'] + entry['width'] > width
                    or entry['y'] + entry['height'] > height):
                raise ValueError('Invalid vehicle backing rectangle')
        elif (width, height) != ((1728, 768) if entry in terrain else (256, 128)):
            raise ValueError(f'Unexpected DDS dimensions for {rel}')
        if (dest / rel).exists():
            continue
        if header[:4] != b'DDS ':
            raise ValueError(f'Unexpected DDS dimensions for {rel}')
        print(rel, width, height)
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest / rel)
    (dest / 'manifest.json').write_text(json.dumps(dict(
        format=3, entries=roads + regions + car, terrainAtlases=terrain)), encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('cue', 'pack', 'output'):
        parser.add_argument(arg, type=Path)
    parser.add_argument('--tiles', action='store_true', help='Also stage exact 48x48 cell matches')
    parser.add_argument('--clyde', action='store_true', help='Stage dedicated Slick Clyde regions')
    args = parser.parse_args()
    stage(args.cue, args.pack, args.output, args.tiles, args.clyde)

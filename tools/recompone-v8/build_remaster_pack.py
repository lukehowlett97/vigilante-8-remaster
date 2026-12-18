"""Compile a local original V8 CUE into a loose format-3 world and vehicle pack."""
import argparse
import base64
import json
import struct
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image, ImageFilter
from inspect_assets import DataTrack, Model, catalog_files, pack, parse_cue, walk_iff


def key(image):
    return f"{pack['runtime_hash'](image):016x}"


def enhance(image):
    # PS1 alpha encodes STP. Filtering premultiplied RGBA would lose opaque RGB.
    size = (image.width * 4, image.height * 4)
    rgb = image.convert('RGB').resize(size, Image.Resampling.LANCZOS)
    rgb = rgb.filter(ImageFilter.UnsharpMask(radius=1.5, percent=80, threshold=4))
    rgb.putalpha(image.getchannel('A').resize(size, Image.Resampling.NEAREST))
    # Preserve the exact zero-word cutout footprint.
    mask = image.convert('RGB').convert('L', (1, 1, 1, 0)).point([255] + [0]*255)
    mask = mask.resize(size, Image.Resampling.NEAREST)
    rgb.paste((0, 0, 0), mask=mask)
    rgb.putalpha(image.getchannel('A').resize(size, Image.Resampling.NEAREST))
    return rgb


def terrain(tim, name, image, candidates):
    if tim[4] != 9 or tim[16:20] != bytes.fromhex('00010100'):
        raise ValueError(f'Unexpected XBMP format in {name}')
    palette = struct.unpack_from('<256H', tim, 20)
    offset = 20 + int.from_bytes(tim[8:12], 'little')
    x, y = struct.unpack_from('<HH', tim, offset - 8)
    indices = tim[offset:]
    if len(indices) != image.width * image.height or image.height != 192 or image.width % 48:
        raise ValueError(f'Unexpected XBMP layout in {name}')
    entry = dict(name=name, width=image.width, height=image.height, imageX=x, imageY=y,
                 depth=1, indices=base64.b64encode(indices).decode('ascii'),
                 palette=[f'{v:04x}' for v in palette],
                 indexHash=f"{pack['byte_hash'](indices, *image.size):016x}")
    for other in candidates:
        if (other['depth'], other['width'], other['height']) != (1, *image.size):
            continue
        colors = [int(v, 16) for v in other['palette']]
        old = base64.b64decode(other['indices'], validate=True)
        if len(old) == len(indices) and all(palette[a] == colors[b] for a, b in zip(indices, old)):
            return entry, other
    return entry, None


def backing(root, record, image):
    if record is None:
        return None
    rel = Path(record['image'])
    path = (root / rel).resolve()
    if not path.is_relative_to(root.resolve()) or path.suffix.lower() != '.dds':
        raise ValueError(rel)
    x, y = record.get('x', 0), record.get('y', 0)
    width, height = 4 * image.width, 4 * image.height
    if 'indexHash' not in record and (record['width'], record['height']) != (width, height):
        return None
    with Image.open(path) as dds:
        if dds.format != 'DDS' or min(x, y) < 0 or x+width > dds.width or y+height > dds.height:
            raise ValueError(f'Invalid backing rectangle in {rel}')
        rgb = dds.crop((x, y, x+width, y+height)).convert('RGB')
    rgb.putalpha(image.getchannel('A').resize(rgb.size, Image.Resampling.NEAREST))
    return rgb


def regions(model):
    boxes = defaultdict(set)
    for group in model.groups():
        for packet in group.packets:
            if packet.texture_slot is not None and len(packet.uv) >= 3:
                u, v = zip(*packet.uv)
                boxes[packet.texture_slot & 255].add((min(u), min(v), max(u)+1, max(v)+1))
    for slot in model.textures():
        if not slot.supported:
            raise ValueError(f'Unsupported slot {slot.index}')
        yield slot.index, pack['decode_texture'](slot), boxes[slot.index]


def artwork(path, image, folder):
    """Use only authored RGB. The guest texture supplies STP and cutout semantics."""
    with Image.open(path) as png:
        scale, extra = divmod(png.width, image.width)
        allowed = (4,) if folder == 'terrain' else (2, 4, 8)
        if (png.format != 'PNG' or png.is_animated or max(png.size) > 4096 or
                scale not in allowed or extra or png.height != image.height * scale):
            raise ValueError(f'{path}: expected static PNG at {allowed} times {image.size}, max 4096')
        rgb = png.convert('RGB')
    rgb.putalpha(image.getchannel('A').resize(rgb.size, Image.Resampling.NEAREST))
    return rgb


def build(cue, output, classic=None, art=None):
    overrides = {}
    if art is not None:
        if not art.is_dir():
            raise ValueError(f'Missing artwork directory {art}')
        for path in sorted(art.rglob('*')):
            if path.suffix.lower() != '.png' or not path.is_file():
                continue
            name = path.relative_to(art).with_suffix('.dds').as_posix().lower()
            if name in overrides or not path.resolve().is_relative_to(art.resolve()):
                raise ValueError(f'Duplicate or external override {path}')
            overrides[name] = path
        if not overrides:
            raise ValueError(f'No PNGs under {art}')
    old = {}
    if classic:
        old = json.loads((classic / 'manifest.json').read_text(encoding='utf-8-sig'))
        if old['format'] != 3:
            raise ValueError('Expected Classic format 3')
    lookup = {e['key']: e for e in old.get('entries', [])}
    output.mkdir(parents=True, exist_ok=False)
    (output / '.gitignore').write_text('*\n')
    entries, atlases, skipped = {}, [], []
    sources, counts, methods = defaultdict(set), Counter(), {}
    ambiguous, full = set(), set()

    scales = {}

    def save(image, record, folder):
        filename = f'images/{folder}/{key(image)}.dds'
        if filename not in methods:
            target = output / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            if filename in overrides:
                hi = artwork(overrides[filename], image, folder)
                methods[filename] = 'authored'
            else:
                hi = backing(classic, record, image)
                methods[filename] = 'classic' if hi else 'local'
                hi = hi or enhance(image)
            scales[filename] = hi.width // image.width
            hi.save(target, format='DDS')
        return filename

    def add(label, image, boxes=(), folder='world'):
        counts[label] += 1
        identity = key(image)
        filename = save(image, lookup.get(identity), folder)
        scale = scales[filename]
        bounds = (0, 0, *image.size)
        for rect in [bounds, *sorted(boxes - {bounds} if boxes else [])]:
            x, y, r, b = rect
            if not (0 <= x < r <= image.width and 0 <= y < b <= image.height):
                continue
            k = identity if rect == bounds else key(image.crop(rect))
            sources[k].add(label)
            entry = dict(key=k, image=filename, x=scale*x, y=scale*y,
                         width=scale*(r-x), height=scale*(b-y))
            if rect == bounds:
                full.add(k)
                entries[k] = entry
            elif k not in full:
                if entries.setdefault(k, entry) != entry:
                    ambiguous.add(k)

    disc = DataTrack(parse_cue(cue)[0]['file'])
    try:
        for f in catalog_files(disc)[1]:
            path = f['path']
            if path not in ('COMMON.EXP', 'SHELL/VEHICLES.EXP') and not (
                    path.startswith('TERRAIN/') and path.endswith('.EXP')):
                continue
            bank = 0
            for _, size, offset, tag, parent, body in walk_iff(disc.read_extent(f['lba'], f['size'])):
                if tag == b'BIN ' and parent == b'XOBF':
                    for slot, image, boxes in regions(Model(body, 'V8')):
                        add(f'{path}/bank{bank}', image, boxes)
                    bank += 1
                elif tag in (b'XBMP', b'XBGM', b'XRTP'):
                    skip = 12 if tag == b'XRTP' else 0
                    if size <= skip:
                        continue
                    tim = body[skip:]
                    label = path + '/' + tag.decode()
                    if tim[4] == 8 and tim[16:20] == bytes.fromhex('0e000100'):
                        skipped.append([label, offset, 'short palette'])
                        continue
                    image = pack['decode_tim_image'](tim, label)
                    if tag == b'XBMP':
                        atlas, record = terrain(tim, path.lower(), image, old.get('terrainAtlases', []))
                        atlas['image'] = save(image, record, 'terrain')
                        atlases.append(atlas)
                        counts[label] += 1
                    else:
                        add(label, image, folder='route' if tag == b'XRTP' else 'sky')
    finally:
        disc.close()
    for k in ambiguous - full:
        del entries[k]
    if len(atlases) != 10:
        raise ValueError('Expected ten retail terrain atlases')
    unused = sorted(overrides.keys() - methods.keys())
    if unused:
        raise ValueError(f'Unrecognized artwork paths (first five): {unused[:5]}')
    manifest = dict(format=3, indexedGround=True, worldTrueColor=True, terrainAtlases=atlases,
                    entries=list(entries.values()), sources={k: sorted(sources[k]) for k in entries})
    report = dict(records=counts, skipped=skipped, methods=methods, scales=scales, ambiguous=sorted(ambiguous-full))
    for filename, data in [('report', report), ('manifest', manifest)]:
        (output / (filename + '.json')).write_text(json.dumps(data, sort_keys=True), encoding='utf8')
    print(sum(counts.values()), 'records,', len(entries), 'regions,', len(atlases), 'atlases,',
          len(ambiguous-full), 'ambiguous crops omitted,', len(skipped), 'skipped,', Counter(methods.values()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cue', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--classic', type=Path, help='Optional local format-3 donor pack')
    parser.add_argument('--art', type=Path, help='PNG overrides mirroring images/<folder>/<key>.dds')
    build(**vars(parser.parse_args()))

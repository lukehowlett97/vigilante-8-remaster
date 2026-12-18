"""Read-only PS1 V8 CUE texture inventory. Requires Pillow. No game files in Git."""
import argparse
import hashlib
import json
import runpy
import sys
import struct
import subprocess
from io import BytesIO
from PIL import Image
from collections import Counter, defaultdict
from pathlib import Path

from prepare_loose_media import DataTrack, parse_cue, catalog_files

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
from terrain_runtime_decode import walk_iff
from extract_v8_shell_backplates import is_mdec_record, one_frame_avi, records
from blender_addons.vigilante8_vehicle_tools.xobf import Model

# Share color expansion, STP convention and region hashing with RecompOne.
pack = runpy.run_path(str(TOOLS / 'recompone-v8-2/build_texture_pack.py'))


def decode_mdec(frame, ffmpeg):
    if not is_mdec_record(frame):
        raise ValueError('Invalid MDEC v2 header')
    width, height = struct.unpack_from('<HH', frame)
    avi = one_frame_avi(width, height, frame[4:])
    png = subprocess.run([ffmpeg, '-v', 'error', '-c:v', 'mdec', '-i', 'pipe:0',
                          '-frames:v', '1', '-f', 'image2pipe', '-c:v', 'png', 'pipe:1'],
                         input=avi, stdout=subprocess.PIPE, check=True).stdout
    with Image.open(BytesIO(png)) as image:
        if image.size != (width, height):
            raise ValueError('MDEC dimension mismatch')
        return image.convert('RGB')


def scan(cue, dialect, emit, ffmpeg=None):
    geometry = []
    disc = DataTrack(parse_cue(cue)[0]['file'])
    try:
        files = catalog_files(disc)[1]
        for entry in files:
            path = entry['path']
            shell = dialect == 'V8' and path in (
                'SHELL/OPTIONS.BIN', 'SHELL/CURSOR.BIN', 'SHELL/LOCATNS.BIN')
            if ffmpeg and path.endswith(('.TBL', '.BSD')):
                data = disc.read_extent(entry['lba'], entry['size'])
                table = path.endswith('.TBL')
                for slot, frame in enumerate(records(data) if table else [data]):
                    if is_mdec_record(frame):
                        offset = struct.unpack_from('<I', data, 4 + 4*slot)[0] if table else 0
                        emit(path, 'MDEC', None, slot, offset, None, decode_mdec(frame, ffmpeg), [])
                continue
            if not shell and not path.endswith('.EXP'):
                continue
            data = disc.read_extent(entry['lba'], entry['size'])
            chunks = [(0, len(data), 0, b'BIN ', b'XOBF', data)] if shell else walk_iff(data)
            counts = Counter()
            for _, size, offset, tag, parent, body in chunks:
                if tag == b'BIN ' and parent == b'XOBF':
                    bank = counts['banks']
                    counts['banks'] += 1
                    model = Model(body, dialect)
                    refs = defaultdict(set)
                    for g in model.groups():
                        counts.update(groups=1, vertices=len(g.vertices),
                                      normals=len(g.normals), packets=len(g.packets))
                        for p in g.packets:
                            if p.texture_slot is not None:
                                refs[p.texture_slot & (255 if dialect == 'V8' else 2047)].add(g.index)
                    for slot in model.textures():
                        if not slot.supported:
                            raise ValueError(f'Unsupported {path} bank {bank} slot {slot.index}')
                        emit(path, 'XOBF', bank, slot.index, offset + slot.offset, slot.depth,
                             pack['decode_texture'](slot), sorted(refs[slot.index]))
                elif tag in (b'XBMP', b'XBGM', b'XRTP'):
                    skip = 12 if tag == b'XRTP' else 0
                    if tag == b'XBGM' and dialect == 'V8_2':
                        skip = 4  # sequel background vertical offset
                    if size <= skip:
                        continue
                    tim = body[skip:]
                    kind = tag.decode()
                    # Two retail road TIMs use index 14 with only 14 entries.
                    # Mark missing colors in previews, exclude from identity matches.
                    missing = 0
                    if tim[4] == 8 and tim[16:20] == bytes.fromhex('0e000100'):
                        if tim[8:12] != bytes.fromhex('28000000'):
                            raise ValueError('Unexpected short CLUT')
                        missing = sum(i >= 14 for b in tim[60:] for i in (b & 15, b >> 4))
                        tim = (tim[:8] + bytes.fromhex('2c000000') + tim[12:16]
                               + bytes.fromhex('1000') + tim[18:48]
                               + bytes.fromhex('1f7c1f7c') + tim[48:])
                    image = pack['decode_tim_image'](tim, path + '/' + kind)
                    emit(path, kind, None, counts[kind], offset + skip, tim[4] & 3, image, [], missing)
                    counts[kind] += 1
                elif tag == b'XLSC':
                    if ffmpeg:
                        emit(path, 'XLSC', None, counts['XLSC'], offset + 4, None,
                             decode_mdec(body[4:], ffmpeg), [])
                    counts['XLSC'] += 1
                elif tag in (b'ZONE', b'OBJ ', b'RSEG', b'JUNC', b'TINF'):
                    counts[tag.decode().strip()] += 1
            geometry.append(dict(path=path, **counts))
    finally:
        disc.close()
    return geometry


def identity(image):
    return hashlib.sha256(f'{image.width}x{image.height}:'.encode() + image.tobytes()).hexdigest()


def export(cue, dest, sequel=None, ffmpeg=None):
    dest.mkdir(parents=True, exist_ok=True)
    if any(dest.iterdir()):
        raise ValueError('Choose a new or empty catalogue folder')
    (dest / '.gitignore').write_text('*\n')
    for folder in ('png', 'stp'):
        (dest / folder).mkdir()
    matches = defaultdict(list)
    if sequel:
        def compare(path, kind, bank, slot, offset, depth, image, groups, missing=0):
            if missing:
                return
            matches[identity(image)].append([path, kind, bank, slot])
        scan(sequel, 'V8_2', compare)
    rows, keys = [], {}

    def save(path, kind, bank, slot, offset, depth, image, groups, missing=0):
        sha = identity(image)
        if sha not in keys:
            keys[sha] = "" if depth is None else f"{pack['runtime_hash'](image):016X}"
            # STP is a PS1 blend flag. Do not treat it as display opacity.
            image.convert('RGB').save(dest / 'png' / (sha + '.png'))
            if depth is not None:
                image.getchannel('A').save(dest / 'stp' / (sha + '.png'))
        rows.append(dict(path=path, kind=kind, bank=bank, slot=slot, offset=offset,
                         bpp='RGB' if depth is None else (4, 8, 16)[depth], width=image.width, height=image.height,
                         groups=groups, sha=sha, key="" if missing else keys[sha], missing=missing,
                         matches=[] if missing else matches.get(sha, [])))

    geometry = scan(cue, 'V8', save, ffmpeg)
    summary = dict(records=len(rows), unique=len(keys), compared=bool(sequel),
                   matched=len({r['sha'] for r in rows if r['matches']}),
                   dimensions=Counter(f"{r['width']}x{r['height']}" for r in rows),
                   geometry=geometry, textures=rows)
    (dest / 'inventory.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    page = Path(__file__).with_name('catalogue.html').read_text(encoding='utf-8')
    (dest / 'index.html').write_text(page.replace('/*DATA*/', json.dumps(rows).replace('<', r'\u003c')),
                                     encoding='utf-8')
    print(len(rows), 'records,', len(keys), 'unique.', dest / 'index.html')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cue', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--compare', type=Path, help='Optional local PS1 2nd Offense CUE')
    parser.add_argument('--ffmpeg', help='FFmpeg executable for MDEC v2 loading cards and backplates')
    args = parser.parse_args()
    export(args.cue, args.output, args.compare, args.ffmpeg)

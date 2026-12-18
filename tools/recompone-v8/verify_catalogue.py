"""Round-trip the exported RGB + STP planes and verify embedded catalogue metadata."""
import argparse
import json
from pathlib import Path
from PIL import Image
from inspect_assets import identity, pack


def verify(root):
    doc = json.loads((root / 'inventory.json').read_text(encoding='utf-8'))
    page = (root / 'index.html').read_text(encoding='utf-8')
    rows = doc['textures']
    embedded = json.JSONDecoder().raw_decode(page.split('const rows=', 1)[1])[0]
    if embedded != rows or len(rows) != doc['records']:
        raise ValueError('Catalogue and inventory differ')
    seen = set()
    for r in rows:
        sha = r['sha']
        if sha in seen:
            continue
        seen.add(sha)
        with Image.open(root / 'png' / (sha + '.png')) as image:
            if image.size != (r['width'], r['height']):
                raise ValueError(sha)
            if r['bpp'] != 'RGB':
                with Image.open(root / 'stp' / (sha + '.png')) as mask:
                    if any(mask.histogram()[1:255]):
                        raise ValueError('Unexpected STP values')
                    image.putalpha(mask)
                if r['key'] and pack['runtime_hash'](image) != int(r['key'], 16):
                    raise ValueError('RecompOne key mismatch')
            if identity(image) != sha:
                raise ValueError('PNG data mismatch')
    if len(seen) != doc['unique']:
        raise ValueError('Incorrect distinct image count')
    print(f'Validated {len(rows)} records and {len(seen)} distinct PNG exports')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('catalogue', type=Path)
    verify(parser.parse_args().catalogue)

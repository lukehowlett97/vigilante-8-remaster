"""Extract only vertex inputs for the optional local ClydeContract integration test."""
import argparse
import struct
from pathlib import Path

from inspect_assets import DataTrack, Model, catalog_files, parse_cue, walk_iff


def extract(cue, output):
    disc = DataTrack(parse_cue(cue)[0]['file'])
    try:
        entry = next(e for e in catalog_files(disc)[1] if e['path'] == 'COMMON.EXP')
        data = disc.read_extent(entry['lba'], entry['size'])
        banks = [Model(body, 'V8') for _, _, _, tag, parent, body in walk_iff(data)
                 if (tag, parent) == (b'BIN ', b'XOBF')]
        with output.open('xb') as stream:
            for bank, groups in [(1, (3, 8, 10, 12, 4, 9, 11, 13, 2, 7)),
                                 (2, (0, 6, 8, 1, 7, 9, 12)), (13, range(10))]:
                model = banks[bank]
                for i in groups:
                    group = model.group(i)
                    start = group.vertex_offset
                    part = {1: i, 2: {0:30, 6:31, 8:32}.get(i, 50+i), 13:i+100}[bank]
                    stream.write(struct.pack('<ii', part, group.vertex_count))
                    stream.write(model.data[start:start+8*group.vertex_count])
    finally:
        disc.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cue', type=Path)
    parser.add_argument('output', type=Path)
    extract(**vars(parser.parse_args()))

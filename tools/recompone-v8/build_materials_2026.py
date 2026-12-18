"""Bake the 2026 material pass into a separate local Rev 1 format-3 pack."""
import argparse
import json
import re
import shutil
import struct
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def ramp(x, low, high):
    t = np.clip((x - low) / (high - low), 0, 1)
    return t*t*(3 - 2*t)


def field(rng, shape, width, height):
    """Periodic cubic noise. Sample an extra border to wrap the interpolation."""
    h, w = shape
    rows, cols = max(2, round(h/height)), max(2, round(w/width))
    grid = rng.standard_normal((rows, cols), dtype=np.float32)
    source = Image.fromarray(np.pad(grid, 2, mode='wrap'))
    return np.asarray(source.resize((w, h), Image.Resampling.BICUBIC,
                                    box=(2, 2, cols+2, rows+2)))


def blur(luma, radius):
    return np.asarray(Image.fromarray(luma.astype('uint8')).filter(
        ImageFilter.GaussianBlur(radius)), dtype=np.float32)


def sky(rgb, y, rng, night):
    h, w = y.shape
    altitude = 1 - np.arange(h, dtype=np.float32)[:, None] / h
    # Keep the silhouette and the lower haze band of the painted horizon.
    fade = ramp(altitude, .32, .65)
    if night:
        stars = rng.random(y.shape) < .0018
        light = stars * rng.uniform(48, 190, y.shape).astype('f')
        rgb += (light * fade)[..., None]
        rgb += fade[..., None] * np.array([3, 6, 15], 'f')
        return
    density = sum(.60**i * field(rng, y.shape, w/9/2**i, h/7/2**i)
                  for i in range(6))
    # Model sunlit cloud rims from optical depth along a slanted light ray.
    cover = ramp(density, -.4, 1.4)
    upstream = np.roll(np.pad(cover, ((8, 0), (0, 0)), mode='edge')[:-8], 5, 1)
    edge = cover - upstream
    exposure = fade * ramp(y, 10, 70)
    light = (24*edge + 14*cover - 7 + 1.8*density) * exposure
    rgb += light[..., None]
    rgb += (exposure*(1-cover))[..., None] * np.array([-10, 0, 13], 'f')
    rgb += (exposure*np.maximum(edge, 0))[..., None] * np.array([14, 6, 0], 'f')


def ground(rgb, y, rng, route):
    r, g, b = rgb.transpose(2, 0, 1)
    grain = rng.standard_normal(y.shape, dtype=np.float32)
    grit = field(rng, y.shape, 2.5, 2)
    clumps = field(rng, y.shape, 13, 10)
    # Small aggregate with a directional highlight and a shadow on the lee side.
    stones = ramp(grit + .35*clumps, .78, 1.65)
    relief = stones - np.roll(stones, (1, 1), (0, 1))
    detail = 5*grain + 6*grit + 4*clumps + 30*relief
    if not route:
        grass = ramp(g - (r+b)*.5, 6, 30) * ramp(g-b, 7, 27)
        snow = ramp(y, 175, 234)*ramp(b-r, -26, -3)
        blades = field(rng, y.shape, 1.1, 5)
        detail += grass*(16*blades + 5*clumps)
        detail = detail*(1-.83*snow) + snow*(2*grain + 3*clumps)
        rgb[..., 1] += grass * blades * 5
        rgb[..., 0] -= snow * (3 + 2*clumps)
    # Attenuate detail before the boundary of each 24-texel quadrant.
    yy, xx = np.ogrid[:y.shape[0], :y.shape[1]]
    cell = 96
    center = (cell - 1) / 2
    edge = center - np.maximum(abs(xx % cell - center), abs(yy % cell - center))
    strength = .7 if route else .45 + .55*ramp(edge.astype('f'), 0, 6)
    rgb += (strength * detail * ramp(y, 0, 52))[..., None]


def bake(pixels, kind, seed, night=False):
    rng = np.random.default_rng(seed)
    rgb = pixels[..., :3].astype('f')
    y = rgb[..., 0]*.25 + rgb[..., 1]*.625 + rgb[..., 2]*.125
    # Bounded local contrast keeps painted lettering and dark trim readable.
    contrast = np.clip(.42*(y-blur(y, 2)) + .24*(y-blur(y, 8)), -16, 16)
    rgb += contrast[..., None] + .09*(rgb-y[..., None])
    if kind == 'sky':
        sky(rgb, y, rng, night)
    elif kind in ('route', 'terrain'):
        ground(rgb, y, rng, kind == 'route')
    elif kind == 'vehicle':
        # Restrict clear-coat highlights to existing painted contours.
        soft = blur(y, 1.5)
        slope = np.diff(soft, axis=0, prepend=soft[:1])
        rgb += (np.clip(slope, 0, 24)*.55*ramp(y, 50, 190))[..., None]
    result = pixels.copy()
    result[..., :3] = np.clip(rgb+.5, 0, 255).astype('uint8')
    # Preserve both black cutouts and non-black coverage. Alpha encodes STP.
    changed = (y > 0) != result[..., :3].any(axis=2)
    result[changed] = pixels[changed]
    return result


def build(source, output):
    manifest = json.loads((source/'manifest.json').read_text())
    report = json.loads((source/'report.json').read_text())
    if manifest['format'] != 3 or 'materials2026' in report:
        raise ValueError('Expected an untreated format-3 pack')
    output.mkdir(parents=True, exist_ok=False)
    (output/'.gitignore').write_text('*\n')
    counts = Counter()
    for name, method in report['methods'].items():
        match = re.fullmatch(r'images/(sky|terrain|route|world)/([0-9a-f]{16})\.dds', name)
        if not match:
            raise ValueError(name)
        kind, key = match.groups()
        labels = manifest['sources'].get(key, [])
        # Banks 0 through 12 are bodies. Keep wheels and effects separate.
        if kind == 'world' and any(re.fullmatch(
                r'(?:SHELL/VEHICLES|COMMON)\.EXP/bank(?:[0-9]|1[0-2])', s) for s in labels):
            kind = 'vehicle'
        target = output/name
        target.parent.mkdir(parents=True, exist_ok=True)
        if method == 'authored':
            shutil.copyfile(source/name, target)
            counts['authored'] += 1
            continue
        # Pillow's uncompressed DDS layout. Preserve the original header verbatim.
        data = (source/name).read_bytes()
        h, w = struct.unpack_from('<II', data, 12)
        if (data[:4] != b'DDS ' or len(data) != 128+w*h*4 or
                struct.unpack_from('<6I', data, 84) != (0, 32, 0xff0000, 0xff00, 255, 0xff000000)):
            raise ValueError(f'Expected single-level BGRA8 DDS in {name}')
        pixels = np.frombuffer(data, 'u1', offset=128).reshape(h, w, 4)
        rgba = pixels[..., [2, 1, 0, 3]]
        night = any('CASNOCTY.EXP/XBGM' in s for s in labels)
        result = bake(rgba, kind, int(key, 16), night)
        target.write_bytes(data[:128] + result[..., [2, 1, 0, 3]].tobytes())
        counts[kind] += 1
    report['materials2026'] = counts
    (output/'report.json').write_text(json.dumps(report, sort_keys=True))
    shutil.copyfile(source/'manifest.json', output/'manifest.json')
    print(counts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    build(**vars(parser.parse_args()))

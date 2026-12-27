"""Bake four periodic 2K surface relief channels. No disc or game assets required."""
import argparse
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates


def bake(size=2048):
    rng = np.random.default_rng(2026)
    y, x = np.indices((size, size), dtype=np.float32)

    def normal(a):
        return (a - a.mean()) / max(float(a.std()), 1e-6)

    def noise(stride, stretch=1):
        # Wrap at the lattice boundary, including interpolated derivatives.
        h, w = max(4, size//stride), max(4, size//(stride*stretch))
        a = rng.standard_normal((h,w), dtype=np.float32)
        return normal(map_coordinates(a, (y*(h/size),x*(w/size)), mode='grid-wrap'))

    def blur(a, radius):
        return gaussian_filter(a, radius, mode='wrap')

    def shade(a):
        return normal(np.roll(a,1,1)-np.roll(a,-1,1)+.65*(np.roll(a,1,0)-np.roll(a,-1,0)))

    result = np.empty((size,size,4), dtype=np.uint8)
    def channel(i, values):
        result[:,:,i] = np.clip(128 + values,0,255).astype('u1')

    grain, grit, clumps = noise(1), noise(3), noise(11)
    broad = noise(80)*.72 + noise(24)*.28
    # Fractured soil with individually lit stones in clusters.
    stones = np.clip((noise(8)+.37*grit+.28*broad-1.04)*1.6,0,1)
    lip = blur(stones,1.1)
    channel(0,grain*19+grit*19+clumps*12+shade(lip)*29+lip*14+broad*12)
    # Warped cellular edges with intermittent hairline cracks and a pale lip.
    a = (x + noise(40)*12 + noise(9)*3 + grit*1.4)/256
    b = (y + noise(52)*11 + noise(8)*3 + noise(3)*1.4)/256
    seeds = rng.uniform(.14,.86,(size//256,size//256,2)).astype('f')
    ix, iy = np.floor(a).astype('i'), np.floor(b).astype('i')
    first, second = np.full_like(x,9), np.full_like(x,9)
    for dy in (-1,0,1):
        for dx in (-1,0,1):
            sx, sy = seeds[(iy+dy)%len(seeds),(ix+dx)%len(seeds)].transpose(2,0,1)
            d = (a-ix-dx-sx)**2 + (b-iy-dy-sy)**2
            second = np.minimum(second,np.maximum(first,d))
            first = np.minimum(first,d)
    gap = (np.sqrt(second)-np.sqrt(first))*256
    fissure = np.clip(2.5-gap,0,1)*np.clip(.45+broad*.94,0,1)
    channel(1,grain*31+grit*14+clumps*7+broad*6-100*fissure+27*blur(fissure,2))
    # Wind-scoured snow with soft packed ridges and fine ice crystals.
    drift = noise(14,6)+noise(33,4)*.7+noise(3,3)*.22
    channel(2,shade(blur(drift,2))*22+drift*9+broad*10+grain*13+grit*7)
    # Wind ripples for sand, broken by uneven erosion.
    wave = np.sin(y*np.float32(2*np.pi*round(size/49)/size)+noise(64)*1.6+broad*.85)
    channel(3,wave*(18+7*clumps)+broad*13+grain*17+grit*9+shade(blur(wave,2))*10)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--preview', type=Path, help='Optional PNG of all four channels (requires Pillow)')
    args = parser.parse_args()
    data = bake()
    print('Channel contrast',data.std(axis=(0,1)).round(2))
    args.output.write_bytes(data.tobytes())
    if args.preview:
        from PIL import Image
        top = np.hstack((data[:,:,0], data[:,:,1]))
        bottom = np.hstack((data[:,:,2], data[:,:,3]))
        Image.fromarray(np.vstack((top, bottom))).save(args.preview)

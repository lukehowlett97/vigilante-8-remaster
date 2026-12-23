"""Build one self-contained comparison page from two ClydeContract runs."""
import argparse
import base64
import io
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter
from render_clyde import frames


def studio(frame, index):
    # Project a soft footprint onto the turntable floor with the fixture lens.
    # The floor is for the studio only and never enters the game.
    angle = index * math.tau / 36
    def project(x, z):
        u = x*math.cos(angle) + z*math.sin(angle)
        v = z*math.cos(angle) - x*math.sin(angle)
        k = 1750 / (645 + v*math.cos(.22) + 68*math.sin(.22))
        return 640 + u*k, 360 + (68*math.cos(.22) - v*math.sin(.22))*k

    mask = Image.new('L', frame.size)
    draw = ImageDraw.Draw(mask)
    draw.polygon([project(x,z) for x,z in [(-81,-158),(81,-158),(81,148),(-81,148)]], 165)
    mask = mask.filter(ImageFilter.GaussianBlur(21))
    draw = ImageDraw.Draw(mask)
    for x in (-74,74):
        for z in (-98,97):
            a,b = project(x,z)
            draw.ellipse((a-56,b-12,a+56,b+12),235)
    floor = Image.new('RGBA',frame.size,(4,9,14))
    floor.putalpha(mask.filter(ImageFilter.GaussianBlur(7)))
    floor.alpha_composite(frame)
    return floor


def encode(source):
    pictures = []
    for index,(frame,count) in enumerate(frames(source)):
        buf = io.BytesIO()
        studio(frame,index).save(buf,'WEBP',quality=93,method=3)
        pictures.append(base64.b64encode(buf.getvalue()).decode('ascii'))
    return dict(triangles=count, frames=pictures)


def build(before, after, output):
    models = [encode(before),encode(after)]
    if models[0]['frames'] == models[1]['frames']:
        raise ValueError('Identical models. Enable RECOMPONE_RALLY_2026 for the second run.')
    html = Path(__file__).with_suffix('.html').read_text(encoding='utf8')
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(html.replace('__MODELS__',json.dumps(models)),encoding='utf8')


def generate(output):
    project = Path(__file__).resolve().parent/'tests'/'ClydeContract'
    subprocess.run(['dotnet','build',str(project),'-c','Release'],check=True)
    dll = project/'bin'/'Release'/'net10.0'/'ClydeContract.dll'
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for mode in ('0','1'):
            env = dict(os.environ,RECOMPONE_RALLY_2026=mode)
            subprocess.run(['dotnet',str(dll)],cwd=root,env=env,check=True)
            (root/'clyde.bin').rename(root/f'model{mode}.bin')
        build(root/'model0.bin',root/'model1.bin',output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--models',nargs=2,type=Path,metavar=('BEFORE','AFTER'),
                        help='Use existing ClydeContract dumps and skip the .NET build')
    args = parser.parse_args()
    if args.models:
        build(*args.models,args.output)
    else:
        generate(args.output)

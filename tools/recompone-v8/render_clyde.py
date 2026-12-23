"""Render the ClydeContract triangle dump on Mesa EGL. No game or disc required."""
import argparse
import os
import struct
from pathlib import Path

import moderngl
from PIL import Image


def frames(source):
    os.environ['LIBGL_ALWAYS_SOFTWARE'] = '1'
    ctx = moderngl.create_standalone_context(backend='egl')
    program = ctx.program(vertex_shader="""#version 330
        in vec3 p;
        in vec4 color;
        out vec3 rgb;
        void main(){
            gl_Position=vec4(p.x/640.-1.,1.-p.y/360.,1.-500./p.z,1.)*p.z;
            rgb=color.rgb;
        }""", fragment_shader="""#version 330
        in vec3 rgb;
        out vec4 frag;
        void main(){ frag=vec4(rgb,1.); }""")
    fb = ctx.simple_framebuffer((2560,1440))
    fb.use()
    ctx.enable(moderngl.DEPTH_TEST)
    with source.open('rb') as f:
        vertices, = struct.unpack('<I', f.read(4))
        if source.stat().st_size != 4+vertices*16*36:
            raise ValueError('Expected exactly 36 frames')
        vbo = ctx.buffer(reserve=vertices*16)
        vao = ctx.vertex_array(program, [(vbo, '3f 4f1', 'p', 'color')])
        for i in range(36):
            vbo.write(f.read(vertices*16))
            fb.clear(0,0,0,0)
            vao.render()
            frame = Image.frombytes('RGBA', fb.size, fb.read(components=4), 'raw', 'RGBA', 0, -1)
            frame = frame.resize((1280,720), Image.Resampling.LANCZOS)
            yield frame, vertices//3
    ctx.release()


def build(source, out):
    out.mkdir(exist_ok=True, parents=True)
    for i,(frame,_) in enumerate(frames(source)):
        bg=Image.new('RGB',frame.size,(51,60,71))
        bg.paste(frame,mask=frame.getchannel('A'))
        bg.save(out/f'{i}.png')
    (out/'index.html').write_text("""<!DOCTYPE html><html lang="en">
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Clydesdale • Phase 1</title>
<style>
body{background:#181c22;color:white;margin:3vw auto;width:min(94%,1200px);font:16px system-ui}
header,nav{display:flex;gap:12px;align-items:center;flex-wrap:wrap}header{justify-content:space-between}
b{color:#fac789;letter-spacing:2px;font-size:13px}img{width:100%;touch-action:pan-y;cursor:grab}
input{flex:1;min-width:120px;accent-color:#fac789}nav{margin:15px 0}
button{color:white;background:#353e49;border:0;padding:10px 18px;cursor:pointer}p{color:#bdd0dd}
</style>
<header><h1>’70 Clydesdale</h1><b>PHASE 1 · OFFLINE MODEL</b></header>
<img alt="Vehicle turntable" src="5.png" draggable="false">
<nav><button data-i="0">Rear</button><button data-i="9">Side</button>
<button data-i="18">Front</button><input aria-label="Rotation" type="range" min="0" max="35" value="5">
<output>50°</output></nav>
<p>Drag across the vehicle to rotate. This fixture uses sample wheels, a studio background and the
runtime model’s vertex lighting. It omits the game’s fog, effects, damage and weapons.</p>
<script>
const image=document.querySelector('img'),bar=document.querySelector('input');
function turn(i){i=(Math.round(i)%36+36)%36;bar.value=i;image.src=i+'.png';
document.querySelector('output').value=i*10+'°'}
bar.oninput=()=>turn(+bar.value);
document.querySelectorAll('button').forEach(b=>b.onclick=()=>turn(+b.dataset.i));
let x,start;
image.onpointerdown=e=>{x=e.clientX;start=+bar.value;image.setPointerCapture(e.pointerId)};
image.onpointermove=e=>{if(image.hasPointerCapture(e.pointerId))turn(start+(e.clientX-x)*36/image.width)};
</script></html>""",encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('out', type=Path)
    build(**vars(parser.parse_args()))

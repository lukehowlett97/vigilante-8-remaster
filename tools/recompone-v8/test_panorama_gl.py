"""CPU-only GLSL regressions for sky, world textures and terrain. Requires ModernGL and Mesa EGL."""
import os
import struct
import unittest
from pathlib import Path

import moderngl

SHADERS = (Path(__file__).resolve().parents[1] /
           'recompone-reference/RecompOne.Runtime/Gpu/Enhanced/GlShaders.cs')
WIDTH = 384


class PanoramaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ['LIBGL_ALWAYS_SOFTWARE'] = '1'
        os.environ['LP_NUM_THREADS'] = '1'
        cls.ctx = moderngl.create_standalone_context(backend='egl')
        source = SHADERS.read_text()

        def shader(name):
            return source.split('const string ' + name + ' = """', 1)[1].split('"""', 1)[0]

        cls.program = cls.ctx.program(vertex_shader=shader('PrimVs'), fragment_shader=shader('PrimFs'))
        cls.frame = cls.ctx.simple_framebuffer((WIDTH, 1))
        cls.frame.use()
        strip = bytes(channel for x in range(256) for channel in (x, 255-x, 80, 255))
        cls.native = cls.ctx.texture((256, 1), 4, strip)
        cls.native.use(0)
        cls.atlas = cls.ctx.texture((1024, 1), 4, bytes(
            channel for x in range(1024) for channel in (80, x//4, 255-x//4, 255)))
        cls.atlas.use(1)
        for name, value in dict(uFbInv=(2/WIDTH, 2), uTexWindow=(255, 255, 0, 0), uScale=1,
                                uReplacementAtlas=1, uReplacementAtlasSize=(1024, 1)).items():
            cls.program[name].value = value

    def draw(self, wrap, replacement, smooth, *, true_color=0, world=0, mip=False,
             mipmaps=0, modulation=128, bias=0.0, oil=False, lights=False, road=False, ground_hd=False):
        self.program['uTrueColor'].value = true_color
        if 'uWorldTrueColor' in self.program:
            self.program['uWorldTrueColor'].value = world
        self.program['uTextureMipmaps'].value = mipmaps
        mip_rect = (0, 0, 8, 8) if mip else (0, 0, 0, 0)
        self.program['uTextureSmoothing'].value = smooth
        flags = 0x100 | (wrap << 25) | (oil << 26) | (lights << 29) | (road << 30) | (-int(ground_hd) << 31)
        rect = (0, 0, 1024, 1) if replacement else (0, 0, 0, 0)
        vertices = b''.join(struct.pack('=2f3i26f', x, y, modulation * 0x010101, 0, flags,
                                        x-64, 0, 1, 100, 0.5, 0, 0, 0, 0, 0, 255, 0,
                                        *rect, 1, 1, 1, bias, 0, 0, *mip_rect)
                            for x, y in [(0, 0), (WIDTH, 0), (0, 1), (WIDTH, 1)])
        buf = self.ctx.buffer(vertices)
        vao = self.ctx.vertex_array(self.program, [(buf, '2f 3i 4f 4f 4f 4f 3f 3f 4f',
            'inPos', 'inPacketWords', 'inUvWDepth', 'inRasterBary', 'inUvBounds',
            'inReplacementRect', 'inReplacementScale', 'inReplacementBias', 'inTerrainMipRect')])
        self.frame.clear()
        vao.render(moderngl.TRIANGLE_STRIP)
        result = self.frame.read(components=3)
        vao.release()
        buf.release()
        return [result[i:i+3] for i in range(0, len(result), 3)]

    def test_world_color(self):
        def ramp(**options):
            return self.draw(False, True, 0, true_color=1, **options)[64:320]

        self.assertEqual(len({p[1] for p in ramp()}), 32)
        improved = ramp(world=1)
        self.assertGreater(len({p[1] for p in improved}), 240)
        self.assertEqual(improved[100][0], 80)
        self.assertEqual(ramp(world=1, modulation=64)[100][0], 40)
        self.assertEqual(self.draw(False, False, 0, true_color=1),
                         self.draw(False, False, 0, true_color=1, world=1))
        self.assertEqual(self.draw(False, True, 0), self.draw(False, True, 0, world=1))

    def test_ground_mip(self):
        # Different solid colors distinguish the dedicated tile atlas from
        # the ordinary DDS. No road material flag is present.
        terrain = self.ctx.texture((8, 8), 4, bytes((40, 60, 180, 255))*64)
        terrain.build_mipmaps()
        terrain.use(2)
        self.program['uTerrainMipAtlas'].value = 2
        self.program['uTerrainMipAtlasSize'].value = (8, 8)
        def pixel(**options):
            return self.draw(False, True, 0, true_color=1, world=1, **options)[128]
        self.assertEqual(pixel(mip=True), pixel(mipmaps=1))
        self.assertEqual(pixel(mip=True, mipmaps=1), bytes((40, 60, 180)))
        self.assertEqual(pixel(mip=True, mipmaps=1, bias=10/255), bytes((50, 60, 180)))
        self.assertEqual(pixel(oil=True), pixel())
        ground = pixel(mip=True, mipmaps=1, oil=True)
        self.assertGreater(ground[0], 40)
        self.program['uEnhancedShadows'].value = 1
        self.program['uOilContact'].write(struct.pack('=64f', 0, 0, 0, 10, *([0]*60)))
        self.program['uOilContacts'].value = 1
        self.assertLess(pixel(mip=True, mipmaps=1, oil=True)[0], ground[0])
        self.assertEqual(pixel(mip=True, mipmaps=1), bytes((40, 60, 180)))
        self.program['uOilContacts'].value = 0
        self.program['uEnhancedShadows'].value = 0
        # Put the receiver at a known car-local offset via the translation column.
        def light(x, y, z):
            for axis, value in zip('XYZ', (x,y,z)):
                self.program['uCar'+axis].value = (0,0,0,value)
            return pixel(lights=True, mip=True, mipmaps=1)
        unlit = pixel(mip=True, mipmaps=1)
        self.assertEqual(light(0,0,0), unlit)
        self.assertGreater(light(70,14,471)[0], unlit[0])
        self.assertEqual(light(-70,14,471), light(70,14,471))
        self.assertEqual(pixel(lights=True), pixel())
        self.assertGreater(pixel(road=True)[0], pixel()[0])
        self.assertEqual(pixel(mip=True, mipmaps=1), unlit)
        self.assertEqual(light(600,14,471), unlit)
        self.assertEqual(light(70,14,2200), unlit)
        tail = light(52,10,-185)
        self.assertGreater(tail[0]-unlit[0], tail[1]-unlit[1])
        self.program['uLamp'].write(struct.pack('=16f',0,0,0,400,*([0]*12)))
        self.program['uLampCount'].value = 1
        self.assertGreater(light(0,0,0)[0], unlit[0])
        self.program['uLampCount'].value = 0
        # Isolate ground selection from the original diffuse and lighting.
        detail = self.ctx.texture((1, 1), 4, bytes((255, 0, 0, 0)))
        detail.use(6)
        self.program['uGroundDetail'].value = 6
        self.program['uOilX'].value = (1,0,0,0)
        self.program['uOilZ'].value = (0,0,1,0)
        plain = pixel()
        self.assertEqual(pixel(ground_hd=True), plain)
        road = pixel(road=True)
        self.program['uGroundProfile'].value = 1
        self.assertEqual(pixel(), plain)
        gravel = pixel(ground_hd=True)
        self.assertGreater(gravel[0], plain[0])
        self.assertNotEqual(pixel(road=True), road)
        self.program['uGroundProfile'].value = 2
        self.assertLess(pixel(ground_hd=True)[0], gravel[0])
        self.program['uGroundProfile'].value = 3
        self.assertLess(pixel(ground_hd=True)[0], gravel[0])
        self.program['uGroundProfile'].value = 0
        detail.release()
        terrain.release()

    def test_edges(self):
        for replacement in (False, True):
            for smooth in (0, 1):
                with self.subTest(replacement=replacement, smooth=smooth):
                    ordinary = self.draw(False, replacement, smooth)
                    sky = self.draw(True, replacement, smooth)
                    self.assertGreater(len(set(ordinary[64:320])), 20)
                    self.assertEqual(len(set(ordinary[321:])), 1)
                    self.assertEqual(ordinary[64:320], sky[64:320])
                    self.assertTrue(sky[:64] == sky[256:320], 'left edge does not repeat')
                    self.assertTrue(sky[320:] == sky[64:128], 'right edge does not repeat')


if __name__ == '__main__':
    unittest.main()

"""CPU-only GLSL regression for extended sky UVs. Requires ModernGL and Mesa EGL."""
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

    def draw(self, wrap, replacement, smooth):
        self.program['uTextureSmoothing'].value = smooth
        flags = 0x100 | (wrap << 25)
        rect = (0, 0, 1024, 1) if replacement else (0, 0, 0, 0)
        vertices = b''.join(struct.pack('=2f3i19f', x, y, 0x808080, 0, flags,
                                        x-64, 0, 1, 100, 0.5, 0, 0, 0, 0, 0, 255, 0,
                                        *rect, 1, 1, 1)
                            for x, y in [(0, 0), (WIDTH, 0), (0, 1), (WIDTH, 1)])
        buf = self.ctx.buffer(vertices)
        vao = self.ctx.vertex_array(self.program, [(buf, '2f 3i 4f 4f 4f 4f 3f',
            'inPos', 'inPacketWords', 'inUvWDepth', 'inRasterBary', 'inUvBounds',
            'inReplacementRect', 'inReplacementScale')])
        self.frame.clear()
        vao.render(moderngl.TRIANGLE_STRIP)
        result = self.frame.read(components=3)
        vao.release()
        buf.release()
        return [result[i:i+3] for i in range(0, len(result), 3)]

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

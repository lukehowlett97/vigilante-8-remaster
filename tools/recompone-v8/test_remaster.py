"""Offline checks for the V8 remaster tools. No game files required."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from build_remaster_pack import artwork, backing, enhance
from check_remaster_soak import audit, inspect_run
from index_rev1_meshes import match_trace, signature, vertex_hash


class MeshTests(unittest.TestCase):
    def test_vertex_layout(self):
        self.assertEqual(vertex_hash(b'abcdefgh'), 0x25DA8C1836A8D66D)
        self.assertNotEqual(vertex_hash(b'abcdefgh'), vertex_hash(b'abcdefg0'))
        for body in [b'', b'bad', bytes(4097*8)]:
            self.assertEqual(vertex_hash(body), 0)

    def test_ambiguity_and_count_mismatch(self):
        line = ('[V8Mesh] mesh=0x80000004 flags=0x0000 packetBytes=16 vertices=0x80001000 '
                'vertexCount=3 vertexHash=0xABCD polygonCount=1 textureCount=2 callerS0=0x00000000')
        key = signature(0xabcd, 3, 1, 2)
        index = {key: [dict(source='first')]}
        self.assertEqual(next(match_trace(index, [line]))['source'], 'first')
        index[key].append(dict(source='second'))
        ambiguous = next(match_trace(index, [line]))
        self.assertEqual(ambiguous['status'], 'ambiguous')
        self.assertIsNone(ambiguous['source'])
        unknown = next(match_trace(index, [line.replace('textureCount=2', 'textureCount=3')]))
        self.assertEqual(unknown['status'], 'unknown')
        self.assertIsNone(unknown['source'])
        with self.assertRaises(ValueError):
            list(match_trace(index, ['[V8Mesh] truncated']))


class PackTests(unittest.TestCase):
    def test_authored_rgb_keeps_native_stp(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'world.png'
            src = Image.new('RGBA', (2, 1))
            src.putdata([(8, 0, 0, 0), (0, 0, 0, 255)])
            for scale in (2, 4, 8):
                Image.new('RGBA', (2*scale, scale), (12, 34, 56, 70)).save(path)
                result = artwork(path, src, 'world')
                self.assertEqual(result.getpixel((0, 0)), (12, 34, 56, 0))
                self.assertEqual(result.getpixel((scale, 0)), (12, 34, 56, 255))
            with self.assertRaises(ValueError):
                artwork(path, src, 'terrain')
            Image.new('RGB', (16, 7)).save(path)
            with self.assertRaises(ValueError):
                artwork(path, src, 'sky')

    def test_stp_and_zero(self):
        src = Image.new('RGBA', (3, 1))
        src.putdata([(0, 0, 0, 0), (220, 80, 40, 0), (40, 80, 220, 255)])
        result = enhance(src)
        self.assertEqual(result.size, (12, 4))
        self.assertEqual(result.getchannel('A').tobytes(), (bytes(8) + b'\xff'*4)*4)
        self.assertEqual(result.crop((0, 0, 4, 4)).tobytes(), bytes(64))
        self.assertGreater(result.getpixel((5, 1))[0], 100)

    def test_donor_stp_and_bounds(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            src = Image.new('RGBA', (1, 1), (1, 2, 3, 0))
            Image.new('RGBA', (4, 4), (20, 30, 40, 255)).save(root/'sample.dds')
            record = dict(image='sample.dds', width=4, height=4)
            self.assertEqual(backing(root, record, src).getpixel((0, 0)), (20, 30, 40, 0))
            for invalid in [dict(x=1), dict(image='../x.dds')]:
                with self.assertRaises(ValueError):
                    backing(root, record | invalid, src)


class AuditTests(unittest.TestCase):
    def test_incomplete_and_incorrect_evidence(self):
        self.assertEqual(audit([], ['ski_resort'])['missing'], ['ski_resort'])
        row = dict(arena='ski_resort', mode='arcade', player='default', passed=True,
                   audio_ready=True, overlay_seen=True, character_seen=True,
                   framebuffer_changes=5, heartbeats=3, heap_exhaustion_count=0)
        trace = ('[Dispatcher] loaded relocated overlay: SKIRESRT base=x\n'
                 '[TexturePack] active terrain atlas=terrain/skiresrt.exp source=x\n'
                 '[TexturePack] vehicle hit key=abc\n'
                 '[BackdropCoverage] frame=1 wrong-side=0 covered=1\n')
        tile = ('[TerrainAtlasFragment] hit mode=catalog atlas=terrain/skiresrt.exp depth=1 '
                'size=48x48 rect=1 scale=1 bias=0 indexHash=abcd\n')
        good = trace + tile + tile.replace('scale=1', 'scale=0.5')
        self.assertFalse(inspect_run(row, good)['errors'])
        for bad in ['', good + '[Fatal]', good + 'rejected malformed gameplay OT packet',
                    trace + tile*2, good.replace('covered=1', 'covered=0'),
                    good.replace('skiresrt.exp', 'wrong.exp'), good.replace('vehicle hit', 'vehicle miss')]:
            self.assertTrue(inspect_run(row, bad)['errors'])


if __name__ == '__main__':
    unittest.main()

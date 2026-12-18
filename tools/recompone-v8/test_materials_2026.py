"""Offline regression tests for the 2026 material compiler."""
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from build_materials_2026 import bake, build


class TestMaterials(unittest.TestCase):
    def test_coverage_and_stp(self):
        tex = np.random.default_rng(42).integers(0, 256, (96, 192, 4), dtype='u1')
        tex[::3, :, :3] = 0
        tex[1::3, :, :3] = 1
        for kind in ('world', 'vehicle', 'terrain', 'route', 'sky', 'night'):
            result = bake(tex, 'sky' if kind == 'night' else kind, 42, kind == 'night')
            np.testing.assert_array_equal(result[..., 3], tex[..., 3])
            np.testing.assert_array_equal(result[..., :3].any(2), tex[..., :3].any(2))
            self.assertFalse(np.array_equal(result, tex))

    def test_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root/'src'
            methods = {}
            for i, method in enumerate(('local', 'classic', 'authored')):
                name = f'images/terrain/{i:016x}.dds'
                methods[name] = method
                (src/name).parent.mkdir(parents=True, exist_ok=True)
                Image.new('RGBA', (192, 96), (60, 70, 80, 128)).save(src/name)
            (src/'report.json').write_text(json.dumps(dict(methods=methods)))
            (src/'manifest.json').write_text('{"format":3,"sources":{}}')
            a, b = root/'a', root/'b'
            build(src, a)
            build(src, b)
            self.assertEqual((src/'manifest.json').read_bytes(), (a/'manifest.json').read_bytes())
            for name, method in methods.items():
                data = (a/name).read_bytes()
                self.assertEqual(data, (b/name).read_bytes())
                self.assertEqual(data == (src/name).read_bytes(), method == 'authored')
                with Image.open(a/name) as im:
                    self.assertEqual(im.size, (192, 96))
                    self.assertEqual(im.getchannel('A').getextrema(), (128, 128))
            with self.assertRaises(ValueError):
                build(a, root/'double')
            with self.assertRaises(FileExistsError):
                build(src, a)


if __name__ == '__main__':
    unittest.main()

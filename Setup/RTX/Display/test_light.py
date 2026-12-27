"""Offline geometry checks. Run python3 -B Setup/RTX/Display/test_light.py."""
from itertools import islice
from contextlib import redirect_stdout
import io
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / "Integrated")]
import native as n
import whorls
import wlg_biome as b
import wlg_light as light


def blocks(shoots, geometry):
    """Split output by stem and blade UVs, independently of the index scan."""
    points, uv, ids = geometry
    v = t = 0
    for line, *_ in shoots:
        end = v + 3 * len(line)
        stop = t + 18 * (len(line)-1)
        stem = (points[v:end], uv[v:end], [i-v for i in ids[t:stop]])
        v, t = end, stop
        blades = {}
        while v < len(points) and uv[v][1] == .083:
            if [i-v for i in ids[t:t+9]] != [0,1,3, 1,2,3, 2,0,3]:
                raise AssertionError("Inconsistent needle winding")
            a, c, ridge, apex = points[v:v+4]
            area = sum(math.hypot(*whorls.cross(whorls.sub(p, apex), whorls.sub(q, apex)))
                       for p, q in ((a, c), (c, ridge), (ridge, a))) / 2
            blades[apex] = (uv[v:v+4], math.dist(a, c), area)
            v += 4
            t += 9
        yield stem, blades
    if (v, v, t) != (len(points), len(uv), len(ids)):
        raise AssertionError("Unexpected trailing geometry")


class LightTest(unittest.TestCase):
    def test_real_crown_samples(self):
        for key in b.PLANTS:
            with self.subTest(key=key):
                source = HERE.parents[2] / "Data" / "Boreal" / (key + ".glb")
                _, fans, _ = b.read_mesh(source)
                shoots = list(islice(whorls.shoots(key, *fans[1:]), 64))
                self.assertEqual(len(shoots), 64)
                with patch.object(whorls, "shoots", return_value=shoots):
                    raw = whorls.sprays(key, *fans[1:])
                    result = light.sprays(key, *fans[1:])
                    self.assertEqual(result, light.sprays(key, *fans[1:]))
                before, after = list(blocks(shoots, raw)), list(blocks(shoots, result))
                young = key == "TaigaYoung"
                raw_area = kept_area = 0.
                for (stem, old), (kept, new) in zip(before, after):
                    self.assertEqual(stem, kept)
                    self.assertGreaterEqual(len(new), 5)
                    if young:
                        self.assertEqual(old.keys(), new.keys())
                    for tip, (uv, width, area) in new.items():
                        self.assertEqual(uv, old[tip][0])
                        self.assertGreater(area, 0)
                        self.assertGreaterEqual(width / old[tip][1], .99999)
                        self.assertLessEqual(width / old[tip][1], 1.20001 if young else 1.58001)
                    raw_area += sum(a for _, _, a in old.values())
                    kept_area += sum(a for _, _, a in new.values())
                self.assertAlmostEqual(kept_area / raw_area, 1., delta=.08)
                if young:
                    self.assertEqual(raw[2], result[2])
                    self.assertGreater(kept_area, raw_area)
                else:
                    self.assertLess(len(result[2]), .85 * len(raw[2]))

    def test_invalid_topology(self):
        shoot = ([(0., 0., 0.), (0., 1., 0.)], 0, False, False)
        with patch.object(whorls, "shoots", return_value=[shoot]):
            raw = whorls.sprays("TaigaFir", [], [], [])
        raw[2][-1] = -1
        with self.assertRaisesRegex(ValueError, "needle indices"):
            light._compact("TaigaFir", [shoot], raw)


class CacheTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.src = root / "Scenes" / "BlueHour-test"
        self.src.mkdir(parents=True)
        self.scene = self.src / "WLG.nvforest"
        self.bridge = self.src / "WLG-Bridge.json"
        self.meshes = root / "Boreal"
        self.meshes.mkdir()
        for path in b.source_paths(self.meshes):
            if path.parent == self.meshes:
                path.write_bytes(b"fixture")
        for name in light._MAP:
            (self.src / name).write_bytes(name.encode())
        self.scene.write_text(json.dumps({"biome": "WLG-Plants", "cachePath": "Cache"}))
        hashes = {name: n.sha(self.src / name) for name in light._MAP}
        self.bridge.write_text(json.dumps({"digests": hashes}))
        self.enterContext(patch.object(n.nvidia_forest, "MESHES", self.meshes))
        self.enterContext(redirect_stdout(io.StringIO()))

        def fake_export(meshes, output):
            self.assertEqual(meshes, self.meshes)
            output.mkdir()
            for name in b.output_names():
                (output / name).write_bytes(name.encode())
            return dict.fromkeys(b.PLANTS, 10)

        self.export = self.enterContext(patch.object(light, "export", side_effect=fake_export))

    def test_reuse_and_invalidation(self):
        first = light.cached(n, self.scene)
        self.assertEqual(first.parent.parent, self.src.parent)
        self.assertTrue(first.parent.name.startswith("WLG-Light-"))
        for name in light._MAP:
            self.assertEqual((self.src / name).read_bytes(), (first.parent / name).read_bytes())
        bake = first.parent / "Cache" / "bake.bin"
        bake.write_bytes(b"bake")
        self.assertEqual(first, light.cached(n, self.scene))
        self.export.assert_called_once()
        paths = {first}
        for change in (self.meshes / "TaigaPineTips.glb", self.meshes / b.IMAGES[0], self.bridge):
            change.write_bytes(change.read_bytes() + b" ")
            paths.add(light.cached(n, self.scene))
        self.assertEqual(len(paths), 4)
        self.assertEqual(bake.read_bytes(), b"bake")

    def test_partial_export_never_published(self):
        self.export.side_effect = ValueError("aborted")
        with self.assertRaisesRegex(ValueError, "aborted"):
            light.cached(n, self.scene)
        self.assertEqual(list(self.src.parent.iterdir()), [self.src])

    def test_corruption_and_manifest(self):
        root = light.cached(n, self.scene).parent
        for rel in ("WLG-Plants/TaigaFir.xml", "Height.exr", light._STAMP):
            p = root / rel
            data = p.read_bytes()
            p.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                light.cached(n, self.scene)
            self.assertEqual(p.read_bytes(), b"{}")
            p.write_bytes(data)
        (root / "WLG-Plants" / "Extra.xml").touch()
        with self.assertRaises(ValueError):
            light.cached(n, self.scene)
        self.export.assert_called_once()

    def test_no_cache_redirects(self):
        root = light.cached(n, self.scene).parent
        link = root / "Cache" / "nested"
        try:
            link.symlink_to(self.src, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"Cannot create test link: {error}")
        with self.assertRaises(ValueError):
            light.cached(n, self.scene)
        link.unlink()
        xml = root / "WLG-Plants" / "TaigaFir.xml"
        xml.rename(self.src / "old")
        xml.symlink_to(self.src / "old")
        with self.assertRaises(ValueError):
            light.cached(n, self.scene)
        self.export.assert_called_once()


if __name__ == "__main__":
    unittest.main()

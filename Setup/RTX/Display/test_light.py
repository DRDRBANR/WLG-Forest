"""Offline geometry checks. Run python3 -B Setup/RTX/Display/test_light.py."""
from itertools import islice, product
from contextlib import redirect_stdout
import io
import hashlib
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
        for key, legacy in product(b.PLANTS, (True, False)):
            with self.subTest(key=key, legacy=legacy):
                source = HERE.parents[2] / "Data" / "Boreal" / (key + ".glb")
                _, fans, _ = b.read_mesh(source)
                shoots = list(islice(whorls.shoots(key, *fans[1:]), 64))
                self.assertEqual(len(shoots), 64)
                with patch.object(whorls, "shoots", return_value=shoots):
                    raw = whorls.sprays(key, *fans[1:])
                    result = light.sprays(key, *fans[1:], legacy=legacy)
                    self.assertEqual(result, light.sprays(key, *fans[1:], legacy=legacy))
                before, after = list(blocks(shoots, raw)), list(blocks(shoots, result))
                young = key == "TaigaYoung"
                limit = (1.20 if young else 1.58) if legacy else (1.35 if young else 1.90)
                raw_area = kept_area = 0.
                for (stem, old), (kept, new) in zip(before, after):
                    self.assertEqual(stem, kept)
                    self.assertGreaterEqual(len(new), 5)
                    if legacy and young:
                        self.assertEqual(old.keys(), new.keys())
                    for tip, (uv, width, area) in new.items():
                        self.assertEqual(uv, old[tip][0])
                        self.assertGreater(area, 0)
                        self.assertGreaterEqual(width / old[tip][1], .99999)
                        self.assertLessEqual(width / old[tip][1], limit + .00001)
                    raw_area += sum(a for _, _, a in old.values())
                    kept_area += sum(a for _, _, a in new.values())
                self.assertAlmostEqual(kept_area / raw_area, 1., delta=.08)
                if legacy and young:
                    self.assertEqual(raw[2], result[2])
                    self.assertGreater(kept_area, raw_area)
                else:
                    self.assertLess(len(result[2]), (.91 if young else .85 if legacy else .65) * len(raw[2]))

    def test_winter_pose(self):
        """A socket stays on the trunk, wood and buds move with the branch."""
        for key in b.PLANTS:
            with self.subTest(key=key):
                root = HERE.parents[2] / "Data" / "Boreal"
                bark, fans, snow = b.read_mesh(root / (key + ".glb"))
                (tips,) = b.read_mesh(root / (key + "Tips.glb"))
                stem, wood = b.split_trunk(bark[1], bark[3])
                parts = (bark, fans, snow, tips)
                topology = [(p[2][:], p[3][:]) for p in parts]
                trunk = [bark[1][i] for i in stem]

                def leaders():
                    return [line for line, _, _, folded in whorls.axes(*fans[1:])
                            if folded and (key == "TaigaYoung" or len(line) == 4)]

                before = leaders()
                light._winter_crown(key, bark, wood, fans, snow, tips)
                after = leaders()
                self.assertEqual(topology, [(p[2], p[3]) for p in parts])
                self.assertEqual(trunk, [bark[1][i] for i in stem])
                self.assertEqual(len(before), len(after))
                ribs = light._strips(bark[2], wood, lambda u, v: u == v == 0.)
                moved = 0
                for a, z, ids in zip(before, after, ribs[-len(after):]):
                    self.assertEqual(a[0], z[0])
                    self.assertAlmostEqual(whorls.arc(a), whorls.arc(z))
                    self.assertLess(math.dist(z[-1], bark[1][ids[-2]]), .02)
                    moved += math.dist(a[-1], z[-1]) > (.025 if key == "TaigaYoung" else .08)
                self.assertGreater(moved, len(before) * .55)
                ends = [line[-1] for line, *_ in whorls.axes(*fans[1:])]
                for ids in light._strips(tips[2], tips[3], lambda u, v: v < .05):
                    self.assertLess(min(math.dist(tips[1][ids[1]], pt) for pt in ends), .031)

    def test_powder_is_closed_and_seated(self):
        """Both ends touch the same branch and every edge is paired."""
        line = [(0., 1., 0.), (.2, 1., 0.), (.4, 1., 0.)]
        steep = [(0., 0., 0.), (0., 1., 0.)]
        shoots = [(line, 3, False, False)] * 8 + [(steep, 3, False, False)] * 8
        with patch.object(whorls, "shoots", return_value=shoots):
            points, uv, ids = light._snow("TaigaPine", [], [], [])
            self.assertEqual((points, uv, ids), light._snow("TaigaPine", [], [], []))
        self.assertTrue(points)
        self.assertEqual(len(points), len(uv))
        self.assertEqual(len(ids) % (80*3), 0)
        self.assertGreater(max(p[1] for p in points), 1.08)
        for j in range(0, len(points), 42):
            for idx in (j+8, j+41):
                x, y, z = points[idx]
                self.assertTrue(0. < x < .4)
                self.assertEqual((y, z), (1., 0.))
        edges = set()
        for j in range(0, len(ids), 3):
            a, c, d = ids[j:j+3]
            for edge in ((a, c), (c, d), (d, a)):
                self.assertNotIn(edge, edges)
                edges.add(edge)
        self.assertEqual(edges, {(v, u) for u, v in edges})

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

        def fake_export(meshes, output, *, legacy):
            self.assertEqual(meshes, self.meshes)
            output.mkdir()
            for name in b.output_names():
                (output / name).write_bytes(name.encode())
            return dict.fromkeys(b.PLANTS, 10)

        self.export = self.enterContext(patch.object(light, "export", side_effect=fake_export))

    def test_legacy_cache_namespace(self):
        inputs = [self.bridge, Path(b.__file__), *b.source_paths(self.meshes)]
        hashes = {p.name: n.sha(p) for p in inputs}
        hashes["wlg_light.py"] = "249ab5c5f2b988b4b05d4e2ee3a20e7f9e116cfb02104aec9543e1a13968840f"
        previous = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
        legacy = light.cached(n, self.scene, legacy=True)
        self.assertEqual(legacy.parent.name, "WLG-Light-" + previous[:20])
        self.assertTrue(self.export.call_args.kwargs["legacy"])
        bake = legacy.parent / "Cache" / "bake.bin"
        bake.write_bytes(b"old")
        winter = light.cached(n, self.scene)
        self.assertNotEqual(winter, legacy)
        self.assertFalse(self.export.call_args.kwargs["legacy"])
        self.assertEqual(legacy, light.cached(n, self.scene, legacy=True))
        self.assertEqual(bake.read_bytes(), b"old")
        self.assertEqual(self.export.call_count, 2)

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

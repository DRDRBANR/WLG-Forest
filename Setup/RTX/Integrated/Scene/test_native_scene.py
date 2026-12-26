"""Portable checks of the native foliage overlay. No device or SDK required."""
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scene_patch as scene


class NativeScene(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_positions(self):
        for level, count in (("BlueHour", 6032), ("Ridge", 6000)):
            world = json.loads((scene.standalone.MESHES/f"Layout_{level}.json").read_bytes())
            y0 = 0.1 if level == "Ridge" else 0.
            self.assertEqual(scene.placements(world, self.root, y0), count)
            header, *rows = (self.root/scene.wlg_scatter.FILENAME).read_text().splitlines()
            self.assertEqual(header, f"{scene.MARKER},{count}")
            self.assertEqual(len(rows), count)
            trees = [obj for obj in world["objects"] if obj["mesh"] in (*scene.wlg_biome.SPECIES, "YoungFir")]
            self.assertEqual(len(trees), count)
            for row, obj in zip(rows, trees):
                key, x, y, z, sx, sy, sz, yaw = map(float, row.split(","))
                self.assertEqual(key, scene.wlg_scatter._INDEX[obj["mesh"]])
                self.assertLess(math.dist([x, y, z+y0], obj["p"]), 1.e-7)
                self.assertLess(math.dist([sx, sy, sz], obj["s"]), 1.e-7)
                self.assertAlmostEqual(math.degrees(yaw), obj["yaw"], places=6)

    def test_reject_invalid(self):
        for sv in [0, -1, math.nan, math.inf, 1000]:
            world = {"objects": [{"mesh":"FirA","p":[0,0,0],"s":[1,sv,1],"yaw":90}]}
            with self.assertRaises(ValueError):
                scene.placements(world, self.root, 0)
        for p in (0, 101, -5, True):
            with self.assertRaises(ValueError):
                scene.export(self.root, p)

    @unittest.skipUnless(os.environ.get("WLG_NVIDIA_SOURCE"), "provide the pinned NVIDIA sources")
    def test_patch_and_reader(self):
        source = Path(os.environ["WLG_NVIDIA_SOURCE"])
        for rel in scene.PATCHES:
            target = self.root/rel
            target.parent.mkdir(parents=True, exist_ok=True)
            data = (source/rel).read_bytes().replace(b"\r\n", b"\n")
            target.write_bytes(data.replace(b"\n", b"\r\n"))
        scene.patch(self.root)
        with self.assertRaises(ValueError):
            scene.patch(self.root)
        raygen = (self.root/"shaders/renderer/raytrace_beauty_gi.rgen.hlsl").read_text()
        self.assertIn("0x40u,", raygen)
        self.assertIn("wlgDistance > 0.0f", raygen)
        self.assertIn("MISS_INSTANCE_ID) ? 0.0f : payload.hitState.hitT", raygen)
        gpu = (self.root/"shaders/forest/forest_shaderio.h").read_text()
        self.assertIn("sizeof(Plant) == 40", gpu)
        self.assertIn("m.c[0].xyz", gpu)
        self.assertIn("t.wlgSx, -s * t.wlgSy", gpu)
        self.assertIn("0, 0, t.wlgSz, t.wlgZ", gpu)
        if not shutil.which("c++"):
            return
        # Compile and execute the real injected importer independently of DX12.
        reader = (self.root/"src/forest/forest_generator.cpp").read_text()
        reader = reader[reader.index("struct WlgPlacement"):reader.index("// ---- Step 3: layout cache miss")]
        driver = (scene.HERE.parents[1]/"tests/check_scatter.cpp").read_text()
        driver = driver.replace('#include "../wlg_scatter.inl"', reader)
        driver = driver.replace("<< p.xz.y <<", "<< p.xz.y << ' ' << p.elevation << ' ' << p.sx << ' ' << p.sy << ' ' << p.sz << ' ' << p.yaw <<")
        (self.root/"reader.cpp").write_text(driver)
        exe = self.root/"reader.exe"
        subprocess.run(["c++", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                        str(self.root/"reader.cpp"), "-o", str(exe)], check=True)
        for level in ("BlueHour", "Ridge"):
            world = json.loads((scene.standalone.MESHES/f"Layout_{level}.json").read_bytes())
            scene.placements(world, self.root, 0.1)
            rows = (self.root/scene.wlg_scatter.FILENAME).read_text().splitlines()[1:]
            decoded = subprocess.check_output([exe, self.root], text=True).splitlines()
            self.assertEqual(len(rows), len(decoded))
            for expected, actual in zip(rows, decoded):
                self.assertLess(math.dist(list(map(float, actual.split())), list(map(float, expected.split(",")))), .00002)
        for invalid in ("0,1,1,4,0,1,1,3", "0,1,1,nan,1,1,1,0", "0,1,1", "3,1,1,1,1,1,1,0"):
            (self.root/scene.wlg_scatter.FILENAME).write_text(f"{scene.MARKER},1\n" + invalid)
            self.assertEqual(subprocess.run([exe, self.root]).returncode, 1)


if __name__ == "__main__":
    unittest.main()

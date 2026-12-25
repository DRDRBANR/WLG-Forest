"""Run python3 -I -B Setup/RTX/tests/test_wlg_scatter.py.

Set WLG_NVIDIA_SOURCE to the 86e32b7 source root to check patch/restore
on a temporary copy. An available c++ compiler tests the actual CPU reader.
"""
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import wlg_scatter as scatter

ROOT = HERE.parents[2]
CXX = shutil.which("c++")


class Scatter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)
        cls.exe = cls.folder / "reader.exe"
        if CXX:
            subprocess.run([CXX, "-std=c++20", "-Wall", "-Wextra", "-Werror",
                            str(HERE/"check_scatter.cpp"), "-o", str(cls.exe)], check=True)

    @unittest.skipUnless(os.environ.get("WLG_NVIDIA_SOURCE"), "no local NVIDIA source specified")
    def test_patch_roundtrip(self):
        src = Path(os.environ["WLG_NVIDIA_SOURCE"])/scatter._SOURCE
        dst = self.folder/scatter._SOURCE
        dst.parent.mkdir(parents=True, exist_ok=True)
        for sep in (b"\n", b"\r\n"):
            original = src.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", sep)
            dst.write_bytes(original)
            scatter.install(self.folder)
            changed = dst.read_bytes()
            self.assertIn(b"commitPlantInstanceXZ(ctx, forest->uniquePlants[p.index].type", changed)
            self.assertIn(b"wlgPositions.empty() && info.enableCaching && loadForestLayoutCache", changed)
            scatter.install(self.folder)
            self.assertEqual(changed, dst.read_bytes())
            dst.write_bytes(changed+b"// user edit")
            with self.assertRaises(ValueError):
                scatter.restore(self.folder)
            self.assertEqual(changed+b"// user edit", dst.read_bytes())
            dst.write_bytes(changed)
            scatter.restore(self.folder)
            scatter.restore(self.folder)
            self.assertEqual(original, dst.read_bytes())

    @unittest.skipUnless(os.environ.get("WLG_NVIDIA_SOURCE"), "no local NVIDIA source specified")
    def test_build_cleanup(self):
        builder = runpy.run_path(str(HERE.parent/"Build-NVIDIA.py"))
        dst = self.folder/scatter._SOURCE
        dst.parent.mkdir(parents=True, exist_ok=True)
        original = (Path(os.environ["WLG_NVIDIA_SOURCE"])/scatter._SOURCE).read_bytes()
        dst.write_bytes(original)
        exe = self.folder/"_bin/RelWithDebInfo"/(builder["NAME"]+".exe")
        exe.parent.mkdir(parents=True, exist_ok=True)
        for outcome in ("configure", "compile", "cancel", "stock", "success"):
            def fake_run(*args):
                if "--build" not in args:
                    self.assertEqual(dst.read_bytes(), original)
                    if outcome == "configure":
                        raise RuntimeError("configuration failed")
                    return
                self.assertIn(b"WLGPTLAS_POSITION_V1", dst.read_bytes())
                if outcome == "compile":
                    raise RuntimeError("compilation failed")
                if outcome == "cancel":
                    raise KeyboardInterrupt
                exe.write_bytes(b"stock" if outcome == "stock" else b"WLGPTLAS_POSITION_V1")

            args = (self.folder, fake_run, "cmake", "generator", "instance")
            if outcome == "success":
                self.assertEqual(builder["build_renderer"](*args), exe)
            else:
                error = {"stock": ValueError, "cancel": KeyboardInterrupt}.get(outcome, RuntimeError)
                with self.assertRaises(error):
                    builder["build_renderer"](*args)
            self.assertEqual(dst.read_bytes(), original)

    def test_windows_maps(self):
        for name, count in (("BlueHour", 6032), ("Ridge", 6000)):
            world = json.loads((ROOT/f"Data/Boreal/Layout_{name}.json").read_bytes())
            self.assertEqual(scatter.export(world, self.folder), count)
            rows = (self.folder/scatter.FILENAME).read_text().splitlines()
            self.assertEqual(rows[0], f"WLGPTLAS_POSITION_V1,{count}")
            self.assertEqual(len(rows), count+1)
            if not CXX:
                continue
            self.assertTrue(scatter.has_importer(self.exe))
            read = subprocess.check_output([self.exe, self.folder], text=True).splitlines()
            indices = {"FirA": 0, "FirB": 0, "FirDistant": 0, "PineA": 1,
                       "PineB": 1, "PineDistant": 1, "YoungFir": 2}
            trees = [p for p in world["objects"] if p["mesh"] in indices]
            self.assertEqual(len(trees), len(read))
            for row, tree in zip(read, trees):
                species, x, z = row.split()
                self.assertEqual(int(species), indices[tree["mesh"]])
                self.assertAlmostEqual(float(x), tree["p"][0], delta=.00002)
                self.assertAlmostEqual(float(z), tree["p"][1], delta=.00002)

    def test_reject_out_of_bounds(self):
        for x in (192, -193, float("nan")):
            with self.assertRaises(ValueError):
                scatter.export({"objects": [{"mesh": "FirA", "p": [x, 0, 0]}]}, self.folder)

    @unittest.skipUnless(CXX, "no local c++ compiler")
    def test_corruption_and_fallback(self):
        csv = self.folder/scatter.FILENAME
        csv.unlink(missing_ok=True)
        self.assertEqual(subprocess.check_output([self.exe, self.folder]), b"")
        for data in ("2,192,1", "3,0,1", "2,1,-160", "1,nan,0", "0,0,0\n0,1,1", "", "2,1,1x"):
            csv.write_text("WLGPTLAS_POSITION_V1,1\n" + data)
            self.assertEqual(subprocess.run([self.exe, self.folder]).returncode, 1)
        csv.write_bytes(b"WLGPTLAS_POSITION_V1,1\r\n2,1,3\r\n")
        self.assertEqual(subprocess.run([self.exe, self.folder, "missing-model"]).returncode, 1)
        self.assertEqual(subprocess.check_output([self.exe, self.folder], text=True), "2 1 3\n")


if __name__ == "__main__":
    unittest.main()

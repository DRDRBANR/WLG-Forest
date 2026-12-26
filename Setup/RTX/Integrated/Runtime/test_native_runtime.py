"""Portable patch checks. WLG_NVIDIA_SOURCE selects a pinned clean sample checkout."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import runtime_patch


class HostPatch(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.src = self.root / "src"

    def stage(self, vendor=None):
        for name, edits in runtime_patch.EDITS.items():
            path = self.src / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if vendor:
                shutil.copyfile(vendor / "src" / name, path)
            else:
                path.write_bytes("\r\n".join(old for old, new in edits).encode())

    def test_bad_revision_leaves_staging_intact(self):
        self.stage()
        (self.src / list(runtime_patch.EDITS)[-1]).write_bytes(b"version mismatch")
        def files():
            return {p:p.read_bytes() for p in self.src.rglob("*") if p.is_file()}
        before = files()
        with self.assertRaisesRegex(ValueError, "revision"):
            runtime_patch.patch(self.root)
        self.assertEqual(before, files())
        (self.root / ".git").mkdir()
        with self.assertRaisesRegex(ValueError, "disposable"):
            runtime_patch.patch(self.root)

    def verify(self):
        runtime_patch.patch(self.root)
        for name, edits in runtime_patch.EDITS.items():
            data = (self.src / name).read_text(encoding="utf-8")
            for old, new in edits:
                self.assertIn(new, data)
        for name in runtime_patch.SOURCES:
            self.assertEqual((self.src / name).read_bytes(), (HERE / name).read_bytes())
        with self.assertRaisesRegex(ValueError, "Already staged"):
            runtime_patch.patch(self.root)

    def test_staged_copy(self):
        self.stage()
        self.verify()

    @unittest.skipUnless(os.environ.get("WLG_NVIDIA_SOURCE"), "no local NVIDIA sample")
    def test_real_runtime_patch(self):
        self.stage(Path(os.environ["WLG_NVIDIA_SOURCE"]))
        self.verify()
        renderer = (self.src / "renderer/renderer.cpp").read_text(encoding="utf-8")
        render = renderer.split("void Renderer::render(", 1)[1].split("finalizeFrame(proj);", 1)[0]
        self.assertLess(render.index("buildAccelerationStructure(cmd);"), render.index("traceRays(cmd);"))
        for pass_name in ("runCompositing(cmd)", "runDlssRayReconstruction(cmd, proj)", "runFogCompute(cmd)"):
            self.assertNotIn(pass_name, render)

    @unittest.skipUnless(os.environ.get("WLG_GLM") and shutil.which("clang++"), "requires GLM and clang++")
    def test_camera_with_ue_bridge(self):
        binary = self.root / "camera_test"
        abi = HERE.parent / "Plugin/Source/WLGNativeForest/Private"
        subprocess.run(["clang++", "-std=c++20", "-I", abi, "-I", os.environ["WLG_GLM"],
                        HERE / "camera_test.cpp", "-o", binary], check=True)
        subprocess.run([binary], check=True)


if __name__ == "__main__":
    unittest.main()

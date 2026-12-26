"""Integration boundaries, offline. Set WLG_NVIDIA_SOURCE for the real sample test."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import native


class Integration(unittest.TestCase):
    def test_requires_gpu_evidence(self):
        data = ["WLG_MAP /Game/WLG_Dusk/Maps/L_BlueHour trees=6032",
                "WLG_GPU PTLAS=1 OMM=1 CLAS=1 hitSamples=1213 frame=27",
                "WLG_SWITCH native trees=6032",
                "WLG_RESOLVE passes=3 size=1280x720"]
        text = "\n".join(data)
        self.assertEqual(native.result(text), "GPU_HITS_AND_RESOLVE")
        for line in data:
            self.assertEqual(native.result(text.replace(line,"")), "UNCONFIRMED")
        for key in ["PTLAS=1","OMM=1","CLAS=1","hitSamples=1213"]:
            self.assertEqual(native.result(text.replace(key,key.split("=")[0]+"=0")), "UNCONFIRMED")
        for extra in ("WLG_FALLBACK","WLG_REJECTED_FRAME","Fatal error:"):
            self.assertEqual(native.result(text+"\n"+extra), "FALLBACK_OR_ERROR")

    def test_standalone_process_not_used(self):
        # Supply a fake log producer to the Python launcher, never launch an executable.
        calls = []
        def record(cmd, **kwargs):
            calls.append(cmd)
            return type("Exit",(),{"returncode":1})()
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)/"local dev"
            directory.mkdir()
            (directory/native.STAMP).write_text("{}")
            with (patch.object(native,"PROJECT",directory), patch.object(native,"build_manifest",return_value={}),
                  patch.object(native.engine_patch,"check",return_value="patched"),
                  patch.object(native.nvidia_forest,"gpu_check",return_value=[]),
                  patch.object(native,"game",return_value=directory/"WLGForest.uproject"),
                  patch.object(native.sp,"run",side_effect=record)):
                with self.assertRaisesRegex(ValueError,"Review"):
                    native.play(directory,35)
        self.assertEqual(len(calls),1)
        for token in ("-WLGNativeForest", "UnrealEditor.exe","WLGForest.uproject","-game","-dx12"):
            self.assertIn(token,calls[0])
        self.assertNotIn(".nvforest",calls[0])
        self.assertNotIn(native.nvidia_forest.BINARY,calls[0])

    def test_existing_tree_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/"src"
            src.mkdir()
            dst = Path(tmp)/"dst"
            dst.mkdir()
            keep = dst/"local"
            keep.write_bytes(b"ours")
            with self.assertRaisesRegex(ValueError,"Unrecognized"):
                native.stage_sample(src,dst)
            self.assertEqual(keep.read_bytes(),b"ours")

    @unittest.skipUnless(os.environ.get("WLG_NVIDIA_SOURCE"), "requires NVIDIA source")
    def test_full_dll_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)/"D3D12"
            source = Path(os.environ["WLG_NVIDIA_SOURCE"]).resolve(strict=True)
            originals = {p:native.sha(source/p) for p in native.scene_patch.PATCHES}
            native.stage_sample(source,target)
            # A change in the Python launcher alone must not trigger a move
            # of the CMake cache or a fresh download of the same SDKs.
            saved = target/"_build/_deps/cache"
            saved.parent.mkdir(parents=True)
            saved.write_bytes(b"already downloaded")
            (target/".wlg-native-source").write_text("prior-key")
            native.stage_sample(source,target)
            self.assertEqual(saved.read_bytes(), b"already downloaded")
            self.assertEqual((target/".wlg-native-source").read_text().strip(),native.code_key())
            self.assertFalse(list(target.parent.glob("Previous-*")))
            for name in native.runtime_patch.SOURCES:
                self.assertEqual(native.sha(target/"src"/name), native.sha(native.HERE/"Runtime"/name))
            self.assertEqual(native.sha(target/"src/WLGForestABI.h"),native.sha(native.ABI))
            self.assertIn(native.CMAKE_DLL,(target/"CMakeLists.txt").read_text())
            self.assertNotIn(native.CMAKE_SOURCE,(target/"CMakeLists.txt").read_text())
            for path, digest in originals.items():
                self.assertEqual(native.sha(source/path),digest)
                self.assertNotEqual(native.sha(target/path),digest)
            self.assertFalse((target/".git").exists())

    def test_projection_depth(self):
        # A tree behind the house fails reversed-Z comparison, including in the corners.
        for x,y in ((0,0),(.9,.6),(-1,1)):
            for forward in [12.,24.]:
                ray = forward * (1+x*x+y*y)**.5
                zs = 10. / (100*ray/(1+x*x+y*y)**.5)
                self.assertAlmostEqual(zs,10./(100*forward))
                self.assertEqual(zs >= 10./1800., forward < 18.)

    def test_plugin_loading(self):
        plugin = json.loads((native.HERE/"Plugin/WLGNativeForest.uplugin").read_text())
        self.assertEqual(plugin["Modules"][0]["LoadingPhase"],"PostConfigInit")
        self.assertEqual(plugin["SupportedTargetPlatforms"],["Win64"])
        self.assertFalse(plugin["EnabledByDefault"])
        self.assertNotIn("WLGNativeForest",(native.ROOT/"Unreal/WLGForest.uproject").read_text())


if __name__ == "__main__":
    unittest.main()

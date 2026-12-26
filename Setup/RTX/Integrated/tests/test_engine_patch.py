"""Portable editor bootstrap tests. Set WLG_UE_SOURCE to a UE 5.9 Engine directory
to also check the source anchors on a *copy* of real Launch and D3D12RHI files.
The synthetic DLL headers below are never loaded.
"""
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engine_patch as ep


class Bootstrap(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.ue = self.root/"Test checkout"
        self.engine = self.ue/"Engine"
        (self.engine/"Build").mkdir(parents=True)
        for name in ("Setup.bat", "GenerateProjectFiles.bat"):
            (self.ue/name).touch()
        (self.engine/"Build/Build.version").write_text('{"MajorVersion":5,"MinorVersion":9}')
        self.src = {
            ep.LAUNCH: b'#if D3D12_CORE_ENABLED\r\n#include "UnrealAgilitySDKLink.inl"\r\n#endif\r\n'
                       b'uint32 LogicalCoreAffinity = 0;\r\nErrorLevel = GuardedMain( Args );\r\n',
            ep.ADAPTER: b'if (CVarExperimentalShaderModels.GetValueOnAnyThread() == 1)\n{}\n',
            ep.VIEW: b'#include "CoreMinimal.h"\nclass View {\n'
                     b'virtual bool IsActiveThisFrame_Internal(const FSceneViewExtensionContext& Context) const { return true; }\n};\n',
            ep.RENDER: b'const bool bShouldRenderFog = ShouldRenderFog(ViewFamily);\n'
        }
        for path, data in self.src.items():
            dest = self.engine/path
            dest.parent.mkdir(parents=True)
            dest.write_bytes(data)
        self.sdk = self.root/ep.SDK_PACKAGE
        native = self.sdk/"build/native"
        (native/"bin/x64").mkdir(parents=True)
        (native/"include").mkdir()
        self.header = native/"include/d3d12.h"
        self.header.write_text("""#define D3D12_PREVIEW_SDK_VERSION ( 722 )
D3D12_RAYTRACING_PIPELINE_FLAG_ALLOW_CLUSTERED_GEOMETRY
static const UUID D3D12ExperimentalShaderModels = { /* 0x1234 */
0x12345678, 0x2222, 0xaaaa, { 0x55, 0x99, 0x44, 0x55, 1, 2, 3, 4 }};
DEFINE_GUID(D3D12RaytracingPreview, 0x00778899, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1);
""")
        for path in ep.DLLS:
            (native/"bin/x64"/path).write_bytes(b"MZ"+bytes(58)+struct.pack("<I",64)+b"PE\0\0\x64\x86")

    def test_roundtrip(self):
        self.assertEqual(ep.check(self.ue, self.sdk), "ready")
        self.assertEqual(ep.apply(self.ue, self.sdk), "patched")
        self.assertEqual(ep.apply(self.ue, self.sdk), "patched")
        launch = (self.engine/ep.LAUNCH).read_bytes()
        self.assertIn(b'WLGNativeForestPreviewReady()', launch)
        self.assertIn(b'.\\\\WLGAgility722\\\\', launch)
        self.assertIn(b'0x00778899', launch)
        self.assertIn(b'0x12345678', launch)
        self.assertIn(b'TEXT("WLGNativeForest")', (self.engine/ep.ADAPTER).read_bytes())
        view = (self.engine/ep.VIEW).read_bytes()
        render = (self.engine/ep.RENDER).read_bytes()
        self.assertIn(b'#define WLG_FOREST_VIEW_HOOK 1', view)
        self.assertIn(b'virtual void WLGRenderForest_RenderThread(', view)
        self.assertEqual(render.count(b'->WLGRenderForest_RenderThread('), 1)
        self.assertLess(render.index(b'->WLGRenderForest_RenderThread('), render.index(b'const bool bShouldRenderFog ='))
        self.assertIn(b'View.ViewRect, SceneTextures.Color.Target, SceneTextures.Depth.Target', render)
        self.assertLess(launch.index(b'WLGEnableForestPreview();'), launch.rindex(b'ErrorLevel = GuardedMain('))
        if self.src[ep.LAUNCH].count(b"\r\n") == self.src[ep.LAUNCH].count(b"\n"):
            self.assertEqual(launch.count(b"\r\n"),launch.count(b"\n"))
        ep.restore(self.ue)
        for path, raw in self.src.items():
            self.assertEqual((self.engine/path).read_bytes(), raw)
        self.assertEqual(ep.check(self.ue, self.sdk), "ready")
        self.assertTrue((self.engine/ep.STAGE/"D3D12Core.dll").is_file())

    @unittest.skipUnless(os.environ.get("WLG_UE_SOURCE"), "no local UE source supplied")
    def test_real_private_source_copy(self):
        for path in self.src:
            self.src[path] = (Path(os.environ["WLG_UE_SOURCE"])/path).read_bytes()
            (self.engine/path).write_bytes(self.src[path])
        self.test_roundtrip()

    def test_no_installed_engine(self):
        (self.engine/"Build/InstalledBuild.txt").touch()
        with self.assertRaisesRegex(ValueError, "installed build"):
            ep.apply(self.ue, self.sdk)
        self.assertFalse((self.engine/ep.STATE).exists())

    def test_missing_guid_and_changed_sources(self):
        self.header.write_text(self.header.read_text().replace("D3D12RaytracingPreview", "Unknown"))
        with self.assertRaisesRegex(ValueError, "Missing SDK GUID"):
            ep.apply(self.ue, self.sdk)
        self.assertFalse((self.engine/ep.STATE).exists())
        self.header.write_text(self.header.read_text().replace("Unknown", "D3D12RaytracingPreview"))
        (self.engine/ep.ADAPTER).write_text("different branch")
        with self.assertRaisesRegex(ValueError, "Unsupported UE"):
            ep.apply(self.ue, self.sdk)
        self.assertFalse((self.engine/ep.STATE).exists())
        self.assertEqual((self.engine/ep.LAUNCH).read_bytes(), self.src[ep.LAUNCH])

    def test_restore_keeps_user_changes(self):
        ep.apply(self.ue, self.sdk)
        other = (self.engine/ep.LAUNCH).read_bytes()
        (self.engine/ep.ADAPTER).write_text("changed")
        with self.assertRaisesRegex(ValueError, "Manual edit"):
            ep.restore(self.ue)
        self.assertEqual((self.engine/ep.ADAPTER).read_text(), "changed")
        self.assertEqual((self.engine/ep.LAUNCH).read_bytes(), other)

    def test_bad_runtime_is_not_overwritten(self):
        ep.apply(self.ue, self.sdk)
        dll = self.engine/ep.STAGE/"D3D12Core.dll"
        dll.write_bytes(b"other version")
        with self.assertRaisesRegex(ValueError, "conflicting editor runtime"):
            ep.apply(self.ue, self.sdk)
        self.assertEqual(dll.read_bytes(), b"other version")
        ep.restore(self.ue)
        self.assertEqual(dll.read_bytes(), b"other version")

    def test_wrong_sdk_or_cpu(self):
        header = self.header.read_text()
        self.header.write_text(header.replace("722", "619"))
        with self.assertRaisesRegex(ValueError, "AgilitySDK-1.722"):
            ep.check(self.ue, self.sdk)
        self.header.write_text(header)
        path = self.sdk/"build/native/bin/x64/D3D12Core.dll"
        path.write_bytes(path.read_bytes()[:-2] + b"\x4c\x01")
        with self.assertRaisesRegex(ValueError, "x64"):
            ep.apply(self.ue, self.sdk)
        self.assertFalse((self.engine/ep.STATE).exists())

    def test_rollback_on_write_error(self):
        real = ep.write
        def fail(path, data):
            if path == self.engine/ep.ADAPTER:
                raise OSError("write failed")
            real(path, data)
        with mock.patch.object(ep, "write", fail), self.assertRaises(OSError):
            ep.apply(self.ue, self.sdk)
        for path, data in self.src.items():
            self.assertEqual((self.engine/path).read_bytes(), data)
        self.assertFalse((self.engine/ep.STATE).exists())


if __name__ == "__main__":
    unittest.main()

"""Offline checks with WLG_NVIDIA_SOURCE, WLG_GLM and optional WLG_UE_SOURCE/WLG_UE_SYNTAX_RSP."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "Integrated")]
import native
import temporal_build
import temporal_patch


class LensTest(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("WLG_GLM") and shutil.which("clang++"), "requires GLM and clang++")
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "lens"
            subprocess.run(["clang++", "-std=c++20", "-I", os.environ["WLG_GLM"],
                            HERE / "temporal_lens_test.cpp", "-o", binary], check=True)
            subprocess.run([binary], check=True)


@unittest.skipUnless(os.environ.get("WLG_NVIDIA_SOURCE"), "requires the pinned NVIDIA sources")
class TemporalPatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.project = Path(tmp.name).resolve() / "TemporalForest"
        cls.vendor = cls.project / temporal_build.VENDOR
        cls.plugin = cls.project / temporal_build.PLUGIN
        cls.ue = cls.plugin / "Source/WLGNativeForest/Private"
        cls.nv = cls.vendor / "src"
        source = Path(os.environ["WLG_NVIDIA_SOURCE"]).resolve(strict=True)
        origin = native.HERE / "Plugin"
        originals = [source / name for name in native.scene_patch.PATCHES]
        originals += [source / "src/renderer/renderer.cpp", source / "shaders/forest/raytrace_forest_utils.h"]
        originals += [path for path in origin.rglob("*") if path.is_file()]
        cls.before = {path: native.sha(path) for path in originals}
        shutil.copytree(origin, cls.plugin)
        native.stage_sample(source, cls.vendor)
        temporal_patch.apply(cls.plugin, cls.vendor)

    def test_projection_and_shared_abi(self):
        for name in ("WLGForestABI.h", "WLGTemporalLens.h", "WLGForestLight.h"):
            self.assertEqual((self.ue / name).read_bytes(), (self.nv / name).read_bytes())
        abi = (self.ue / "WLGForestABI.h").read_text()
        self.assertIn("WLG_ABI = 3", abi)
        self.assertIn("sizeof(WLGFrame)==372", abi)
        plugin = (self.ue / "WLGNativeForest.cpp").read_text()
        for header in temporal_patch.WINTER_HEADERS:
            # The patcher writes UTF-8 with LF even on a CRLF checkout.
            expected = (temporal_patch.WINTER / header).read_text(encoding="utf-8").encode("utf-8")
            self.assertEqual((self.ue / header).read_bytes(), expected, header)
        rules = (self.ue.parent / "WLGNativeForest.Build.cs").read_text()
        self.assertIn('"MeshDescription"', rules)
        self.assertIn('"StaticMeshDescription"', rules)
        self.assertIn('"ProceduralMeshComponent"', rules)
        import json
        dependencies = json.loads((self.plugin / "WLGNativeForest.uplugin").read_text())["Plugins"]
        self.assertIn({"Name": "ProceduralMeshComponent", "Enabled": True}, dependencies)
        self.assertIn("TestLocale.Start();", plugin)
        self.assertIn("TestLocale.Stop();", plugin)
        self.assertEqual((self.ue / "WLGTestLocale.h").read_text(encoding="utf-8"),
                         (HERE / "WLGTestLocale.h").read_text(encoding="utf-8"))
        self.assertIn("GetTemporalAAJitter()", plugin)
        self.assertIn("WLG_TEMPORAL abi=3 TSR=1", plugin)
        self.assertIn("UWorld::RemovePIEPrefix(Name) == Map", plugin)
        self.assertNotIn("World->GetPackage()->GetName() != Map", plugin)
        self.assertIn("FWorldDelegates::OnWorldCleanup.AddRaw", plugin)
        self.assertIn("FWorldDelegates::OnWorldCleanup.RemoveAll", plugin)
        self.assertIn("Started = LoggedJitter = false;", plugin)
        self.assertIn("Verified.store(false);", plugin)
        self.assertIn("Args->WLGShift", plugin)
        self.assertIn("Frame.lighting = Lighting.Read();", plugin)
        self.assertIn("Lighting.UpdateFog(UseNative);", plugin)
        self.assertIn("Lighting.Reset();", plugin)
        self.assertIn("WLG_EDITOR remainingCompilations=", plugin)
        self.assertIn("WLG_VIEW manual=", plugin)
        self.assertIn("WLG_STOP stage=done", plugin)
        self.assertIn("WLGCancelStart", (self.ue / "WLGPlatform.cpp").read_text())
        self.assertIn("WLGCancelStart", (self.nv / "WLGRenderer.cpp").read_text())
        self.assertIn("Frame.nearClipM =", plugin)
        shader = (self.plugin / "Shaders/WLGResolve.usf").read_text()
        self.assertIn("1.0 + WLGShift)", shader)
        self.assertIn("WLGHits.Load(int3(int2(pixel), 0))", shader)
        self.assertIn("WLGStability", shader)
        self.assertIn("abs(other.a - hit.a)", shader)
        self.assertIn("WLG_RANGE", (self.nv / "WLGRenderer.cpp").read_text())
        renderer = (self.nv / "renderer/renderer.cpp").read_text()
        self.assertIn("WLGTemporal::RayProjection(proj, rayLens)", renderer)
        self.assertIn("glm::inverse(rayProjection)", renderer)
        self.assertIn("wlg_host::lens = view.lens", (self.nv / "WLGRenderer.cpp").read_text())
        raygen = (self.vendor / "shaders/renderer/raytrace_beauty_gi.rgen.hlsl").read_text()
        self.assertEqual(raygen.count("const vec2 jitteredPixel = pixelCenter;"), 1)
        normals = (self.vendor / "shaders/forest/raytrace_forest_utils.h").read_text()
        self.assertIn("retain the hit normal at every LOD", normals)
        self.assertNotIn("if(isCoarseFoliage)", normals)

    def test_isolation_and_reapplication(self):
        snapshot = temporal_build._patched(native, self.project)
        with self.assertRaises(ValueError):
            temporal_patch.apply(self.plugin, self.vendor)
        with self.assertRaises(ValueError):
            temporal_patch.apply(native.HERE / "Plugin", self.vendor)
        self.assertEqual(snapshot, temporal_build._patched(native, self.project))
        self.assertEqual(self.before, {path: native.sha(path) for path in self.before})

    @unittest.skipUnless(os.environ.get("WLG_UE_SOURCE") and os.environ.get("WLG_UE_SYNTAX_RSP")
                         and shutil.which("clang++"), "requires UE headers and a local syntax response file")
    def test_ue_plugin_syntax(self):
        rsp = Path(os.environ["WLG_UE_SYNTAX_RSP"]).resolve(strict=True)
        base = Path(os.environ["WLG_UE_SOURCE"])
        subprocess.run(["clang++", "-fsyntax-only", "@" + str(rsp), "-Werror=c++11-narrowing",
                        "-IRuntime/LevelSequence/Public",
                        "-I../Intermediate/Build/Mac/UnrealEditor/Inc/LevelSequence/UHT",
                        "-DLEVELSEQUENCE_API=DLLIMPORT", self.ue / "WLGNativeForest.cpp"],
                       check=True, cwd=base / "Source" if (base / "Source").is_dir() else base)

    def test_resolve_shader(self):
        # Compile the actual staged pixel shader, substituting only the uniform
        # that Common.ush normally exposes through UE's generated preamble.
        source = (self.plugin / "Shaders/WLGResolve.usf").read_text().replace(
            '#include "/Engine/Private/Common.ush"', 'cbuffer Camera { float PreExposure; };'
        ).replace("View.PreExposure", "PreExposure")
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            if shutil.which("dxc"):
                shader = dest / "resolve.hlsl"
                shader.write_text(source)
                subprocess.run(["dxc", "-T", "ps_6_6", "-E", "MainPS", "-HV", "2021", "-WX",
                                "-Fo", dest / "resolve.dxil", shader], check=True)
                return
            from test_forest_lighting import compile_cpp, _DXC
            base = Path(os.environ.get("WLG_UE_SOURCE", ""))
            engine = base.parent if base.name == "Source" else base
            lib = engine / "Binaries/ThirdParty/ShaderConductor/Mac"
            headers = engine / "Source/ThirdParty/ShaderConductor/ShaderConductor/External/DirectXShaderCompiler/include/dxc"
            if not (lib / "libdxcompiler.dylib").is_file() or not (headers / "dxcapi.h").is_file():
                self.skipTest("requires dxc or Unreal ShaderConductor for Mac")
            compile_cpp(dest / "dxc", _DXC.replace("cs_6_6", "ps_6_6").replace('L"main"', 'L"MainPS"'),
                        "-I", headers, "-L", lib, "-ldxcompiler", "-Wl,-rpath," + str(lib))
            subprocess.run([dest / "dxc"], input=source, text=True, check=True)


if __name__ == "__main__":
    unittest.main()

"""Offline Windows build fixtures. Run python3 -I -B Setup/RTX/Temporal/test_temporal_build.py."""
from contextlib import ExitStack, redirect_stdout
import io
import json
from pathlib import Path
import subprocess as sp
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import temporal_build as builder
import native as n


def write(path, data=b"x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


class TemporalTest(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(redirect_stdout(io.StringIO()))
        base = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.native = base / "Local/NativeForest"
        self.project = base / "Local/TemporalForest"
        self.engine = base / "Engine Source"
        self.exe = write(self.engine / "Engine/Binaries/Win64/UnrealEditor.exe")
        write(self.exe.with_name("ShaderCompileWorker.exe"))
        here = base / "Temporal"
        self.patch = write(here / "temporal_patch.py")
        self.lens = write(here / "WLGTemporalLens.h")
        write(self.native / n.STAMP)
        write(self.native / "WLGForest.uproject")
        write(self.native / "Source/WLGForest.cpp")
        write(self.native / "Config/DefaultGame.ini")
        write(self.native / "Content/Snow.umap")
        write(self.native / "Scenes/Other/WLG.nvforest")
        self.scene = write(self.native / "Scenes/Ice-123/WLG.nvforest")
        write(self.scene.parent / "Cache/old.bin")
        write(self.scene.parent / "WLG-Bridge.json",
              json.dumps({"digests": {self.scene.name: n.sha(self.scene)}}).encode())
        self.base = (self.exe, "/Game/WLG_Dusk/Maps/L_Ice", self.scene)
        self.original = n.sha(self.scene)
        self.vendor = self.project / builder.VENDOR
        self.commands = []
        self.failure = False

        def stage(source, destination):
            for name in ("src/WLGRenderer.cpp", "shaders/forest.h", "CMakeLists.txt",
                         "libs/ommlod/shaders/bake.hlsl"):
                write(destination / name)

        def apply(plugin, vendor):
            self.assertTrue((plugin / "Shaders/WLGResolve.usf").is_file())
            write(plugin / "Source/Temporal.h")
            write(vendor / "src/Temporal.hpp")

        stack.enter_context(patch.dict(sys.modules, temporal_patch=SimpleNamespace(apply=apply)))
        stack.enter_context(patch.object(n, "PROJECT", self.native))
        stack.enter_context(patch.object(builder, "HERE", here))
        stack.enter_context(patch.object(builder.display, "ensure_idle"))
        stack.enter_context(patch.object(builder.display, "check_build", return_value=self.base))
        tools = base / "git", base / "cmake", "Visual Studio 17 2022", "VS"
        stack.enter_context(patch.object(n.nv, "prerequisites", return_value=tools))
        self.download = stack.enter_context(patch.object(n, "download_sample", return_value=base / "src"))
        stack.enter_context(patch.object(n, "stage_sample", side_effect=stage))
        stack.enter_context(patch.object(n, "run", side_effect=self.run_command))

    def run_command(self, cmd, cwd, *args, **kwargs):
        self.commands.append(cmd)
        if cmd[1] == "-S":
            self.assertEqual(cwd, self.vendor)
            write(cwd / "_build/NVIDIA.vcxproj")
        elif cmd[1] == "--build":
            self.assertEqual(cwd, self.vendor)
            self.assertIn("NVIDIA", cmd)
            for name in n.RUNTIME:
                write(cwd / n.BIN / name, b"WLGStart\0WLGRender\0WLGStop\0")
        else:
            self.assertEqual(cwd, self.engine)
            self.assertEqual(cmd[1:4], ["WLGForestEditor", "Win64", "Development"])
            self.assertIn("-Project=" + str(self.project / builder.DESCRIPTOR), cmd)
            self.assertIn("-NoEngineChanges", cmd)
            if self.failure:
                raise sp.CalledProcessError(6, cmd)
            for folder, name in ((self.project, "WLGForest"),
                                 (self.project / builder.PLUGIN, "WLGNativeForest")):
                write(folder / "Binaries/Win64" / f"UnrealEditor-{name}.dll")
                write(folder / "Binaries/Win64/UnrealEditor.modules")

    def test_isolated_build_and_verification(self):
        builder.build(n)
        self.assertIn("-NoDebugInfo", self.commands[-1])
        self.assertIn("-NoLinkerDebugInfo", self.commands[-1])
        project, scene = builder.verify(n, *self.base)
        self.assertEqual(project, self.project)
        self.assertEqual(scene, project / "Scenes/Ice-123/WLG.nvforest")
        self.assertEqual(list((scene.parent / "Cache").iterdir()), [])
        self.assertFalse((project / "Scenes/Other").exists())
        self.assertFalse((self.native / "Plugins").exists())
        self.assertFalse((self.native / "External").exists())
        self.assertEqual(n.sha(self.scene), self.original)
        write(scene.parent / "Cache/new.bin")
        builder.verify(n, *self.base)
        with self.assertRaises(ValueError):
            builder.verify(n, self.exe, "Other", self.scene)
        for path in (scene, self.vendor / n.BIN / n.RUNTIME[0],
                     project / builder.PLUGIN / "Shaders/WLGResolve.usf", self.vendor / "src/Temporal.hpp",
                     self.patch, self.lens, self.native / n.STAMP):
            with self.subTest(path=path):
                data = path.read_bytes()
                write(path, b"tampered")
                with self.assertRaises(ValueError):
                    builder.verify(n, *self.base)
                write(path, data)

    def test_editor_changes_survive_reopen_and_bridge_revision(self):
        builder.build(n)
        level = write(self.project / "Content/Snow.umap", b"edited level")
        pickup = write(self.project / "Content/Props/BP_Wood.uasset", b"Blueprint")
        config = write(self.project / "Config/DefaultInput.ini", b"new controls")
        builder.verify(n, *self.base)
        builder.build(n)
        write(self.lens, b"revision")
        builder.build(n)
        builder.verify(n, *self.base)
        self.assertEqual(level.read_bytes(), b"edited level")
        self.assertEqual(pickup.read_bytes(), b"Blueprint")
        self.assertEqual(config.read_bytes(), b"new controls")
        self.assertEqual((self.native / "Content/Snow.umap").read_bytes(), b"x")

    def test_conflicting_editor_changes_are_never_overwritten(self):
        builder.build(n)
        level = write(self.project / "Content/Snow.umap", b"editor")
        write(self.native / "Content/Snow.umap", b"incoming")
        with self.assertRaisesRegex(ValueError, "Both projects changed"):
            builder.build(n)
        self.assertEqual(level.read_bytes(), b"editor")
        self.assertTrue((self.project / builder.STAMP).is_file())

    def test_interrupted_build_reuses_only_own_cache(self):
        self.failure = True
        with self.assertRaises(sp.CalledProcessError):
            builder.build(n)
        with self.assertRaises(ValueError):
            builder.verify(n, *self.base)
        cache = write(self.vendor / "_build/_deps/preserved")
        self.failure = False
        builder.build(n, compact=False)
        self.assertNotIn("-NoDebugInfo", self.commands[-1])
        self.assertNotIn("-NoLinkerDebugInfo", self.commands[-1])
        self.assertTrue(cache.exists())
        self.assertEqual(self.download.call_count, 1)
        builder.verify(n, *self.base)

    def test_unmarked_directory_is_not_used(self):
        existing = write(self.project / "Content/private.txt")
        with self.assertRaises(ValueError):
            builder.build(n)
        self.assertEqual(existing.read_bytes(), b"x")
        self.download.assert_not_called()

    def test_new_patch_keeps_old_project(self):
        builder.build(n)
        write(self.patch, b"new")
        builder.build(n)
        previous, = self.project.parent.glob("TemporalForest-Previous-*")
        self.assertTrue((previous / builder.STAMP).exists())
        self.assertEqual(self.download.call_count, 2)
        builder.verify(n, *self.base)

    def test_linked_source_refused(self):
        try:
            (self.native / "Source/link").symlink_to(self.native / n.STAMP)
        except OSError:
            self.skipTest("Symlinks not available")
        with self.assertRaises(ValueError):
            builder.build(n)
        self.assertFalse(self.project.exists())


if __name__ == "__main__":
    unittest.main()

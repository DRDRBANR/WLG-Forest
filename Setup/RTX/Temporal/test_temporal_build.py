"""Offline Windows build fixtures. Run python3 -I -B Setup/RTX/Temporal/test_temporal_build.py."""
from contextlib import ExitStack, redirect_stdout
import codecs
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
        for name in builder.PATCH_FILES:
            write(here / name)
        self.patch = write(here / "temporal_patch.py")
        self.lens = write(here / "WLGTemporalLens.h")
        write(self.native / n.STAMP)
        write(self.native / builder.DESCRIPTOR, b'{"FileVersion":3,"EngineAssociation":""}\n')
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
            for name in builder.VENDOR_CHECKS:
                write(destination / name.relative_to(builder.VENDOR))
            for name in ("src/WLGRenderer.cpp", "shaders/forest.h", "CMakeLists.txt",
                         "libs/ommlod/shaders/bake.hlsl"):
                write(destination / name)

        def apply(plugin, vendor):
            self.assertTrue((plugin / "Shaders/WLGResolve.usf").is_file())
            write(plugin / "Source/Temporal.h")
            write(vendor / "src/Temporal.hpp", self.patch.read_bytes())
            if self.patch.read_bytes() == b"new":
                write(vendor / "src/Added.hpp", b"v3")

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
            self.assertNotIn("-NoEngineChanges", cmd)
            self.assertEqual(cmd[-2:], ["-WaitMutex", "-NoHotReloadFromIDE"])
            if self.failure:
                raise sp.CalledProcessError(5, cmd)
            for folder, name in ((self.project, "WLGForest"),
                                 (self.project / builder.PLUGIN, "WLGNativeForest")):
                write(folder / "Binaries/Win64" / f"UnrealEditor-{name}.dll")
                write(folder / "Binaries/Win64/UnrealEditor.modules")

    def test_story_room_guard_preserves_custom_controller(self):
        rel = "Source/WLGForest/WLGForest.cpp"
        old = b"    if (bReset || At.Z < -300.0 || bOutside) {}\r\n"
        source = write(self.native/rel, old)
        dest = write(self.project/rel, old)
        builder.install_story_floor(n,self.project)
        patched = dest.read_bytes()
        self.assertIn(b'ActorHasTag(TEXT("WLG_FinaleRoom"))',patched)
        self.assertIn(b'At.Z < -300.0 && !bStoryRoom',patched)
        self.assertIn(b'At.X >= -500.0 && At.X <= 565.0 && FMath::Abs(At.Y) <= 450.0',patched)
        self.assertIn(b'At.Z >= -6000.0 && At.Z <= -5500.0',patched)
        self.assertEqual(source.read_bytes(),old)
        self.assertEqual(next((self.project/"Saved/Backups").glob("*.cpp.bak")).read_bytes(),old)
        builder.install_story_floor(n,self.project)
        self.assertEqual(dest.read_bytes(),patched)
        dest.write_bytes(b"// local edit\n"+old)
        with self.assertRaisesRegex(ValueError,"локальная правка"):
            builder.install_story_floor(n,self.project)
        self.assertEqual(dest.read_bytes(),b"// local edit\n"+old)

    def test_decision_key_migrates_only_known_story_controller(self):
        rel = "Source/WLGForest/WLGForest.cpp"
        old = (b"const bool bReset = WasInputKeyJustPressed(EKeys::R);\r\n"
               b"    if (bReset || At.Z < -300.0 || bOutside) {}\r\n")
        source = write(self.native/rel, old)
        for legacy, old_room in ((True, False), (False, True), (True, True)):
            with self.subTest(legacy=legacy, old_room=old_room):
                prior = builder.story_floor(old, legacy=legacy, old_room=old_room)
                if old_room:
                    self.assertIn(b'FMath::Abs(At.X) < 400.0 && FMath::Abs(At.Y) < 400.0', prior)
                    self.assertIn(b'At.Z >= -6000.0 && At.Z <= -5680.0', prior)
                self.assertEqual(b'WLG_Decision' in prior, not legacy)
                dest = write(self.project/rel, prior)
                builder.install_story_floor(n, self.project)
                patched = dest.read_bytes()
                self.assertEqual(patched, builder.story_floor(old))
                self.assertIn(b'!Walker->ActorHasTag(TEXT("WLG_Decision")) && WasInputKeyJustPressed(EKeys::R)', patched)
                self.assertIn(b'ActorHasTag(TEXT("WLG_FinaleRoom"))', patched)
                self.assertEqual(source.read_bytes(), old)
                backup = self.project / "Saved/Backups" / f"WLGForest-{n.engine_patch.digest(prior)[:16]}.cpp.bak"
                self.assertEqual(backup.read_bytes(), prior)
                dest.write_bytes(prior+b"// custom")
                with self.assertRaisesRegex(ValueError, "локальная правка"):
                    builder.install_story_floor(n, self.project)
                self.assertEqual(dest.read_bytes(), prior+b"// custom")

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

    def test_retry_ubt_with_editor_resaved_project(self):
        self.failure = True
        with self.assertRaises(sp.CalledProcessError):
            builder.build(n)
        self.failure = False
        path = self.project / builder.DESCRIPTOR
        baseline = (self.native / builder.DESCRIPTOR).read_bytes()
        text = ('{\r\n  "FileVersion": 3, // редактор\r\n'
                '  "Description": "WLG — зима // /* тест */",\r\n'
                '  "Plugins": [ { "Name":"Extra", "Enabled":true, }, ], /* сохранить */\r\n}\r\n')
        original = codecs.BOM_UTF16_LE + text.encode("utf-16-le")
        self.assertTrue(original.startswith(b"\xff\xfe"))
        write(path, original)
        level = write(self.project / "Content/Snow.umap", b"edited level")
        cache = write(self.vendor / "_build/_deps/DLSS/keep", b"cached")
        prior_commands = len(self.commands)

        def check_before_build(*args, **kwargs):
            self.assertEqual(path.read_bytes(), text.encode("utf-8"))
            self.run_command(*args, **kwargs)

        with patch.object(n, "run", side_effect=check_before_build), redirect_stdout(io.StringIO()) as out:
            builder.build(n)
        self.assertIn("UTF-16 -> UTF-8", out.getvalue())
        self.assertGreater(len(self.commands), prior_commands)
        self.assertEqual(self.download.call_count, 1)
        self.assertEqual(level.read_bytes(), b"edited level")
        self.assertEqual(cache.read_bytes(), b"cached")
        self.assertEqual((self.native / builder.DESCRIPTOR).read_bytes(), baseline)
        builder.verify(n, *self.base)
        # A later editor Save All may do the same, without any bridge upgrade.
        write(path, original)
        builder.ensure_project_utf8(n, self.project)
        self.assertEqual(path.read_bytes(), text.encode("utf-8"))
        backups = list((self.project / "Saved/Backups").glob("*.bak"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), original)
        builder.verify(n, *self.base)

    def test_descriptor_boms_and_unchanged_utf8(self):
        text = '{"FileVersion": 3, "Description":"WLG — снег"}\n'
        for bom, encoding in ((codecs.BOM_UTF16_BE, "utf-16-be"),
                              (codecs.BOM_UTF32_LE, "utf-32-le"),
                              (codecs.BOM_UTF32_BE, "utf-32-be")):
            path = write(self.project / builder.DESCRIPTOR, bom + text.encode(encoding))
            builder.ensure_project_utf8(n, self.project)
            self.assertEqual(path.read_bytes(), text.encode())
        for bom in (b"", codecs.BOM_UTF8):
            raw = bom + text.encode()
            write(path, raw)
            with patch.object(n.engine_patch, "write") as store:
                builder.ensure_project_utf8(n, self.project)
                store.assert_not_called()
            self.assertEqual(path.read_bytes(), raw)
        with self.assertRaisesRegex(ValueError, "destination"):
            builder.ensure_project_utf8(n, self.native)

    def test_invalid_descriptor_stops_before_cmake(self):
        builder.build(n)
        count = len(self.commands)
        for bad in (b"\xff\x00", b"\xff\xfe{", b"", b"\xff\xfe\x00\x00A",
                    '{"FileVersion":'.encode("utf-16"), '[]'.encode("utf-16")):
            path = write(self.project / builder.DESCRIPTOR, bad)
            with self.assertRaisesRegex(ValueError, "WLGForest.uproject"):
                builder.build(n)
            self.assertEqual(len(self.commands), count)
            self.assertEqual(path.read_bytes(), bad)
            self.assertFalse((self.project / "Saved/Backups").exists())

    def test_descriptor_backup_is_required_and_edits_win(self):
        original = '{"FileVersion":3}'.encode("utf-16")
        path = write(self.project / builder.DESCRIPTOR, original)
        with patch.object(n.engine_patch, "write", side_effect=OSError("sharing violation")):
            with self.assertRaises(OSError):
                builder.ensure_project_utf8(n, self.project)
        self.assertEqual(path.read_bytes(), original)
        backup, = (self.project / "Saved/Backups").glob("*.bak")
        self.assertEqual(backup.read_bytes(), original)
        write(backup, b"different")
        with self.assertRaisesRegex(ValueError, "резервную копию"):
            builder.ensure_project_utf8(n, self.project)
        self.assertEqual(backup.read_bytes(), b"different")
        self.assertEqual(path.read_bytes(), original)
        write(backup, original)
        read = Path.read_bytes

        def concurrent_edit(file):
            if file == backup:
                write(path, b"saved by the editor")
            return read(file)

        with patch.object(Path, "read_bytes", concurrent_edit), self.assertRaisesRegex(ValueError, "изменился"):
            builder.ensure_project_utf8(n, self.project)
        self.assertEqual(path.read_bytes(), b"saved by the editor")

    def test_nanite_update_checks_all_inputs_and_preserves_user_materials(self):
        source = self.project.parents[1] / "Unreal"
        cabin = Path("Content/WLG_Prototype/Cabin/Cabin/Materials")
        revisions = {}
        for name in ("Stone", "Timber", "Frame"):
            rel = cabin / (name + ".uasset")
            key = rel.relative_to("Content").with_suffix("").as_posix()
            old = write(self.project / rel, b"old")
            new = write(source / rel, b"new")
            revisions[key] = (n.sha(old), n.sha(new))
        folder = self.project / cabin
        write(folder / "Frame.uasset", b"user edits")
        with patch.object(n, "ROOT", source.parent), patch.object(n.preview, "read_json", return_value=revisions):
            with self.assertRaises(ValueError):
                builder.update_nanite_materials(n, self.native)
            bad = write(source / cabin / "Timber.uasset", b"missing LFS object")
            with self.assertRaisesRegex(ValueError, "Git LFS"):
                builder.update_nanite_materials(n, self.project)
            self.assertEqual((folder / "Stone.uasset").read_bytes(), b"old")
            write(bad, b"new")
            builder.update_nanite_materials(n, self.project)
            self.assertEqual((folder / "Stone.uasset").read_bytes(), b"new")
            self.assertEqual((folder / "Frame.uasset").read_bytes(), b"user edits")
            with patch.object(n.engine_patch, "write") as writer:
                builder.update_nanite_materials(n, self.project)
                writer.assert_not_called()

    def test_haze_update_preserves_cached_build_and_user_maps(self):
        maps = Path("Content/WLG_Dusk/Maps")
        source = self.project.parents[1] / "Unreal"
        revisions = {}
        for level in ("BlueHour", "Ridge"):
            rel = maps / f"L_{level}.umap"
            original = write(self.native / rel, b"old" + level.encode())
            updated = write(source / rel, b"new" + level.encode())
            revisions[level] = (n.sha(original), n.sha(updated))
        builder.build(n)
        stamp = self.project / builder.STAMP
        signature = stamp.read_bytes()
        blue, ridge = [self.project / maps / f"L_{k}.umap" for k in revisions]
        cache = write(self.vendor / "_build/_deps/DLSS/keep")
        with patch.object(n, "ROOT", source.parent), patch.object(builder, "FOG_MAPS", revisions):
            with self.assertRaises(ValueError):
                builder.update_fog_maps(n, self.native)
            write(ridge, b"my saved level")
            builder.update_fog_maps(n, self.project)
            self.assertEqual(blue.read_bytes(), b"newBlueHour")
            self.assertEqual(ridge.read_bytes(), b"my saved level")
            blue.unlink()
            write(ridge, b"oldRidge")
            builder.update_fog_maps(n, self.project)
            self.assertFalse(blue.exists())
            self.assertEqual(ridge.read_bytes(), b"newRidge")
            with patch.object(n.engine_patch, "write") as writer:
                builder.update_fog_maps(n, self.project)
                writer.assert_not_called()
            write(blue, b"oldBlueHour")
            write(source / maps / blue.name, b"missing LFS object")
            with self.assertRaisesRegex(ValueError, "Git LFS"):
                builder.update_fog_maps(n, self.project)
            self.assertEqual(blue.read_bytes(), b"oldBlueHour")
        builder.verify(n, *self.base)
        self.assertEqual(stamp.read_bytes(), signature)
        self.assertTrue(cache.exists())
        self.assertEqual(self.download.call_count, 1)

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

    def test_failed_build_with_updated_patch_reuses_cache_and_reports_first_error(self):
        error = "WLGWeather.h(177,57): error C2397: ????? double -> float"

        def fail(*args):
            log = args[-1]
            log.write("warning C4244: previous warning\n" + error + "\n")
            log.write("WLGWeather.h(178,34): error C2397: later error\n[15/18] WriteMetadata\n")
            raise sp.CalledProcessError(6, "Build.bat")

        with patch.object(builder, "_compile", side_effect=fail), redirect_stdout(io.StringIO()) as output:
            with self.assertRaises(sp.CalledProcessError) as failure:
                builder.build(n)
        self.assertEqual(failure.exception.returncode, 6)
        self.assertIn(error, output.getvalue())
        self.assertNotIn("later error", output.getvalue())
        self.assertFalse((self.project / builder.STAMP).exists())
        cached = write(self.vendor / "_build/_deps/DLSS/keep", b"cached")
        authored = write(self.project / "Content/Cabin.umap", b"edited level")
        write(self.patch, b"new")
        builder.build(n)
        builder.verify(n, *self.base)
        self.assertEqual((self.vendor / "src/Temporal.hpp").read_bytes(), b"new")
        self.assertEqual(cached.read_bytes(), b"cached")
        self.assertEqual(authored.read_bytes(), b"edited level")
        self.assertFalse(list(self.project.parent.glob("TemporalForest-Previous-*")))

    def legacy_marker(self):
        marker = self.project / builder.STAGED
        data = json.loads(marker.read_bytes())
        data["inputs"]["builder"] = "b3288ebfd89bb57aa60b1401b6a29e46a9bcf2f807413a7579018ae5f499c180"
        write(marker, json.dumps(data).encode())
        return marker

    def test_resume_cbffc50_after_engine_change(self):
        self.failure = True
        with self.assertRaises(sp.CalledProcessError) as error:
            builder.build(n)
        self.assertEqual(error.exception.returncode, 5)
        self.assertFalse((self.project / builder.STAMP).exists())
        marker = self.legacy_marker()
        original = marker.read_bytes()
        cache = write(self.vendor / "_build/_deps/DLSSRR-310.9.1/keep")
        self.failure = False
        self.commands.clear()
        builder.build(n)
        self.assertEqual(self.commands[-1][5:], ["-NoDebugInfo", "-NoLinkerDebugInfo",
                                                "-WaitMutex", "-NoHotReloadFromIDE"])
        self.assertEqual(self.download.call_count, 1)
        self.assertEqual(marker.read_bytes(), original)
        self.assertTrue(cache.exists())
        self.assertFalse(list(self.project.parent.glob("TemporalForest-Previous-*")))
        builder.verify(n, *self.base)

    def test_completed_cbffc50_verifies_only_with_matching_inputs(self):
        builder.build(n)
        marker = self.legacy_marker()
        stamp = self.project / builder.STAMP
        manifest = json.loads(stamp.read_bytes())
        manifest["inputs"] = n.sha(marker)
        write(stamp, json.dumps(manifest).encode())
        builder.verify(n, *self.base)
        write(self.lens, b"changed")
        with self.assertRaisesRegex(ValueError, "Temporal inputs changed"):
            builder.verify(n, *self.base)

    def test_unmarked_directory_is_not_used(self):
        existing = write(self.project / "Content/private.txt")
        with self.assertRaises(ValueError):
            builder.build(n)
        self.assertEqual(existing.read_bytes(), b"x")
        self.download.assert_not_called()

    def test_unchanged_patch_avoids_second_content_scan_but_verifies_before_launch(self):
        builder.build(n)
        with patch.object(builder, "_inputs", wraps=builder._inputs) as inputs:
            self.assertIsNone(builder.editor_upgrade(n, *self.base))
            inputs.assert_not_called()
            builder.verify(n, *self.base)
            inputs.assert_called_once()
        write(self.native / "Content/Snow.umap", b"changed baseline")
        self.assertIsNone(builder.editor_upgrade(n, *self.base))
        with self.assertRaisesRegex(ValueError, "Temporal inputs changed"):
            builder.verify(n, *self.base)

    def test_new_patch_keeps_editor_profile_and_caches(self):
        builder.build(n, compact=False)
        cached = write(self.vendor / "_build/_deps/DLSS/keep", b"cached")
        authored = write(self.project / "Content/Cabin.umap", b"edited level")
        baked = write(self.project / "Scenes/Ice-123/Cache/user.bin", b"LOD")
        self.assertIsNone(builder.editor_upgrade(n, *self.base))
        write(self.patch, b"new")
        self.assertIs(builder.editor_upgrade(n, *self.base), False)
        builder.build(n, compact=False)
        self.assertEqual((self.vendor / "src/Temporal.hpp").read_bytes(), b"new")
        self.assertEqual((self.vendor / "src/Added.hpp").read_bytes(), b"v3")
        self.assertEqual(cached.read_bytes(), b"cached")
        self.assertEqual(authored.read_bytes(), b"edited level")
        self.assertEqual(baked.read_bytes(), b"LOD")
        self.assertFalse(list(self.project.parent.glob("TemporalForest-Previous-*")))
        builder.verify(n, *self.base)

    def test_update_failure_rolls_back_generated_files_and_stamp(self):
        builder.build(n)
        write(self.patch, b"new")
        original = n.engine_patch.write
        def guarded(path, data):
            if path == self.vendor / "src/Temporal.hpp":
                raise PermissionError("locked")
            original(path, data)
        with patch.object(n.engine_patch, "write", side_effect=guarded):
            with self.assertRaises(PermissionError):
                builder.build(n)
        self.assertFalse((self.vendor / "src/Added.hpp").exists())
        write(self.patch)
        builder.verify(n, *self.base)

    def test_v2_upgrade_refuses_edited_vendor_checks(self):
        builder.build(n)
        marker = self.legacy_marker()
        data = json.loads(marker.read_bytes())
        data["inputs"]["patch"] = {p: d for p, d in data["inputs"]["patch"].items()
                                   if p in ("temporal_patch.py", "WLGTemporalLens.h")}
        for name in builder.VENDOR_CHECKS:
            del data["patched"][name.as_posix()]
        write(marker, json.dumps(data).encode())
        stamp = self.project / builder.STAMP
        write(stamp, json.dumps({**json.loads(stamp.read_bytes()), "inputs": n.sha(marker)}).encode())
        self.assertIs(builder.editor_upgrade(n, *self.base), True)
        check = write(self.project / builder.VENDOR_CHECKS[0], b"local")
        with self.assertRaisesRegex(ValueError, "Local change"):
            builder.build(n)
        self.assertEqual(check.read_bytes(), b"local")
        write(check)
        builder.build(n)
        builder.verify(n, *self.base)

    def test_new_baseline_keeps_old_project(self):
        builder.build(n)
        write(self.native / n.STAMP, b"new baseline")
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

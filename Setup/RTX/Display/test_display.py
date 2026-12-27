"""Offline regression tests. Run python3 -B Setup/RTX/Display/test_display.py."""
from contextlib import redirect_stdout
import argparse
import io
import json
from pathlib import Path, PureWindowsPath
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "Integrated")]
import display
import native as n


class DisplayTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "Local/NativeForest"
        project = patch.object(n, "PROJECT", self.root)
        project.start()
        self.addCleanup(project.stop)
        self.logs = self.root / "Saved/Logs"
        self.logs.mkdir(parents=True)
        self.scene = self.root / "Scenes/BlueHour-123/WLG.nvforest"
        self.scene.parent.mkdir(parents=True)
        self.data = {"biome": "WLG-Plants", "cachePath": "Cache",
                     "camera": {"fov": 63}, "lights": {"enabled": False}}
        self.scene.write_text(json.dumps(self.data))
        self.level = display.MAP + "BlueHour"

    def test_log_evidence_including_failure_after_switch(self):
        log = self.logs / "Native-20261227-test.log"
        ok = (f"WLG_MAP {self.level} trees=6032\n"
              "WLG_GPU PTLAS=1 OMM=1 CLAS=1 hitSamples=61 frame=8\n"
              "WLG_SWITCH native trees=6032\nWLG_RESOLVE passes=3 size=1280x720\n")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(display.last_state(n), "UNCONFIRMED")
            for text in ("WLG_START", ok.replace("hitSamples=61", "hitSamples=0"), ok.splitlines()[1]):
                log.write_text(text)
                self.assertEqual(display.last_state(n), "UNCONFIRMED")
            log.write_text(ok)
            self.assertEqual(display.last_state(n), "GPU_HITS_AND_RESOLVE")
            for fail in ("WLG_REJECTED_FRAME", "WLG_FALLBACK", "WLG_ENGINE_PREVIEW_MISSING", "Fatal error:"):
                log.write_text(ok + fail)
                self.assertEqual(display.last_state(n), "FALLBACK_OR_ERROR")

    def test_display_request(self):
        project = PureWindowsPath("C:/With spaces/WLG-Forest/Local/NativeForest")
        for size, percent in [((1280, 720), 100), ((1920, 1080), 66.6666),
                              ((2560, 1440), 50), ((2560, 1600), 45),
                              ((3840, 2160), 33.3333), ((1920, 1200), 60)]:
            cmd = display.command(PureWindowsPath("C:/UE 5/UnrealEditor.exe"), project, self.level,
                                  project / "Scenes/Test/WLG.nvforest", project / "Test.log", size)
            for flag in ("-game", "-dx12", "-WLGNativeForest", "-fullscreen", "r.FullScreenMode=1",
                         f"-ResX={size[0]} -ResY={size[1]}", '-LogCmds="LogViewport Verbose"',
                         f"r.ScreenPercentage={percent:.4f}", "r.SecondaryScreenPercentage.GameViewport=100",
                         "-ini:Game:[WLGNativeForest]:Scene=Scenes/Test/WLG.nvforest", '-abslog="',
                         '-ExecCmds="', 'stat unit,stat fps"'):
                self.assertIn(flag, cmd)
            self.assertNotIn("-windowed", cmd)
            self.assertNotIn("-Res=", cmd)
            self.assertEqual(cmd.count("-ini:Input:[/Script/Engine.PlayerInput]:+DebugExecBindings="), 4)
            for key, value in (("F6", 50), ("F7", 75), ("F8", 100), ("F10", percent)):
                self.assertIn(f'(Key={key},Command="r.ScreenPercentage {value:.4f}")', cmd)
            self.assertNotIn("EnablePlugins", cmd)
        with self.assertRaises(ValueError):
            display.command(project, project, self.level, project / "../other.nvforest",
                            project / "Test.log", (1280, 720))

    def test_explicit_window_and_shortcuts(self):
        for separator in ("x", "X", "×", "х", "Х"):
            self.assertEqual(display.parse_window("1280" + separator + "720"), (1280, 720))
        for bad in ("0x720", "1280x0", "99999x1080", "1280x720wf", "1280x720|quit", "HD"):
            with self.assertRaises(argparse.ArgumentTypeError):
                display.parse_window(bad)
        cmd = display.command(self.root / "UE.exe", self.root, self.level, self.scene,
                              self.logs / "Native.log", (2560, 1600), (1280, 720))
        self.assertIn("-windowed -ResX=1280 -ResY=720", cmd)
        self.assertIn("[SystemSettings]:r.ScreenPercentage=100.0000", cmd)
        self.assertNotIn("-fullscreen", cmd)
        self.assertNotIn("-Res=", cmd)
        self.assertIn('(Key=F10,Command="r.ScreenPercentage 100.0000")', cmd)
        self.assertEqual(display.small_window((1920, 1080)), (1280, 720))
        self.assertLess(display.small_window((1280, 720))[1], 720)

    def test_internal_resolution_is_independent_of_window(self):
        args = (self.root / "UE.exe", self.root, self.level, self.scene, self.logs / "Native.log")
        for height, scale in ((360, 25), (720, 50), (900, 62.5), (1080, 75), (1440, 100), (2160, 100)):
            cmd = display.command(*args, (2560, 1440), render_height=height)
            self.assertIn("-fullscreen -ResX=2560 -ResY=1440", cmd)
            self.assertIn(f"[SystemSettings]:r.ScreenPercentage={scale:.4f}", cmd)
            self.assertIn(f'(Key=F10,Command="r.ScreenPercentage {scale:.4f}")', cmd)
            self.assertNotIn("setres", display.display_keys(scale).lower())
        self.assertEqual(display.scale_for(2560, 1600, 1080), 67.5)
        with self.assertRaises(ValueError):
            display.scale_for(1920, 1080, 0)

    def test_status_distinguishes_window_from_trace_resolution(self):
        log = self.logs / "Native-20261227-test.log"
        log.write_text("LogViewport: Verbose: Scene viewport resized to 1280x720, mode Windowed.\n"
                       "LogViewport: Verbose: Scene viewport resized to 2560x1440, mode WindowedFullscreen.\n"
                       "WLG_RESOLVE passes=600 size=1280x720\n")
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(display.last_state(n), "UNCONFIRMED")
        self.assertIn("2560x1440 WindowedFullscreen", out.getvalue())
        self.assertNotIn("1280x720 Windowed", out.getvalue())
        self.assertIn("WLG_RESOLVE passes=600 size=1280x720", out.getvalue())

    def test_profiles_keep_original_and_restore_on_failure(self):
        original = self.scene.read_bytes()
        for mode in ("1", "2", "3"):
            with display.lighting(self.scene, mode) as selected:
                doc = json.loads(selected.read_text())
                self.assertEqual(doc["camera"], self.data["camera"])
                self.assertEqual(selected.parent, self.scene.parent)
                if mode == "3":
                    self.assertEqual(selected, self.scene)
                else:
                    self.assertEqual(doc["rendering"]["maxDepth"], int(mode == "1"))
                    self.assertEqual(doc["lights"]["primaryOnlyNoShadows"], mode == "2")
            self.assertEqual(self.scene.read_bytes(), original)
        with (patch.object(display, "ensure_idle"),
              patch.object(display, "check_build", return_value=(self.root/"UE.exe", self.level, self.scene)),
              patch.object(display.sp, "Popen", side_effect=OSError("test")), redirect_stdout(io.StringIO())):
            with self.assertRaisesRegex(OSError, "test"):
                display.run(n, "1", (1920, 1080))
        self.assertEqual(list(self.scene.parent.iterdir()), [self.scene])
        self.assertEqual(self.scene.read_bytes(), original)

    def test_manifest_retry_does_not_skip_validation(self):
        expected = {"project": "test", "engine": str(self.root), "revision": n.UE_REV, "binaries": {}}
        denied = PermissionError(13, "busy", "WLGRenderer.dll")
        denied.winerror = 32
        with patch.object(n, "code_key", return_value="test"), patch.object(display.time, "sleep"):
            with patch.object(n, "build_manifest", side_effect=[denied, expected]) as read:
                display.verify_manifest(n, self.root, expected)
                self.assertEqual(read.call_count, 2)
            with patch.object(n, "build_manifest", side_effect=denied) as read:
                with self.assertRaisesRegex(ValueError, "WLGRenderer.dll"):
                    display.verify_manifest(n, self.root, expected)
                self.assertEqual(read.call_count, 4)
            with patch.object(n, "build_manifest", return_value={**expected, "binaries": {"bad": "file"}}):
                with self.assertRaises(ValueError):
                    display.verify_manifest(n, self.root, expected)
        (self.root / n.prepare.MARK).touch()
        with self.assertRaisesRegex(ValueError, "Status-Native"):
            display.check_build(n)

    def test_verify_cached_files(self):
        (self.root / "Config").mkdir()
        (self.root / "Config/DefaultGame.ini").write_text(
            f"[WLGNativeForest]\nMap={self.level}\nScene=Scenes/BlueHour-123/WLG.nvforest\n"
            "Trees=6032\nTerrainMinimum=0\n")
        folder = self.scene.parent
        paths = ["Height.exr", "Zones.png", "Canopy.png", "Snow.png", n.scene_patch.wlg_scatter.FILENAME,
                 *("WLG-Plants/" + k for k in n.scene_patch.wlg_biome.output_names())]
        (folder / "WLG-Plants").mkdir()
        for name in paths:
            (folder / name).write_bytes(b"fixture")
        (folder / "WLG-Bridge.json").write_text(json.dumps({
            "level": "BlueHour", "trees": 6032, "format": n.scene_patch.MARKER, "y0": 0,
            "digests": {k: n.sha(folder / k) for k in paths + [self.scene.name]}}))
        with redirect_stdout(io.StringIO()):
            self.assertEqual(display.validate_scene(n), (self.level, self.scene))
        (folder / "Zones.png").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Zones.png"):
            display.validate_scene(n)


if __name__ == "__main__":
    unittest.main()

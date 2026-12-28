"""Offline regression tests. Run python3 -B Setup/RTX/Display/test_display.py."""
from contextlib import redirect_stdout
import argparse
import io
import json
from pathlib import Path, PureWindowsPath
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "Integrated")]
import display
import native as n


class DisplayTest(unittest.TestCase):
    def setUp(self):
        # These tests use a mocked editor, independent of any actual Play session.
        queue = patch.object(display.ue_queue, "turn")
        self.turn = queue.start()
        self.addCleanup(queue.stop)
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

    def test_busy_process_is_identified_without_killing_it_or_dumping_arguments(self):
        response = Mock(returncode=19, stdout=b"73608 TemporalForest\r\n71 Unreadable\r\n")
        with (patch.dict(display.os.environ, SystemRoot="C:/Windows"),
              patch.object(display.sp, "run", return_value=response) as run):
            with self.assertRaisesRegex(ValueError, "PID 73608 .*TemporalForest.*PID 71 .*недоступны"):
                display.ensure_idle()
            code = run.call_args.args[0][-1]
            self.assertIn("Get-CimInstance", code)
            self.assertIn("WLGNativeForest", code)
            self.assertNotIn("Stop-Process", code)
            response.returncode = 1
            with self.assertRaisesRegex(ValueError, "проверить процессы"):
                display.ensure_idle()
            response.returncode = 0
            display.ensure_idle()

    def test_status_tracks_startup_and_shutdown_of_the_last_session(self):
        path = self.logs / "Native-M9-test.log"
        path.write_text("WLG_MAP map trees=1\nWLG_RUNTIME NVIDIA init stage 3/8\n"
                        "WLG_STOP stage=bootstrap_wait cancel=1\nWLG_RUNTIME WLG_STOP stage=queue_idle\n")
        out = io.StringIO()
        with redirect_stdout(out):
            display.last_state(n)
        self.assertIn("init stage 3/8", out.getvalue())
        self.assertIn("Последний этап остановки: WLG_STOP stage=queue_idle", out.getvalue())
        with path.open("a") as stream:
            stream.write("WLG_STOP stage=done\nWLG_SESSION_END\nWLG_MAP map trees=1\n"
                         "WLG_RUNTIME NVIDIA init stage 1/8\n")
        out = io.StringIO()
        with redirect_stdout(out):
            display.last_state(n)
        self.assertIn("init stage 1/8", out.getvalue())
        self.assertNotIn("WLG_STOP", out.getvalue())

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
            self.assertEqual(cmd.count("-ini:Input:[/Script/Engine.PlayerInput]:+DebugExecBindings="), 5)
            self.assertIn('(Key=B,Command="CsvProfile FRAMES=180"', cmd)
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
        self.turn.assert_called_once_with("Display-1")
        self.turn.return_value.__exit__.assert_called_once()
        self.assertEqual(list(self.scene.parent.iterdir()), [self.scene])
        self.assertEqual(self.scene.read_bytes(), original)

    def test_fast_profiles_do_not_change_bake_or_other_modes(self):
        self.data.update(visibility={"showTerrain": True, "showVegetation": True},
                         animation={"windStrength": 2, "playerWake": {"enabled": True, "radius": 1.35}},
                         lodControl={"adaptiveBudget": {"enabled": True}},
                         forestPtlasMaxInstanceCountPercentage=35)
        original = json.dumps(self.data)
        self.scene.write_text(original)
        for mode in ("1", "2", "3", "5", "6", "7", "8"):
            with self.subTest(mode=mode), display.lighting(self.scene, mode) as selected:
                data = json.loads(selected.read_text())
                for key in ("camera", "biome", "cachePath", "forestPtlasMaxInstanceCountPercentage"):
                    self.assertEqual(self.data[key], data[key])
                if mode not in ("5", "6"):
                    for key in ("lodControl", "visibility", "animation"):
                        self.assertEqual(self.data[key], data[key])
                    continue
                self.assertEqual(data["rendering"]["maxDepth"], 0)
                self.assertTrue(data["lights"]["primaryOnlyNoShadows"])
                self.assertEqual(data["visibility"], dict(showTerrain=False, showVegetation=True,
                                                          scatteredObjectsEnabled=False))
                self.assertEqual(data["lodControl"], dict(adaptiveBudget={"enabled": True},
                                                          lodSwitchDistanceFactor=0.8))
                anim = data["animation"]
                self.assertEqual(anim["animationStopDistance"], 18.0)
                self.assertEqual(anim["animate"], mode == "5")
                self.assertEqual(anim["windStrength"], 2 if mode == "5" else 0)
                self.assertEqual(anim["playerWake"], dict(enabled=mode == "5", radius=1.35))
        self.assertEqual(self.scene.read_text(), original)
        self.assertEqual(list(self.scene.parent.iterdir()), [self.scene])

    def test_optional_latency_controls_and_same_view_raster_comparison(self):
        args = (self.root / "UE.exe", self.root, self.level)
        flags = ("r.GTSyncType=1", "r.OneFrameThreadLag=1", "r.VSync=0", "bEnableMouseSmoothing=False")
        for scene in (self.scene, None):
            for enabled in (True, False):
                cmd = display.command(*args, scene, self.logs / "Test.log", (2560, 1440),
                                      render_height=900, low_latency=enabled)
                self.assertEqual("-WLGNativeForest" in cmd, scene is not None)
                self.assertEqual("Scene=" in cmd, scene is not None)
                self.assertIn(self.level + "?game=/Script/WLGForest.WLGWalkMode", cmd)
                self.assertIn("r.ScreenPercentage=62.5000", cmd)
                self.assertIn("-fullscreen -ResX=2560 -ResY=1440", cmd)
                self.assertNotIn("r.TSR.", cmd)
                for flag in flags:
                    self.assertEqual(flag in cmd, enabled)

    def test_temporal_aa_is_only_allowed_with_unreal_trees(self):
        args = (self.root / "UE.exe", self.root, self.level)
        cmd = display.command(*args, None, self.logs / "Raster.log", (2560, 1440), tsr=True)
        self.assertNotIn("r.Shadow.Virtual.Enable", cmd)
        self.assertNotIn("t.MaxFPS", cmd)
        self.assertNotIn("-WLGNativeForest", cmd)
        for flag in ("r.AntiAliasingMethod=4", "r.TSR.History.ScreenPercentage=100",
                     "r.TSR.ShadingRejection.Flickering=1", "r.TSR.ThinGeometryDetection=1"):
            self.assertIn("[SystemSettings]:" + flag, cmd)
        with self.assertRaisesRegex(ValueError, "TSR"):
            display.command(*args, self.scene, self.logs / "Native.log", (2560, 1440), tsr=True)

    def test_editor_launch_drives_tsr_without_game_overrides(self):
        project = self.root.with_name("TemporalForest")
        scene = project / "Scenes/WLG-Light-a125/WLG-Test-Dawn.nvforest"
        args = (self.root / "UnrealEditor.exe", project, self.level, scene,
                project / "Saved/Logs/Native-M9-a.log", (2560, 1440))
        with self.assertRaises(ValueError):
            display.command(*args, editor=True)
        editor = display.command(*args, tsr=True, temporal=True, editor=True)
        game = display.command(*args, tsr=True, temporal=True, render_height=900)
        self.assertIn('-ExecCmds="t.MaxFPS 60,', game)
        self.assertIn("[SystemSettings]:t.MaxFPS=60", editor)
        dynamic = "Engine.Python.IsPythonLifeCycleDynamic=1"
        self.assertIn("[SystemSettings]:" + dynamic, editor)
        self.assertNotIn(dynamic, game)
        authoring = display.command(*args, tsr=True, temporal=True, editor=True, editor_python=True)
        self.assertEqual(editor.replace("[SystemSettings]:" + dynamic + ",", ""), authoring)
        for cmd in (editor, game):
            self.assertEqual(cmd.count("[/Script/Engine.RendererSettings]:r.Shadow.Virtual.Enable=1"), 1)
            self.assertIn("[SystemSettings]:r.GPUCsvStatsEnabled=1", cmd)
            for flag in ("-WLGNativeForest", "-dx12", "r.AntiAliasingMethod=4",
                         "r.Translucency.EarlyVelocityPass=0", "r.TSR.ThinGeometryDetection=-1",
                         "r.Lumen.Reflections.HierarchicalScreenTraces.IncludeTranslucencyDepth=0",
                         "Scene=Scenes/WLG-Light-a125/WLG-Test-Dawn.nvforest"):
                self.assertIn(flag, cmd)
            self.assertIn('-abslog="', cmd)
            self.assertNotIn("-log", cmd.split())
        for flag in ("r.TSR.History.SampleCount=", "r.TSR.RejectionAntiAliasingQuality="):
            self.assertNotIn(flag, editor)
            self.assertIn(flag, game)
        for flag in ("r.ScreenPercentage.MaxResolution=720",
                     "r.Editor.Viewport.MaxRenderingResolution=1080"):
            self.assertIn(flag, editor)
            self.assertNotIn(flag, game)
        self.assertIn("r.ScreenPercentage.MaxResolution=900",
                      display.command(*args, tsr=True, temporal=True, editor=True, render_height=900))
        self.assertIn("-editor", editor)
        for flag in ("-game", "DebugExecBindings", "-fullscreen", "r.ScreenPercentage=62.5000",
                     "?game=", "-ExecCmds="):
            self.assertNotIn(flag, editor)
            self.assertIn(flag, game)

    def test_nanite_comparison_uses_same_editor_but_no_dxr_or_export(self):
        project = self.root.with_name("TemporalForest")
        project.mkdir()
        stamp = project / ".wlg-temporal-build.json"
        stamp.touch()
        builder = Mock(STAMP=stamp.name)
        builder.editor_upgrade.return_value = None
        builder.verify.return_value = (project, self.scene)
        light = Mock()

        def editor(cmd, **kwargs):
            self.assertIn(str(project / "WLGForest.uproject"), cmd)
            self.assertIn("-editor", cmd)
            self.assertIn("r.ScreenPercentage.MaxResolution=720", cmd)
            self.assertIn("r.AntiAliasingMethod=4", cmd)
            self.assertIn("[/Script/Engine.RendererSettings]:r.Shadow.Virtual.Enable=1", cmd)
            for flag in ("-WLGNativeForest", "Scene=", "EarlyVelocityPass", "ThinGeometryDetection"):
                self.assertNotIn(flag, cmd)
            log = Path(cmd.split('-abslog="')[1].split('"')[0])
            self.assertTrue(log.name.startswith("Raster-M9-"))
            log.write_text("WLG: walk ready at X=150\n")
            return Mock(pid=4444, **{"wait.return_value": 0})

        with (patch.dict(sys.modules, temporal_build=builder, wlg_light=light),
              patch.object(display, "ensure_idle"),
              patch.object(display, "check_build", return_value=(self.root/"UE.exe", self.level, self.scene)),
              patch.object(display.sp, "Popen", side_effect=editor), redirect_stdout(io.StringIO())):
            display.run(n, "9", (2560, 1440), editor=True, ue_only=True)
            self.assertEqual(display.last_state(n), "UE_ONLY")
            light.cached.assert_not_called()
            builder.build.assert_not_called()
            with self.assertRaises(ValueError):
                display.run(n, "9", (2560, 1440), ue_only=True)

    def test_require_jitter_marker_after_each_play_in_editor(self):
        logs = self.root.with_name("TemporalForest") / "Saved/Logs"
        logs.mkdir(parents=True)
        log = logs / "Native-M9-test.log"
        session = (f"WLG_MAP {self.level} trees=6032\n"
                   "WLG_GPU PTLAS=1 OMM=1 CLAS=1 hitSamples=61 frame=8\n"
                   "WLG_SWITCH native trees=6032\nWLG_RESOLVE passes=3 size=1280x720\n")
        ok = session + "WLG_TEMPORAL abi=2 TSR=1 shiftNDC=0.0001,0.0002\n"
        with redirect_stdout(io.StringIO()):
            for text, state in ((session, "UNCONFIRMED"), (ok, "GPU_HITS_AND_RESOLVE"),
                                (ok.replace("abi=2", "abi=3") + "WLG_RANGE mode=1\n", "GPU_HITS_AND_RESOLVE"),
                                (ok + "WLG_SESSION_END\n" + session, "UNCONFIRMED"),
                                (ok + "WLG_SESSION_END\n" + ok, "GPU_HITS_AND_RESOLVE"),
                                (ok + "WLG_FALLBACK", "FALLBACK_OR_ERROR")):
                log.write_text(text)
                self.assertEqual(display.last_state(n), state)
        log.write_text(ok.replace("abi=2", "abi=3") + "WLG_RUNTIME WLG_RANGE stable=1 individual=1\n"
                       "WLG_RUNTIME WLG_RANGE frame=300 budgetExceededFrames=0\nWLG_LIGHT mode=1\n")
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(display.last_state(n), "GPU_HITS_AND_RESOLVE")
        for token in ("individual=1", "budgetExceededFrames=0", "WLG_LIGHT mode=1"):
            self.assertIn(token, out.getvalue())

    def test_editor_prepares_only_once_and_does_not_require_a_play_session(self):
        project = self.root.with_name("TemporalForest")
        model = project / "Scenes/WLG-Light-a125/WLG.nvforest"
        model.parent.mkdir(parents=True)
        model.write_bytes(self.scene.read_bytes())
        stamp = project / ".wlg-temporal-build.json"
        builder = Mock(STAMP=stamp.name)
        builder.editor_upgrade.return_value = None
        builder.verify.return_value = (project, model)
        builder.build.side_effect = lambda _: stamp.touch()
        light = Mock()
        light.cached.return_value = model

        def editor(cmd, **kwargs):
            self.assertIn("-editor", cmd)
            self.assertNotIn("-game", cmd)
            self.assertIn(str(project / "WLGForest.uproject"), cmd)
            relative = cmd.split("[WLGNativeForest]:Scene=")[1].split(" ")[0]
            config = json.loads((project / relative).read_text())
            self.assertFalse(config["animation"]["animate"])
            self.assertFalse(config["visibility"]["showTerrain"])
            Path(cmd.split('-abslog="')[1].split('"')[0]).write_text("LogInit: Ready")
            return Mock(**{"wait.return_value": 0})

        with (patch.dict(sys.modules, temporal_build=builder, wlg_light=light),
              patch.object(display, "ensure_idle"),
              patch.object(display, "check_build", return_value=(self.root/"UE.exe", self.level, self.scene)),
              patch.object(display.sp, "Popen", side_effect=editor), redirect_stdout(io.StringIO())):
            for _ in range(2):
                display.run(n, "9", (2560, 1440), editor=True)
            builder.build.assert_called_once_with(n)
            light.cached.assert_called_with(n, model, legacy=False)
            builder.editor_upgrade.return_value = False
            builder.build.side_effect = None
            display.run(n, "9", (2560, 1440), editor=True, legacy_needles=True)
            builder.build.assert_called_with(n, compact=False)
            light.cached.assert_called_with(n, model, legacy=True)
        self.assertEqual(builder.verify.call_count, 3)
        self.assertEqual(builder.update_fog_maps.call_count, 3)
        builder.update_fog_maps.assert_called_with(n, project)
        self.assertEqual(list(model.parent.iterdir()), [model])

    def test_raster_is_not_mistaken_for_a_native_success_or_a_fallback(self):
        log = self.logs / "Raster-M7-test.log"
        ready = "LogTemp: Display: WLG: walk ready at X=150 Y=32 Z=40\n"
        with redirect_stdout(io.StringIO()):
            log.write_text(ready)
            self.assertEqual(display.last_state(n), "UE_ONLY")
            for unexpected in ("WLG_START", "Fatal error:", "WLG_FALLBACK", "WLG_GPU"):
                log.write_text(ready + unexpected)
                self.assertEqual(display.last_state(n), "UE_UNCONFIRMED")
            log.write_text("")
            self.assertEqual(display.last_state(n), "UE_UNCONFIRMED")

    def test_only_captures_after_switch_are_reported(self):
        def fake_game(cmd, **kwargs):
            folder = self.root / "Saved/Profiling/CSV"
            folder.mkdir(parents=True)
            for name in ("early", "valid", "other"):
                (folder / (name + ".csv")).write_text("EVENTS,FrameTime,RenderThreadTime\n" + ",50,20\n" * 180)
            log_path = Path(cmd.split('-abslog="')[1].split('"')[0])
            self.assertEqual(self.logs, log_path.parent)
            log_path.write_text("WLG_MAP BlueHour trees=6032\nWLG_START\nLogCsvProfiler: Display: Capture Starting\n"
                                "WLG_GPU PTLAS=1 OMM=1 CLAS=1 hitSamples=61 frame=8\n"
                                "WLG_SWITCH native trees=6032\nWLG_RESOLVE passes=3 size=1280x720\n"
                                "LogCsvProfiler: Display: Capture Ended. Writing CSV to file : path/early.csv\n"
                                "LogCsvProfiler: Display: Capture Starting\n"
                                "LogCsvProfiler: Display: Capture Ended. Writing CSV to file : path\\valid.csv\n")
            return Mock(**{"wait.return_value": 0})
        out = io.StringIO()
        with (patch.object(display, "ensure_idle"),
              patch.object(display, "check_build", return_value=(self.root/"UE.exe", self.level, self.scene)),
              patch.object(display.sp, "Popen", side_effect=fake_game), redirect_stdout(out)):
            display.run(n, "5", (2560, 1440), low_latency=True)
        self.assertIn("early.csv — замер пропущен", out.getvalue())
        self.assertIn("valid.csv — 180 кадров", out.getvalue())
        self.assertIn("20.0 FPS", out.getvalue())
        self.assertIn("RenderThreadTime (медиана) 20.00", out.getvalue())
        self.assertNotIn("other.csv", out.getvalue())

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

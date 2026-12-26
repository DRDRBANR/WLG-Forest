"""Portable tests of the Windows orchestration. No Windows binaries are executed."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import native


class Resume(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.engine = root/"UE source"
        self.project = root/"Local/NativeForest"
        self.vendor = self.project/"External/NVIDIA"
        self.logs = root/"Local/NativeBuildLogs"
        self.switch(patch.multiple(native, PROJECT=self.project, VENDOR=self.vendor, BUILD_LOGS=self.logs))
        self.switch(patch.object(native.nv, "prerequisites", return_value=(
            root/"git", root/"cmake", "Visual Studio 17 2022", "BuildTools")))
        self.console = self.switch(redirect_stdout(io.StringIO()))

    def switch(self, obj):
        value = obj.__enter__()
        self.addCleanup(obj.__exit__, None, None, None)
        return value

    def put(self, path, data=b'file'):
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
        return path

    def test_renderer_target_from_directory_not_solution(self):
        self.put(self.vendor/"_build/dx12_forest_ray_tracing.sln")
        cmake = self.switch(patch.object(native, "run"))
        self.switch(patch.object(native, "download_sample"))
        self.switch(patch.object(native, "stage_sample"))
        self.put(self.project/native.prepare.MARK)
        with self.assertRaisesRegex(ValueError, "NVIDIA.vcxproj"):
            native.logged_build(self.engine, 35, True)
        self.assertIn("Build stopped", next(self.logs.glob("*.log")).read_text())
        self.put(self.vendor/"_build/NVIDIA.vcxproj")
        for name in native.RUNTIME:
            self.put(self.vendor/native.BIN/name,b'WLGStart\0WLGRender\0WLGStop\0')
        native.logged_build(self.engine, 35, True)
        argv = cmake.call_args.args[0]
        self.assertEqual(argv[argv.index("--target")+1], "NVIDIA")
        self.assertNotIn("--clean-first", argv)
        self.assertFalse(self.engine.exists())
        self.assertFalse((self.project/native.STAMP).exists())

    def test_reuses_prepared_unreal_only_on_same_revision(self):
        flag = self.put(self.engine/"Engine/Saved/WLGNativeDependencies",native.UE_REV.encode())
        self.switch(patch.object(native, "checkout"))
        self.switch(patch.object(native.engine_patch, "source"))
        prepare = self.switch(patch.object(native, "game"))
        cmd = self.switch(patch.object(native, "run"))
        native.prepare_engine(self.engine,35,None,{},io.StringIO())
        prepare.assert_called_once()
        cmd.assert_not_called()
        flag.write_text("unrelated")
        with self.assertRaisesRegex(ValueError,"dependency marker"):
            native.prepare_engine(self.engine,35,None,{},io.StringIO())
        cmd.assert_not_called()

    def test_toolchain_report_distinguishes_ue_and_renderer_requirements(self):
        vs = self.engine.parent/"Build Tools"
        self.put(vs/"VC/Tools/MSVC/14.44.35211/bin/Hostx64/x64/cl.exe")
        for version, ue59, warn in (("17.9.4.0",True,True), ("17.13.1.0",False,False),
                                    ("17.14.4.0",True,False), ("18.0.0.0",True,False)):
            with self.subTest(version=version, ue59=ue59):
                log = io.StringIO()
                native.nv.report_toolchain(str(vs), version, ue59, log)
                self.assertIn(version,log.getvalue())
                self.assertIn("14.44.35211",log.getvalue())
                self.assertEqual("Update this instance" in log.getvalue(),warn)

    def test_direct_win64_build_and_stamp_only_after_last_success(self):
        self.switch(patch.object(native, "prepare_engine",return_value=self.project/"WLGForest.uproject"))
        self.switch(patch.object(native, "build_renderer"))
        self.switch(patch.object(native.engine_patch, "apply"))
        cmd = self.switch(patch.object(native,"run"))
        self.put(self.engine/"Engine/Binaries/Win64/UnrealEditor.exe",b'WLGNativeForestPreviewReady\0')
        for path in native.build_files()[:-1]:
            self.put(path)
        with self.assertRaises(FileNotFoundError):
            native.logged_build(self.engine,35,False,True)
        self.assertFalse((self.project/native.STAMP).exists())
        self.put(native.build_files()[-1])
        cmd.reset_mock()
        native.logged_build(self.engine,35,False,True)
        commands = [call.args[0] for call in cmd.call_args_list]
        self.assertEqual([argv[1] for argv in commands],
                         ["UnrealEditor", "ShaderCompileWorker", "WLGForestEditor"])
        for argv in commands:
            self.assertEqual(argv[0],self.engine/"Engine/Build/BatchFiles/Build.bat")
            self.assertEqual(argv[2:4],["Win64","Development"])
            self.assertIn("-NoDebugInfo",argv)
            self.assertIn("-NoLinkerDebugInfo",argv)
        self.assertIn("-Project="+str(self.project/"WLGForest.uproject"),commands[-1])
        self.assertEqual(native.preview.read_json(self.project/native.STAMP),native.build_manifest(self.engine))

    def test_failure_in_direct_build_stops_before_next_target(self):
        self.switch(patch.object(native, "prepare_engine",return_value=self.project/"WLGForest.uproject"))
        self.switch(patch.object(native, "build_renderer"))
        self.switch(patch.object(native.engine_patch, "apply"))
        cmd = self.switch(patch.object(native,"run",side_effect=subprocess.CalledProcessError(6,"Build.bat")))
        with self.assertRaises(subprocess.CalledProcessError):
            native.logged_build(self.engine,35,False)
        cmd.assert_called_once()
        self.assertEqual(cmd.call_args.args[0][1:4],["UnrealEditor","Win64","Development"])
        self.assertNotIn("-NoDebugInfo",cmd.call_args.args[0])
        self.assertFalse((self.project/native.STAMP).exists())
        self.assertIn("Build stopped",next(self.logs.glob("*.log")).read_text())

    def test_no_launch_while_partial(self):
        self.put(self.vendor/"_build/NVIDIA.vcxproj")
        self.put(self.logs/"Build-20261226.log")
        with patch.object(native.sp, "run") as launch:
            with self.assertRaisesRegex(ValueError,"No completed game"):
                native.play(self.engine,35)
        launch.assert_not_called()
        text = self.console.getvalue()
        self.assertIn("[missing] WLGRenderer.dll",text)
        self.assertIn("NVIDIA.vcxproj", text)
        self.assertIn("Build-20261226.log", text)
        self.assertFalse((self.project/native.STAMP).exists())

    def test_log_captures_output_and_nonzero_exit(self):
        log = io.StringIO()
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            native.run([sys.executable, "-c", "import sys; print('OUT' * 3); print('ERR' * 3,file=sys.stderr); sys.exit(7)"],
                       self.project.parents[1],log=log)
        self.assertEqual(failure.exception.returncode,7)
        for result in (log,self.console):
            self.assertIn("OUTOUTOUT",result.getvalue())
            self.assertIn("ERRERRERR",result.getvalue())

    def test_no_cache_reuse_for_different_inputs(self):
        ref = self.put(self.project/"new/src/file.cpp",b'ABC')
        other = self.put(self.vendor/"src/file.cpp",b'ABD')
        self.assertFalse(native.same_inputs(ref.parents[1],self.vendor))
        other.write_bytes(b'ABC')
        self.put(self.vendor/"_build/_deps/cache")
        self.assertTrue(native.same_inputs(ref.parents[1],self.vendor))

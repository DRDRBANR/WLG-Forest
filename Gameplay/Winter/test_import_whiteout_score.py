"""Check the real export and exercise importer guards with a fake editor."""
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
import struct
from unittest.mock import Mock, patch

audio = runpy.run_path(str(Path(__file__).with_name("import_whiteout_score.py")))


class WhiteoutScoreImportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name).resolve() / "TemporalForest"
        self.folder = self.project / "Content/WLG_Story/Audio"
        self.folder.mkdir(parents=True)
        (self.project / "WLGForest.uproject").touch()
        self.ue = ue = Mock()
        ue.Paths.convert_relative_path_to_full.return_value = str(self.project / "Content")
        self.editor = ue.get_editor_subsystem.return_value
        self.editor.is_in_play_in_editor.return_value = False
        self.lib = ue.EditorAssetLibrary
        self.lib.does_asset_exist.return_value = False
        self.import_tasks = ue.AssetToolsHelpers.get_asset_tools.return_value.import_asset_tasks
        substitute = patch.dict(sys.modules, unreal=ue)
        substitute.start()
        self.addCleanup(substitute.stop)

    def test_import(self):
        self.ue.SoundWave = Mock
        sound = self.lib.load_asset.return_value
        path = "/Game/WLG_Story/Audio/MX_Whiteout"
        sound.get_path_name.return_value = path + ".MX_Whiteout"
        audio["build"]()
        task = self.ue.AssetImportTask.return_value
        self.import_tasks.assert_called_once_with([task])
        task.set_editor_property.assert_any_call("replace_existing", False)
        task.set_editor_property.assert_any_call("filename", str(audio["SOURCE"]))
        task.set_editor_property.assert_any_call("destination_path", "/Game/WLG_Story/Audio")
        self.lib.load_asset.assert_called_once_with(path)
        sound.set_editor_property.assert_any_call("looping", True)
        sound.set_editor_property.assert_any_call("volume", 1.0)
        sound.set_editor_property.assert_any_call("virtualization_mode", self.ue.VirtualizationMode.PLAY_WHEN_SILENT)
        self.lib.save_loaded_asset.assert_called_once_with(sound, False)

    def test_preserve_local_content(self):
        self.editor.is_in_play_in_editor.return_value = True
        with self.assertRaisesRegex(RuntimeError, "Stop Play"):
            audio["build"]()
        self.editor.is_in_play_in_editor.return_value = False
        self.lib.does_asset_exist.return_value = True
        with self.assertRaisesRegex(RuntimeError, "preserved"):
            audio["build"]()
        self.lib.does_asset_exist.return_value = False
        (self.folder / "MX_Whiteout.ubulk").touch()
        with self.assertRaisesRegex(RuntimeError, "preserved"):
            audio["build"]()
        self.ue.Paths.convert_relative_path_to_full.return_value = str(audio["ROOT"] / "Unreal/Content")
        with self.assertRaisesRegex(RuntimeError, "TemporalForest"):
            audio["build"]()
        self.import_tasks.assert_not_called()
        self.lib.save_loaded_asset.assert_not_called()

    def test_invalid_export(self):
        source = self.project / "incomplete.wav"
        source.write_bytes(b"version https://git-lfs.github.com/spec/v1\n")
        with self.assertRaisesRegex(ValueError, "Git LFS"):
            audio["check_wave"](source)
        with audio["SOURCE"].open("rb") as wav:
            header = wav.read(512)
        for frames in (30 * 48000 - 1, 180 * 48000 + 1):
            size = frames * 4
            source.write_bytes(struct.pack("<4sI8sIHHIIHH4sI", b"RIFF", size+36, b"WAVEfmt ", 16,
                                           1, 2, 48000, 192000, 4, 16, b"data", size))
            with self.assertRaisesRegex(ValueError, "30-180 s"):
                audio["check_wave"](source)
        source.write_bytes(header)
        with self.assertRaisesRegex(ValueError, "Truncated"):
            audio["check_wave"](source)


if __name__ == "__main__":
    unittest.main()

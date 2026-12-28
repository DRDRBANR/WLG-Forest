"""One-time UE editor import. Run outside Play in TemporalForest or WLGStoryBake."""
from pathlib import Path
import wave

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "Design/Exports/LS_Blizzard/Audio/MX_Whiteout.wav"
DEST = "/Game/WLG_Story/Audio"
PACKAGE = f"{DEST}/{SOURCE.stem}"


def check_wave(path):
    try:
        with wave.open(str(path), "rb") as wav:
            if (wav.getparams()[:3] != (2, 2, 48000) or wav.getcomptype() != "NONE"
                    or not 30 * 48000 <= wav.getnframes() <= 180 * 48000):
                raise ValueError(f"Expected 30-180 s stereo PCM16 at 48 kHz in {path}")
            wav.setpos(wav.getnframes() - 1)
            if len(wav.readframes(1)) != 4:
                raise ValueError(f"Truncated audio in {path}")
    except (OSError, EOFError, wave.Error) as exc:
        raise ValueError(f"Check Git LFS checkout of {path}") from exc


def build():
    import unreal as ue

    content = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_content_dir())).resolve()
    project = content.parent
    local = project.name == "TemporalForest" and (project / "WLGForest.uproject").is_file()
    if content == (ROOT / "Unreal/Content").resolve() or not (
            local or (project / "WLGStoryBake.uproject").is_file()):
        raise RuntimeError("Use the TemporalForest editor or a disposable WLGStoryBake project")
    if ue.get_editor_subsystem(ue.LevelEditorSubsystem).is_in_play_in_editor():
        raise RuntimeError("Stop Play before importing the whiteout score")

    check_wave(SOURCE)
    lib = ue.EditorAssetLibrary
    folder = content / DEST.removeprefix("/Game/")
    if lib.does_asset_exist(PACKAGE) or any(folder.glob(SOURCE.stem + ".*")):
        raise RuntimeError(f"Existing whiteout score preserved at {PACKAGE}. Check the local asset first.")

    task = ue.AssetImportTask()
    for key, value in dict(filename=str(SOURCE), destination_path=DEST, automated=True,
                           replace_existing=False, save=False).items():
        task.set_editor_property(key, value)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    sound = lib.load_asset(PACKAGE)
    if not isinstance(sound, ue.SoundWave) or sound.get_path_name() != f"{PACKAGE}.{SOURCE.stem}":
        raise RuntimeError(f"Expected a new SoundWave at {PACKAGE}")
    sound.set_editor_property("looping", True)
    sound.set_editor_property("volume", 1.0)
    # Quiet passages in the storm must keep the original playhead.
    sound.set_editor_property("virtualization_mode", ue.VirtualizationMode.PLAY_WHEN_SILENT)
    if not lib.save_loaded_asset(sound, False):
        raise RuntimeError(f"Could not save {PACKAGE}")
    ue.log(f"WLG_WHITEOUT_SCORE ready {sound.get_path_name()}")


if __name__ == "__main__":
    build()

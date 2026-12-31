"""Build the contest player with the installed Win64 engine. Run via WLG-UE.cmd."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import wave
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "Setup" / p) for p in (".", "RTX/Display", "RTX/Integrated")]
import ue_queue
import native
import player_install
import story_install

LOFT = runpy.run_path(str(HERE / "stage_loft.py"))


def prepare(project, engine):
    source = project / "Source/WLGForest"
    shutil.copytree(ROOT / "Setup/Playtest/Source", project / "Source")
    shutil.copytree(HERE / "Config", project / "Config")
    shutil.copyfile(ROOT / "Unreal/Config/DefaultInput.ini", project / "Config/DefaultInput.ini")
    shutil.copyfile(HERE / "WLGForest.uproject", project / "WLGForest.uproject")
    shutil.copyfile(HERE / "WLGForest.Build.cs", source / "WLGForest.Build.cs")
    patch = runpy.run_path(str(ROOT / "Setup/RTX/Temporal/temporal_patch.py"))
    cpp = source / "WLGForest.cpp"
    code = patch["story_floor"](cpp.read_bytes()).decode().replace("\r\n", "\n")
    entry = 'IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl,'
    if code.count(entry) != 1:
        raise RuntimeError("Review WLGForest.cpp module entry point")
    cpp.write_text(code.replace(entry, '''#include "Winter/WLGWinter.h"
class FWLGGameModule final : public FDefaultGameModuleImpl
{
    FWLGWinter Winter;
public:
    void StartupModule() override { if (!IsRunningCommandlet()) Winter.Start(); }
    void ShutdownModule() override { if (!IsRunningCommandlet()) Winter.Stop(); }
};
IMPLEMENT_PRIMARY_GAME_MODULE(FWLGGameModule,'''), encoding="utf-8")
    (source / "Winter").mkdir()
    for name in patch["WINTER_HEADERS"]:
        shutil.copyfile(ROOT / "Gameplay/Winter" / name, source / "Winter" / name)
    content = project / "Content"
    for folder in ("WLG_Story", "WLG_Dusk", "WLG_Prototype"):
        shutil.copytree(ROOT / "Unreal/Content" / folder, content / folder)
    assets = json.loads((ROOT / "Gameplay/Winter/StoryAssets.json").read_bytes())
    for name, digest in assets.items():
        if hashlib.sha256((content / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError(f"Check Git LFS checkout of {name}")
    story_install.install_swarm_route(native, project)
    (content / "WLG").mkdir()
    shutil.copyfile(project / "Saved/WLG/SwarmRoute.txt", content / "WLG/SwarmRoute.txt")
    if not player_install.install(native, project, engine):
        raise RuntimeError("Install the matching UE 5.9 template resources")


def put_audio(player):
    exports = ROOT / "Design/Exports"
    clips = set()
    for name in ("Voices", "Foley"):
        with (exports / name / (name + ".csv")).open(encoding="utf-8-sig") as file:
            clips.update(ROOT / row["file"] for row in csv.DictReader(file, delimiter=";"))
    for rel in ("LS_Raid/Audio/FX_Guards_01.wav", "LS_Raid/Audio/FX_Siren_01.wav",
                "LS_Apartment/Audio/VO_02b_Denis_Ten.wav",
                "LS_Apartment/Audio/VO_12f_Denis_Signal.wav",
                "LS_Apartment/Audio/VO_12g_Denis_Hope.wav",
                "LS_Apartment/Audio/VO_12h_Denis_Locked.wav",
                "LS_Chatters/Audio/VO_12d_Sled_Tiny.wav",
                "LS_Chatters/Audio/VO_12e_Sled_Logs.wav"):
        path = exports / rel
        if path.is_file():
            clips.add(path)
    # Forest and Whiteout are cooked SoundWaves. Bells are rendered at runtime.
    clips.update(p for p in exports.glob("LS_*/Audio/MX_*.wav") if p.stem != "MX_Whiteout")
    for path in clips:
        path.resolve().relative_to(exports)
        with wave.open(str(path), "rb") as wav:
            if wav.getframerate() != 48000 or wav.getsampwidth() != 2 or wav.getnchannels() not in (1, 2):
                raise ValueError(path)
    for path in clips | {exports / "Voices/Voices.csv", exports / "LS_Apartment/Art/Title.png",
                         exports / "LS_Apartment/Art/TitleRoom.png", exports / "LS_Apartment/Art/TitleLeaf.png",
                         exports / "LS_Apartment/Art/GitHub.png", exports / "LS_Apartment/Art/GitHub-MIT.txt",
                         exports / "LS_Apartment/Art/Flour.png",
                         exports / "LS_Apartment/Art/Bonus.png", exports / "LS_Apartment/Art/Bricks.png",
                         exports / "LS_Apartment/Art/Stream.png", exports / "LS_Apartment/Art/Nunito-Regular.ttf",
                         exports / "LS_Apartment/Art/Logo.png", exports / "LS_Apartment/Art/Retro.png",
                         exports / "LS_Apartment/Art/Tabula.png", exports / "LS_Apartment/Art/Fireplace.zlib",
                         exports / "LS_Apartment/Art/Nunito-Bold.ttf", exports / "LS_Apartment/Art/Nunito-OFL.txt"}:
        dest = player / "WLGForest" / path.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)


def put_tv(player):
    """Use only the five reviewed clips. Never ship a local test playlist."""
    source = ROOT / "Design/Exports/LS_Apartment/TV"
    manifest = json.loads((source / "channels.json").read_text(encoding="utf-8"))
    if len(manifest) != 5:
        raise ValueError("Expected five TV channels")
    target = player / "WLGForest/TV"
    target.mkdir(exist_ok=True)
    for i, clip in enumerate(manifest, 1):
        name = f"{i:02} {clip['title']} — {clip['author']}.mp4"
        if clip["channel"] != i or name != Path(name).name or name != clip["name"]:
            raise ValueError(f"Invalid channel {i}")
        path = source / name
        if path.is_symlink() or path.resolve().parent != source.resolve():
            raise ValueError(name)
        with path.open("rb") as stream:
            checksum = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                checksum.update(chunk)
        if checksum.hexdigest() != clip["sha256"]:
            raise ValueError(f"TV file missing or changed. Check Git LFS for {name}")
        shutil.copyfile(path, target / name)


def package(engine, loft=None):
    # A new directory keeps test logs, saved settings and stale archives out.
    import tempfile
    (ROOT / "Local").mkdir(exist_ok=True)
    job = Path(tempfile.mkdtemp(prefix="Player-", dir=ROOT / "Local"))
    project = job / "WLGForest"
    print("Working folder", job, flush=True)
    if loft is None:
        candidates = sorted((ROOT / "Local").glob("WLG-Loft-*/verified.json"),
                            key=lambda p: p.stat().st_mtime_ns, reverse=True)
        if not candidates:
            raise RuntimeError(r"First run .\WLG-UE.cmd --python Setup\Windows\Contest\stage_loft.py")
        loft = candidates[0].parent
    prepare(project, engine)
    LOFT["install"](loft, project)
    params = [str(engine / "Engine/Build/BatchFiles/RunUAT.bat"), "-nocompile",
              "BuildCookRun", "-installed", "-utf8output", f"-project={project / 'WLGForest.uproject'}",
              "-platform=Win64", "-clientconfig=Development", "-build", "-cook",
              "-additionalcookeroptions=-corelimit=4", "-map=" + story_install.MAP,
              "-stage", "-pak", "-compressed", "-archive", f"-archivedirectory={job / 'Ready'}",
              "-nodebuginfo", "-unattended", "-NoP4", "-NoTurnkeyVariables", "-NoCodeSign",
              "-ubtargs=-NoUBA -MaxParallelActions=2"]
    subprocess.run(params, cwd=ROOT, check=True)
    player = job / "Ready/Windows"
    put_audio(player)
    tv = player / "WLGForest/TV"
    put_tv(player)
    (tv / "Links.txt").touch()
    (tv / "Как смотреть.txt").write_text(
        "Пять каналов уже в игре. Для новых каналов скопируйте сюда видео MP4 (H.264, AAC) или внесите в Links.txt прямые HTTPS-ссылки на MP4, каждую с новой строки.\n"
        "Имя 06 Зимний день.mp4 даст название Зимний день. В Links.txt перед прямой ссылкой можно указать название и символ |.\n"
        "Сядьте на диван клавишей E. Стрелки переключают каналы, T включает и выключает экран, F меняет размер, E позволяет встать.\n",
        encoding="utf-8-sig")
    archive = job / "WLG-Forest-Windows.zip"
    with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED, compresslevel=3) as out:
        for name in ("WLGForest.exe", "NOTICES.txt"):
            out.write(player / name, name)
        for folder in ("WLGForest", "Engine"):
            for path in sorted((player / folder).rglob("*")):
                if path.is_file():
                    rel = path.relative_to(player)
                    if "Saved" in rel.parts or path.suffix.lower() in (".log", ".pdb", ".dmp", ".key", ".pem"):
                        raise ValueError(rel)
                    out.write(path, rel)
    with zipfile.ZipFile(archive) as check:
        if check.testzip() is not None:
            raise RuntimeError("Damaged archive")
    print(archive)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", type=Path, default=Path.home() / "Epic Games/UE_5.9")
    parser.add_argument("--loft", type=Path, help="Verified isolated UE loft import")
    opts = parser.parse_args()
    if os.name != "nt" or not (opts.engine / "Engine/Build/InstalledBuild.txt").is_file():
        parser.error("Use an installed Windows engine")
    with ue_queue.turn("WLG Windows player"):
        package(opts.engine.resolve(), opts.loft)

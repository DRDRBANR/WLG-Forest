"""Import the new loft and articulated door without modifying an installed project."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WINTER = ROOT / "Gameplay/Winter"
PROPS = Path("WLG_Story/Props")
ROOM = PROPS / "Loft/SM_WLG_Loft/StaticMeshes/SM_WLG_Loft.uasset"
PARTS = ("PortalFrame", "PortalLeaf")


def sources():
    inputs = [ROOT / "Blender/Loft/SM_WLG_Loft.glb", ROOT / "Blender/BlueHour/01_Home/Portal.glb",
              WINTER / "build_meshes.py", WINTER / "import_loft.py", Path(__file__).resolve()]
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}


def imported(stage):
    content = stage / "Content"
    yield ROOM
    for part in PARTS:
        folder = PROPS / part
        mesh = folder / f"SM_WLG_{part}/StaticMeshes/SM_WLG_{part}.uasset"
        if not (content / mesh).is_file():
            raise FileNotFoundError(mesh)
        for obj in sorted((content / folder).rglob("*.uasset")):
            yield obj.relative_to(content)


def manifest(stage):
    files = {path.as_posix(): hashlib.sha256((stage / "Content" / path).read_bytes()).hexdigest()
             for path in imported(stage)}
    return {"sources": sources(), "files": files}


def install(stage, project):
    data = json.loads((stage / "verified.json").read_bytes())
    if data != manifest(stage):
        raise ValueError("Reimport the loft and portal after source changes")
    for rel in data["files"]:
        target = project / "Content" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(stage / "Content" / rel, target)


def prepare(engine):
    local = ROOT / "Local"
    local.mkdir(exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix="WLG-Loft-", dir=local))
    print("Loft staging", stage, flush=True)
    source = sources()
    project = stage / "LoftQA.uproject"
    settings = json.loads((HERE / "WLGForest.uproject").read_bytes())
    settings.pop("Modules")
    project.write_text(json.dumps(settings), encoding="utf-8")
    (stage / "Content").mkdir()
    (stage / "Config").mkdir()
    # -USERDIR redirects UE's Saved directory, but import_loft writes its
    # flattened mesh beneath the isolated project before calling Interchange.
    (stage / "Saved").mkdir()
    config = (HERE / "Config/DefaultEngine.ini").read_text(encoding="utf-8")
    config = config.split("[/Script/EngineSettings.GameMapsSettings]")[0]
    (stage / "Config/DefaultEngine.ini").write_text(config, encoding="utf-8")
    script = stage / "import_room.py"
    script.write_text(
        f"import runpy, unreal\nroom=runpy.run_path({str(WINTER / 'import_loft.py')!r})\n"
        "room['build']()\nroom['STORY']['build_portal']()\nunreal.log('WLG_LOFT_STAGE ready')\n",
        encoding="utf-8")
    log = stage / "import.log"
    command = [str(engine / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"), str(project),
               f"-ExecutePythonScript={script}", "-unattended", "-NoP4", "-NoSplash", "-NullRHI",
               "-NoSound", "-NoCrashDialog", "-NoAssetRegistryCache", "-NoLiveCoding", "-multiprocess",
               "-DDC-ForceMemoryCache", "-NoCompile", "-NoLoadingScreen", "-NoStartupMovies",
               "-NoAutoLoadMap", "-culture=en", "-corelimit=3", "-NumShaderCompileWorkers=1",
               f"-abslog={log}", f"-USERDIR={stage / 'User'}", "-NoZenAutoLaunch", "-NoAnalytics",
               "-NoEOS", "-NoMCP", "-Offline", "-NoTrace", "-NoTraceServer"]
    with (stage / "stdout.log").open("wb") as out:
        subprocess.run(command, cwd=stage, stdout=out, stderr=subprocess.STDOUT, check=True)
    text = log.read_text(encoding="utf-8", errors="replace")
    if "WLG_LOFT_STAGE ready" not in text or "LogPython: Error:" in text or sources() != source:
        raise RuntimeError(f"Check staged import in {log}")
    (stage / "verified.json").write_text(json.dumps(manifest(stage), indent=2), encoding="utf-8")
    return stage


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "Setup"))
    import ue_queue
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=Path.home() / "Epic Games/UE_5.9")
    opts = parser.parse_args()
    with ue_queue.turn("Loft and entrance"):
        print(prepare(opts.engine.resolve()))

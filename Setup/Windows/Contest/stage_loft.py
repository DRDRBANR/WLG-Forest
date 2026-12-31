"""Import the winter scenes and cast without modifying an installed project."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WINTER = ROOT / "Gameplay/Winter"
PROPS = Path("WLG_Story/Props")
YARD = runpy.run_path(str(WINTER / "import_yard.py"))
ROOM = PROPS / "Loft/SM_WLG_Loft/StaticMeshes/SM_WLG_Loft.uasset"
PARTS = ("PortalFrame", "PortalLeaf")


def sources():
    inputs = [ROOT / "Blender/Loft/SM_WLG_Loft.glb", ROOT / "Blender/BlueHour/01_Home/Portal.glb",
              ROOT / "Blender/Cabin/SM_WLG_Cabin.glb", ROOT / "Blender/Cabin/SM_WLG_CabinDoor.glb",
              WINTER / "build_meshes.py", WINTER / "import_loft.py", WINTER / "import_cabin.py", Path(__file__).resolve()]
    inputs.extend([ROOT / 'Blender/BlueHour/10_Finale/Cat.glb', WINTER / 'import_cast.py'])
    inputs.append(ROOT / "Blender/BlueHour/04_Lake/Pier.glb")
    inputs.extend(ROOT / f'Blender/Cast/SK_WLG_{name}.glb' for name in ('Player','Irina','Juice','Ranger'))
    inputs.extend(YARD["sources"]())
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}


def imported(stage):
    content = stage / "Content"
    # The room now owns new material slots, including peel, coffee and wool.
    # Transfer the imported dependencies with the mesh into the fresh player.
    if not (content / ROOM).is_file():
        raise FileNotFoundError(content / ROOM)
    for obj in sorted((content / PROPS / "Loft").rglob("*.uasset")):
        yield obj.relative_to(content)
    yield from YARD["imported"](stage)
    yield PROPS / 'Cat/SM_WLG_Cat/StaticMeshes/SM_WLG_Cat.uasset'
    # The pier retains all eleven installed material paths and slot indices.
    yield PROPS / "Pier/SM_WLG_Pier/StaticMeshes/SM_WLG_Pier.uasset"
    for name in ('Player','Irina','Juice','Ranger'):
        cast = content / 'WLG_Story/Cast' / name
        if not any(cast.rglob(f'SK_WLG_{name}.uasset')):
            raise FileNotFoundError(cast)
        for obj in sorted(cast.rglob('*.uasset')):
            yield obj.relative_to(content)
    # The moving WC leaf has been rebound to the shell materials.
    yield PROPS / "CabinDoor/SM_WLG_CabinDoor/StaticMeshes/SM_WLG_CabinDoor.uasset"
    for part in (*PARTS, "Cabin"):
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
        raise ValueError("Reimport the rooms and doors after source changes")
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
    YARD["seed"](stage)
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
        f"cabin=runpy.run_path({str(WINTER / 'import_cabin.py')!r})\n"
        f"cast=runpy.run_path({str(WINTER / 'import_cast.py')!r})\n"
        "room['build']()\nroom['STORY']['build_portal']()\ncabin['build']()\n"
        "props=room['STORY']\n"
        "path=room['Path'](unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()))/'SM_WLG_Cat.glb'\n"
        "props['_import']({'Cat':(path,*props['flatten'](props['SOURCE']/'10_Finale/Cat.glb',path))})\n"
        "path=path.with_name('SM_WLG_Pier.glb')\n"
        "props['_import']({'Pier':(path,*props['flatten'](props['SOURCE']/'04_Lake/Pier.glb',path))})\n"
        "cast['build']()\n"
        f"runpy.run_path({str(WINTER / 'import_yard.py')!r})['build']()\n"
        "unreal.log('WLG_LOFT_STAGE ready')\n",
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
    if "WLG_YARD ready" not in text or "WLG_LOFT_STAGE ready" not in text or "LogPython: Error:" in text or sources() != source:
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

"""Prepare the local Development Editor project without editing the shared source map."""
import json
import os
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))  # Walk.cmd uses isolated Python.
from preview import require_map, selected_level

MAP = selected_level()
MODE = "/Script/WLGForest.WLGWalkMode"
MARK = ".wlg-generated"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check_path(path):
    if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
        raise ValueError(f"Refusing a linked path: {path}")


def prepare(root, engine, *, native_forest=False):
    version = read_json(engine / "Engine/Build/Build.version")
    if (version["MajorVersion"], version["MinorVersion"]) != (5, 9):
        raise ValueError("This playtest needs Unreal Engine 5.9.")
    base = root / "Unreal"
    project = read_json(base / "WLGForest.uproject")
    if project.get("EngineAssociation") != "5.9" or project.get("Modules"):
        raise ValueError("Expected the Blueprint-only WLGForest 5.9 project.")
    require_map(root, MAP)
    # Keep the source project untouched and allow incremental UBT builds in a marked scratch directory.
    local = root / "Local"
    target = local / ("NativeForest" if native_forest else "Walk")
    for folder in (local, target, target / MARK):
        check_path(folder)
    if target.exists() and not (target / MARK).is_file():
        raise ValueError(f"Folder already in use: {target}. Move it aside before building.")
    copies = []
    for origin in (base / "Config", base / "Content", root / "Setup/Playtest/Source"):
        check_path(origin)
        if not origin.is_dir():
            raise ValueError(f"Missing directory: {origin}")
        for src in origin.rglob("*"):
            check_path(src)
            if not src.is_file() or src.name in (".gitkeep", ".DS_Store"):
                continue
            if src.suffix.lower() in (".uasset", ".umap", ".ubulk", ".uexp"):
                with src.open("rb") as file:
                    header = file.read(64)
                if not header or header.startswith(b"version https://git-lfs.github.com/spec/"):
                    raise ValueError(f"Incomplete asset: {src.name}. Run git lfs pull first.")
            copies.append((src, target / src.relative_to(origin.parent)))
    target.mkdir(parents=True, exist_ok=True)
    (target / MARK).touch()
    for src, dst in copies:
        for folder in dst.relative_to(target).parents:
            check_path(target / folder)
        check_path(dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists() or (src.stat().st_size, src.stat().st_mtime_ns) != (dst.stat().st_size, dst.stat().st_mtime_ns):
            shutil.copy2(src, dst)

    ini = target / "Config/DefaultEngine.ini"
    original = (base / "Config/DefaultEngine.ini").read_text(encoding="utf-8-sig")
    section = "[/Script/EngineSettings.GameMapsSettings]"
    if section in original:
        head, rest = original.split(section, 1)
        original = head + ("[" + rest.split("[", 1)[1] if "[" in rest else "")
    ini.write_text(original.rstrip() + "\n\n[/Script/EngineSettings.GameMapsSettings]\n"
                   f"EditorStartupMap={MAP}\nGameDefaultMap={MAP}\nGlobalDefaultGameMode={MODE}\n",
                   encoding="utf-8")
    project["Modules"] = [{"Name": "WLGForest", "Type": "Runtime", "LoadingPhase": "Default"}]
    descriptor = target / "WLGForest.uproject"
    check_path(descriptor)
    data = json.dumps(project, indent=2, ensure_ascii=False) + "\n"
    if not descriptor.is_file() or descriptor.read_text(encoding="utf-8") != data:
        descriptor.write_text(data, encoding="utf-8")
    return descriptor


if __name__ == "__main__":
    try:
        print(prepare(ROOT, Path(os.environ["WLG_UE"])))
    except (OSError, KeyError, ValueError) as error:
        print(f"WLG: {error}", file=sys.stderr)
        sys.exit(1)

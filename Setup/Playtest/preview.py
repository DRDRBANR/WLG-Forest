"""Prepare the local first-person preview using the owner's installed UE 5.9 template.

No build, login or download. No editor launch on macOS. Local/Preview is disposable.
From the repository root on Mac: python3 -B Setup/Playtest/preview.py
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def selected_level():
    """Only accept the same identifiers as Tools/boreal.py, never a path or URL."""
    if os.environ.get("WLG_ORIGINAL") == "1":
        return "/Game/WLG_Prototype/Maps/L_WinterForest"
    name = os.environ.get("WLG_MAP") or "BlueHour"
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,23}", name):
        raise SystemExit("WLG: invalid WLG_MAP. Use 1-24 ASCII letters, digits or underscores, starting with a letter.")
    return "/Game/WLG_Dusk/Maps/L_" + name


def require_map(root, level):
    relative = Path("Content") / (level[len("/Game/"):] + ".umap")
    path = root / "Unreal" / relative
    if not path.is_file():
        raise ValueError(f"Missing Unreal/{relative.as_posix()}. Build and save that map or clear WLG_MAP.")
    with path.open("rb") as stream:
        header = stream.read(64)
    if not header or header.startswith(b"version https://git-lfs.github.com/spec/"):
        raise ValueError(f"Incomplete map {path.name}. Run git lfs pull.")
    return relative


LEVEL = selected_level()
MAP_FILE = Path("Content") / (LEVEL[len("/Game/"):] + ".umap")
GAME_MODE = "/Game/FirstPerson/Blueprints/BP_FirstPersonGameMode.BP_FirstPersonGameMode_C"
MARKER = ".wlg-local-first-person"
DEFAULT_UE = "/Users/Shared/Epic Games/UE_5.9" if sys.platform == "darwin" else None
TEMPLATE_HELP = "Install Templates and Feature Packs for UE 5.9 from Epic Games Launcher."


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def checked(path):
    if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
        raise ValueError(f"Unexpected link inside the preview path: {path}")
    return path


def local_file(root, relative):
    current = root
    for part in relative.parts:
        current = checked(current / part)
    return current


def copy_input(path, dest):
    if dest.exists() and os.path.samefile(path, dest):
        raise ValueError(f"Unexpected shared file: {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    src = path.stat()
    if not dest.exists() or (src.st_size, src.st_mtime_ns) != (dest.stat().st_size, dest.stat().st_mtime_ns):
        shutil.copy2(path, dest)


def write_text(dest, data):
    if dest.exists():
        if dest.stat().st_nlink != 1:
            raise ValueError(f"Refusing a hard-linked file: {dest}")
        if dest.read_text(encoding="utf-8") == data:
            return
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(data, encoding="utf-8")


def prepare(root, engine, *, profile=None):
    version = read_json(engine / "Engine/Build/Build.version")
    if (version["MajorVersion"], version["MinorVersion"]) != (5, 9):
        raise ValueError("This playtest requires UE 5.9.")
    base = root / "Unreal"
    project = read_json(base / "WLGForest.uproject")
    if project.get("EngineAssociation") != "5.9" or project.get("Modules"):
        raise ValueError("Expected the Blueprint-only WLGForest 5.9 project.")
    require_map(root, LEVEL)

    # Only the first-person controller and its dependencies. No demo level or gameplay variants.
    template = engine / "Templates/TP_FirstPersonBP"
    shared = engine / "Templates/TemplateResources/High"
    groups = {
        Path("FirstPerson/Blueprints"): template / "Content/FirstPerson/Blueprints",
        Path("FirstPerson/Anims"): template / "Content/FirstPerson/Anims",
        Path("Input"): shared / "Input/Content",
        Path("Characters"): shared / "Characters/Content",
    }
    input_ini = template / "Config/DefaultInput.ini"
    required = [
        input_ini, template / "Content/FirstPerson/Blueprints/BP_FirstPersonGameMode.uasset",
        template / "Content/FirstPerson/Blueprints/BP_FirstPersonCharacter.uasset",
        template / "Content/FirstPerson/Blueprints/BP_FirstPersonPlayerController.uasset",
        template / "Content/FirstPerson/Blueprints/BP_FirstPersonCameraManager.uasset",
        template / "Content/FirstPerson/Anims/ABP_FP_Copy.uasset",
        shared / "Input/Content/IMC_Default.uasset",
        shared / "Input/Content/IMC_MouseLook.uasset",
        shared / "Input/Content/Actions/IA_Move.uasset",
        shared / "Characters/Content/Mannequins/Meshes/SKM_Manny_Simple.uasset",
    ]
    for path in required:
        if not path.is_file():
            raise ValueError(f"{TEMPLATE_HELP} Missing {path.name}.")
    if "EnhancedPlayerInput" not in input_ini.read_text(encoding="utf-8-sig"):
        raise ValueError("Template does not use Enhanced Input. Verify the UE 5.9 installation.")

    local = checked(root / "Local")
    target = checked(local / (profile.FOLDER if profile else "Preview"))
    marker = checked(target / MARKER)
    if target.exists() and not marker.is_file():
        raise ValueError(f"Destination already in use: {target}. Move it aside and retry.")
    copies = {}
    for folder in (base / "Config", base / "Content"):
        for path in checked(folder).rglob("*"):
            if not checked(path).is_file() or path.name in (".gitkeep", ".DS_Store"):
                continue
            if path.suffix.lower() in (".umap", ".uasset", ".uexp", ".ubulk"):
                with path.open("rb") as stream:
                    header = stream.read(64)
                if not header or header.startswith(b"version https://git-lfs.github.com/spec/"):
                    raise ValueError(f"Incomplete asset {path.name}. Run git lfs pull.")
            relative = path.relative_to(base)
            if relative.as_posix() not in ("Config/DefaultInput.ini", "Config/DefaultEngine.ini"):
                copies[relative] = path

    for mount, folder in groups.items():
        for path in checked(folder).rglob("*"):
            if not checked(path).is_file() or path.suffix.lower() not in (".uasset", ".ubulk", ".uexp"):
                continue
            relative = Path("Content") / mount / path.relative_to(folder)
            if relative in copies:
                raise ValueError(f"Map content overlaps the local UE template: {relative}")
            copies[relative] = path
    if profile:
        replaces = profile.overrides(base)
        if not replaces.keys() <= copies.keys():
            raise ValueError("The renderer variant references unknown project packages.")
        copies.update(replaces)
    else:
        copies[Path("Config/DefaultInput.ini")] = input_ini

    project_plugins = project.setdefault("Plugins", [])
    for name in ("EnhancedInput", "ControlRig", "FullBodyIK"):
        if not any(item["Name"] == name for item in project_plugins):
            project_plugins.append({"Name": name, "Enabled": True})
    ini = (base / "Config/DefaultEngine.ini").read_text(encoding="utf-8-sig").rstrip()
    # Append only the required fields. Keep renderer settings from the actual forest.
    section = "[/Script/EngineSettings.GameMapsSettings]"
    if section in ini:
        fields = re.compile(r"(?im)^[ \t]*(?:EditorStartupMap|GameDefaultMap|GlobalDefaultGameMode)\s*=.*$")
        ini = fields.sub("", ini).replace(section,"").rstrip()
    ini += (f"\n\n{section}\nEditorStartupMap={LEVEL}\nGameDefaultMap={LEVEL}\n"
            f"GlobalDefaultGameMode={GAME_MODE}\n")

    target.mkdir(parents=True, exist_ok=True)
    write_text(checked(target / ".gitignore"), "*\n")
    write_text(marker, "Local UE template preview. Do not distribute or add to version control.\n")
    for relative, path in copies.items():
        copy_input(path, local_file(target, relative))
    if profile:
        ini = profile.engine_ini(ini)
        write_text(local_file(target, Path("Config/DefaultInput.ini")),
                   profile.input_ini(input_ini.read_text(encoding="utf-8-sig")))
    write_text(local_file(target, Path("Config/DefaultEngine.ini")), ini)
    descriptor = checked(target / "WLGForest.uproject")
    write_text(descriptor, json.dumps(project, indent=2, ensure_ascii=False) + "\n")
    return descriptor


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=os.environ.get("WLG_UE", DEFAULT_UE))
    parser.add_argument("--play", action="store_true", help="Windows only. Start the local first-person preview.")
    parser.add_argument("--print-map", action="store_true", help="Validate and print the map URL without preparing a preview.")
    args = parser.parse_args()
    if args.print_map:
        require_map(ROOT, LEVEL)
        print(LEVEL)
        return 0
    if not args.engine:
        parser.error("Use Preview.cmd or provide --engine PATH.")
    if args.play and sys.platform != "win32":
        parser.error("On Mac, omit --play. Open the generated project in UE 5.9 and press Play.")
    if args.play:
        sys.path.insert(0, str(ROOT / "Setup"))
        try:
            import ue_queue
        finally:
            sys.path.pop(0)
        with ue_queue.turn("Preview"):
            return _preview(args)
    return _preview(args)


def _preview(args):
    project = prepare(ROOT, args.engine)
    print(f"Local preview: {project} ({LEVEL})")
    if args.play:
        exe = args.engine / "Engine/Binaries/Win64/UnrealEditor.exe"
        return subprocess.call([str(exe), str(project), LEVEL + "?game=" + GAME_MODE,
                                "-game", "-dx11", "-windowed", "-ResX=1600", "-ResY=900"],
                               cwd=project.parent)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, KeyError, ValueError) as error:
        print(f"WLG: {error}", file=sys.stderr)
        sys.exit(1)

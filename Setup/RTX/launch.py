"""One session only. No plugin copy, persistent settings, or network requests."""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Setup/Playtest"))  # Play-RTX.cmd uses isolated Python.
from preview import require_map, selected_level, prepare, GAME_MODE
sys.path.insert(0, str(ROOT / "Setup/RTX"))
import ue_clas
import clas_log

LEVEL = selected_level()
MAP_FILE = "Content/" + LEVEL.removeprefix("/Game/") + ".umap"


def require(condition, why):
    if not condition:
        raise ValueError(why)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def plugin_dirs(engine, project):
    for base in (engine / "Plugins/Marketplace", project / "Plugins"):
        if base.is_dir():
            yield from base.rglob("DLSS.uplugin")


def inspect_plugin(path, engine_id):
    require(path.name.casefold() == "dlss.uplugin", "Select the NVIDIA DLSS.uplugin descriptor.")
    meta = read(path)
    preview = re.compile(r"preview|beta", re.I)
    require(not meta.get("IsBetaVersion") and not meta.get("IsExperimentalVersion")
            and not preview.search(str(path)) and not preview.search(str(meta.get("VersionName", ""))),
            "Preview/Beta package rejected. Use a release build for UE 5.9.")
    if "EngineVersion" in meta:
        require(re.fullmatch(r"5\.9\.\d+(?:[-+]\d+)?", str(meta["EngineVersion"])),
                "DLSS was built for a different engine.")
    require("Win64" in meta.get("SupportedTargetPlatforms", ["Win64"]), "Plugin does not list Win64.")
    require("NVIDIA" in str(meta.get("CreatedBy", "")).upper(), "Expected an NVIDIA plugin.")
    binaries = path.parent / "Binaries/Win64"
    info = read(binaries / "UnrealEditor.modules")
    require(info.get("BuildId") == engine_id, "DLSS BuildId does not match your Unreal Editor.")
    modules = info.get("Modules", {})
    require("DLSS" in modules, "Missing DLSS module.")
    for filename in modules.values():
        require(Path(filename).name == filename and (binaries / filename).is_file(),
                "Missing plugin binary: " + filename)
    require(any((path.parent / "Binaries").rglob("nvngx_dlss.dll")), "Missing nvngx_dlss.dll.")
    require(";" not in str(path.parent), "A semicolon in the plugin path is unsupported.")


def choose_project(engine_id):
    source = ROOT / "Unreal" / require_map(ROOT, LEVEL)

    def current(directory):
        if not (directory / "WLGForest.uproject").is_file() or not (directory / MAP_FILE).is_file():
            return False
        a, b = source.stat(), (directory / MAP_FILE).stat()
        return (a.st_size, a.st_mtime_ns) == (b.st_size, b.st_mtime_ns)

    walk = ROOT / "Local/Walk"
    module_file = walk / "Binaries/Win64/UnrealEditor.modules"
    if module_file.is_file() and current(walk):
        manifest = read(module_file)
        name = manifest.get("Modules", {}).get("WLGForest")
        if name and manifest.get("BuildId") == engine_id and (module_file.parent / name).is_file():
            return walk, LEVEL + "?game=/Script/WLGForest.WLGWalkMode"
    preview = ROOT / "Local/Preview"
    if (preview / ".wlg-local-first-person").is_file() and current(preview):
        mode = "/Game/FirstPerson/Blueprints/BP_FirstPersonGameMode.BP_FirstPersonGameMode_C"
        require((preview / "Content/FirstPerson/Blueprints/BP_FirstPersonGameMode.uasset").is_file()
                and (preview / "Content/Input/IMC_Default.uasset").is_file(),
                "Incomplete preview. Run Setup/Playtest/Preview.cmd build.")
        print("Using local UE first-person template.")
        return preview, LEVEL + "?game=" + mode
    for directory, name in ((walk, "Walk"), (preview, "Preview")):
        if (directory / MAP_FILE).is_file() and not current(directory):
            raise ValueError(f"{name} map is out of date. Run Setup/Playtest/{name}.cmd build.")
    print("No prepared walk or preview. Running the map with its default pawn.")
    return ROOT / "Unreal", LEVEL


def gpu_names():
    smi = Path(os.environ["SystemRoot"]) / "System32/nvidia-smi.exe"
    if not smi.is_file():
        return None
    try:
        p = subprocess.run([str(smi), "--query-gpu=name", "--format=csv,noheader"],
                           capture_output=True, timeout=7, text=True, errors="replace")
        return p.stdout.strip() if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def report(lines):
    """Distinguish requesting the upscaler from seeing NGX create its feature."""
    matches = [line.strip() for line in lines if re.search(
        r"LogDLSS|LogNGX|nvngx_dlss|LogStreamline|r\.NGX\.DLSS|LogD3D12RHI:.*[Aa]dapter", line, re.I)]
    failures = [line for line in matches if re.search(
        r"not supported|unsupported|failed to create|cannot load|not compatible|not recognized|Error:", line, re.I)]
    creation = [line for line in matches if re.search(
        r"Creat(?:ing|ed)\s+(?:NGX\s+)?DLSS\s+Feature\b", line, re.I)]
    state = "DLSS activation unconfirmed"
    if failures:
        state = "Review DLSS warnings before relying on this run"
    elif creation:
        state = "NGX DLSS feature creation logged, verify input/output dimensions in the log"
    return state, (failures or creation or matches)[-4:]


def session_command(cmd, cvars, log, clas=False):
    # UE parses -Key="value with spaces", not a quoted entire switch.
    options = ' -ExecCmds="' + ",".join(cvars) + '" -abslog="' + str(log) + '"'
    return subprocess.list2cmdline(cmd) + options + (ue_clas.PROBE if clas else "")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--safe", action="store_true", help="DX11 with DLSS disabled")
    parser.add_argument("--clas", action="store_true", help="NVIDIA cluster ray tracing for Nanite foliage")
    parser.add_argument("--forest", action="store_true", help="volumetric needles with Nanite, no hardware RT")
    parser.add_argument("--check", action="store_true", help="validate only")
    parser.add_argument("descriptor", type=Path, nargs="?", help="local official DLSS.uplugin")
    args = parser.parse_args()
    require(not (args.safe and (args.descriptor or args.clas)), "DX11 cannot run CLAS or DLSS.")
    require(not (args.forest and (args.clas or args.safe)), "Choose one forest profile.")
    detailed = args.clas or args.forest
    require(not (detailed and "WLG_Prototype/" in LEVEL), "Select a Boreal map for Nanite.")
    engine = args.engine.resolve() / "Engine"
    exe = engine / "Binaries/Win64/UnrealEditor.exe"
    require(exe.is_file(), "Win64 UnrealEditor.exe not found.")
    build = read(engine / "Build/Build.version")
    require((build["MajorVersion"], build["MinorVersion"]) == (5, 9)
            and "+Release-5.9" in build.get("BranchName", ""), "Use the UE 5.9 release from Epic.")
    engine_id = read(exe.with_name("UnrealEditor.modules"))["BuildId"]
    require(engine_id and str(engine_id) != "0", "No editor BuildId.")
    if args.check:
        return _session(args, detailed, engine, exe, engine_id)
    sys.path.insert(0, str(ROOT / "Setup"))
    try:
        import ue_queue
    finally:
        sys.path.pop(0)
    with ue_queue.turn("RTX"):
        return _session(args, detailed, engine, exe, engine_id)


def _session(args, detailed, engine, exe, engine_id):
    if detailed:
        if args.clas and os.name == "nt":
            names = gpu_names()
            if names:
                print("NVIDIA:", names)
                require("RTX" in names.upper(), "No RTX detected. Use Play-Windows.cmd.")
        directory = prepare(ROOT, engine.parent, profile=ue_clas if args.clas else ue_clas.Forest).parent
        url = LEVEL + "?game=" + GAME_MODE
    else:
        directory, url = choose_project(engine_id)
    project = directory / "WLGForest.uproject"
    require(read(project)["EngineAssociation"] == "5.9", "Check the project engine version.")
    print("Engine BuildId:", engine_id, " | Project:", project)
    env = os.environ.copy()
    # Ignore ambient external plugin paths in this isolated playtest.
    env.pop("UE_ADDITIONAL_PLUGIN_PATHS", None)
    cmd = [str(exe), str(project), url, "-game", "-windowed", "-ResX=1600", "-ResY=900",
           "-dx11" if args.safe else "-dx12"]
    cvars = ["stat fps"]
    if detailed:
        cmd += ["-sm6"]
        cvars += ["r.Nanite"]
    if args.clas:
        cvars += ["r.RayTracing.Nanite.Mode", "r.RayTracing.Shadows"]
        print("Requesting NVIDIA CLAS and ray traced moon shadows. F7: stats, F8: log a sample.")
        print("First run can take time to compile DX12 shaders. Alt+F4 closes the game.")
    if args.descriptor:
        path = args.descriptor.resolve(strict=True)
        other = [p for p in plugin_dirs(engine, directory) if p.resolve() != path]
        require(not other, "Duplicate DLSS installations. Keep one matching copy.")
        inspect_plugin(path, engine_id)
        if os.name == "nt":
            names = gpu_names()
            if names:
                print("NVIDIA:", names)
                require("RTX" in names.upper(), "No RTX adapter detected.")
        if path not in [p.resolve() for p in plugin_dirs(engine, directory)]:
            env["UE_ADDITIONAL_PLUGIN_PATHS"] = str(path.parent)
        cmd.append("-EnablePlugins=DLSS")
        cvars += ["r.AntiAliasingMethod 2", "r.TemporalAA.Upsampling 1",
                  "r.NGX.DLSS.Enable 1", "r.ScreenPercentage 66.667", "r.NGX.DLSS.Enable"]
        print("Requesting DLSS Super Resolution. Frame generation is off.")
    else:
        cmd.append("-DisablePlugins=DLSS")
        cvars += ["r.AntiAliasingMethod 2" if args.safe else "r.AntiAliasingMethod 4",
                  "r.ScreenPercentage 100"]
        print("DX11 / TAA" if args.safe else "DX12 / TSR", "| no DLSS.")
    require((directory / MAP_FILE).is_file(), "Build the WLG map first. See Setup/Playtest.")
    with (directory / MAP_FILE).open("rb") as file:
        header = file.read(64)
        require(header and not header.startswith(b"version https://git-lfs.github.com/spec/"),
                "Missing map data. Run git lfs pull.")
    if args.check:
        print("Preflight passed. No process was started.")
        return
    require(os.name == "nt", "Win64 required to launch.")
    logs = ROOT / "Local/RTX/Logs"
    logs.mkdir(parents=True, exist_ok=True)
    log = logs / (datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".log")
    print("Local session log:", log, flush=True)
    process = subprocess.run(session_command(cmd, cvars, log, args.clas), executable=str(exe),
                             env=env, cwd=exe.parent, shell=False)
    status = process.returncode
    if args.clas:
        lines = log.read_text(encoding="utf-8-sig", errors="replace").splitlines() if log.is_file() else []
        state, hints = clas_log.report(lines)
        summary = [state, *hints, f"Map: {LEVEL}", f"Exit: {status}", f"Log: {log.name}"]
        print(*summary, sep="\n")
        log.with_suffix(".txt").write_text("\n".join(summary)+"\n", encoding="utf-8")
        if not state.startswith("CLAS activity confirmed") or status:
            print("For 3D needles with raster shadows start Play-Forest.cmd.")
    if args.descriptor and log.exists():
        state, hints = report(log.read_text(encoding="utf-8-sig", errors="replace").splitlines())
        print(state, *hints, sep="\n")
    elif args.descriptor:
        print("Missing session log. DLSS activation unconfirmed.")
    require(status == 0, "Editor returned " + str(status))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError) as exc:
        sys.exit("WLG: " + str(exc))

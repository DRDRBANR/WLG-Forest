"""Private Windows UE 5.9 Development Editor target with an in-process NVIDIA renderer."""
import argparse
import datetime
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent), str(ROOT/"Setup/Playtest")]
import engine_patch
import prepare
import preview
import ue_clas
import nvidia_forest
from Scene import scene_patch
from Runtime import runtime_patch

spec = importlib.util.spec_from_file_location('wlg_nvidia_tools', HERE.parent/"Build-NVIDIA.py")
nv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nv)
UE_URL = "https://github.com/UnrealEngine/UnrealEngine.git"
UE_TAG = "5.9.0-release"
UE_REV = "3eff67728f3af055923319b71972e86b39cc77bd"
DEFAULT = Path.home()/"GamesDev/UE-WLG59"
PROJECT = ROOT/"Local/NativeForest"
VENDOR = PROJECT/"External/NVIDIA"
BIN = Path("_bin/RelWithDebInfo")
ABI = HERE/"Plugin/Source/WLGNativeForest/Private/WLGForestABI.h"
TARGET = "dx12_forest_ray_tracing"
SDK = VENDOR/"_build/_deps"/engine_patch.SDK_PACKAGE
CMAKE_SOURCE = "add_executable(${PROJECT_NAME} ${EXE_SOURCES} ${TINYXML2_SOURCES} ${TINYEXR_SOURCES})"
CMAKE_DLL = """# The Unreal process owns Agility, input, window, presentation and device creation.
list(FILTER EXE_SOURCES EXCLUDE REGEX "(^|/)main[.]cpp$")
add_library(${PROJECT_NAME} SHARED ${EXE_SOURCES} ${TINYXML2_SOURCES} ${TINYEXR_SOURCES} src/WLGRenderer.cpp)
set_target_properties(${PROJECT_NAME} PROPERTIES OUTPUT_NAME WLGRenderer
    RUNTIME_OUTPUT_DIRECTORY_RELWITHDEBINFO "${CMAKE_CURRENT_SOURCE_DIR}/_bin/RelWithDebInfo")"""
RUNTIME = ("WLGRenderer.dll", "dxcompiler.dll", "dxil.dll")
STAMP = ".wlg-native-build.json"


def require(condition, why):
    if not condition:
        raise ValueError(why)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def code_key():
    h = hashlib.sha256((nv.REV + UE_REV).encode())
    for directory in (HERE, ROOT/"Setup/Playtest/Source"):
        for p in sorted(directory.rglob('*')):
            if p.is_file() and p.suffix in (".py", ".cs", ".h", ".hpp", ".cpp", ".uplugin", ".usf", ".inl"):
                if not p.name.startswith("test_") and "tests" not in p.parts:
                    h.update(p.relative_to(ROOT).as_posix().encode())
                    h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    for p in scene_patch.wlg_scatter.source_paths():
        h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def stage_sample(source, dest):
    """Patch one isolated tree only. Never edit the clean checkout or user changes."""
    source = source.resolve(strict=True)
    require(source != dest and not dest.is_relative_to(source), "Invalid native output directory.")
    preview.checked(dest.parent)
    preview.checked(dest)
    tag = ".wlg-native-source"
    key = code_key()
    if dest.exists():
        require((dest/tag).is_file(), "Unrecognized directory. Move it aside: " + str(dest))
        if (dest/tag).read_text().strip() == key:
            return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        staged = Path(tmp)/"source"
        def ignore(parent, names):
            skip = {".git", ".DS_Store", "__pycache__"}
            if Path(parent) == source:
                skip |= {"_bin", "_build", ".vs", "_install"}
            return skip
        shutil.copytree(source, staged, ignore=ignore, symlinks=True)
        for obj in staged.rglob("*"):
            if obj.is_symlink():
                require(obj.resolve().is_relative_to(staged), "External link in sample: " + str(obj))
        scene_patch.patch(staged)
        runtime_patch.patch(staged)
        shutil.copyfile(ABI, staged/"src"/ABI.name)
        cmake = staged/"CMakeLists.txt"
        text = cmake.read_text(encoding="utf-8")
        require(text.count(CMAKE_SOURCE) == 1, "NVIDIA CMake target has changed.")
        cmake.write_text(text.replace(CMAKE_SOURCE, CMAKE_DLL), encoding="utf-8")
        (staged/tag).write_text(key+"\n")
        if dest.exists():
            old = dest.with_name("Previous-"+datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
            dest.rename(old)
            print("Previous local build retained:", old)
        staged.rename(dest)


def game(engine, budget):
    require(not os.environ.get("WLG_ORIGINAL") and preview.LEVEL.startswith("/Game/WLG_Dusk/Maps/L_"),
            "Choose a Boreal map for the native profile.")
    overlay = ue_clas.overrides(ROOT/"Unreal")
    descriptor = prepare.prepare(ROOT, engine, native_forest=True)
    target = descriptor.parent
    for name, origin in overlay.items():
        local = preview.local_file(target, name)
        preview.copy_input(origin, local)
        require(sha(local) == sha(origin), "Failed to verify Nanite fallback " + name.name)
    plugin = target/"Plugins/WLGNativeForest"
    for src in (HERE/"Plugin").rglob("*"):
        if src.is_file() and src.suffix in (".cs", ".h", ".cpp", ".usf", ".uplugin"):
            dest = preview.local_file(target, plugin.relative_to(target)/src.relative_to(HERE/"Plugin"))
            preview.copy_input(src, dest)
    doc = preview.read_json(descriptor)
    doc["EngineAssociation"] = ""
    doc["Plugins"].append({"Name":"WLGNativeForest", "Enabled":True, "PlatformAllowList":["Win64"]})
    preview.write_text(descriptor, json.dumps(doc, ensure_ascii=False, indent=2)+"\n")
    # Use the same unjittered lens for both cameras. Stock UE and CLAS profiles keep TSR.
    ini = target/"Config/DefaultEngine.ini"
    config = ue_clas.engine_ini(ini.read_text(encoding="utf-8-sig"), shadows=False)
    require(config.count("r.AntiAliasingMethod=4") == 1, "Unexpected AA configuration")
    preview.write_text(ini, config.replace("r.AntiAliasingMethod=4","r.AntiAliasingMethod=1") +
                       "r.ScreenPercentage=100\nr.DynamicRes.OperationMode=0\n")
    scene = scene_patch.export(preview.checked(target/"Scenes"), budget)
    meta = preview.read_json(scene.with_name("WLG-Bridge.json"))
    require(preview.LEVEL == "/Game/WLG_Dusk/Maps/L_"+meta["level"] and math.isfinite(meta["y0"])
            and isinstance(meta["trees"], int) and meta["trees"] > 0, "Mismatch between UE and NVIDIA map.")
    default = (ROOT/"Unreal/Config/DefaultGame.ini").read_text(encoding="utf-8-sig")
    preview.write_text(target/"Config/DefaultGame.ini", default.rstrip() +
        f"\n\n[WLGNativeForest]\nMap={preview.LEVEL}\nScene={scene.relative_to(target).as_posix()}\n"
        f"TerrainMinimum={meta['y0']:.9g}\nTrees={meta['trees']}\n")
    print("Scene:", scene, "trees:", meta["trees"], "PTLAS capacity:", budget, "%")
    return descriptor


def build_env(git, cmake):
    env = {k:v for k,v in os.environ.items() if not k.startswith(("GIT_", "CMAKE_"))}
    env.update(GIT_ALLOW_PROTOCOL="https", GIT_TERMINAL_PROMPT="0", GIT_CONFIG_GLOBAL="NUL",
               GIT_CONFIG_NOSYSTEM="1", GIT_NO_REPLACE_OBJECTS="1")
    env["PATH"] = str(git.parent)+os.pathsep+str(cmake.parent)+os.pathsep+env["PATH"]
    return env


def run(cmd, cwd, env=None):
    print(">", sp.list2cmdline([str(x) for x in cmd]), flush=True)
    sp.run(cmd, check=True, cwd=cwd, env=env)


def checkout(git, dest, url, revision, env, ref):
    preview.checked(dest.parent)
    preview.checked(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            src = Path(tmp)/"src"
            src.mkdir()
            for args in (["init","--quiet"], ["remote","add","origin",url],
                         ["fetch","--no-tags","--depth","1","origin",ref]):
                run([git, "-c", "core.longpaths=true", *args],src,env)
            require(nv.output([git,"rev-parse","FETCH_HEAD^{commit}"],src,env)==revision,
                    "Unexpected revision downloaded.")
            run([git,"-c","core.longpaths=true","-c","core.autocrlf=false","checkout","--detach",revision],src,env)
            src.rename(dest)
    require((dest/".git").is_dir() and not (dest/".git").is_symlink(), "Expected dedicated Git checkout.")
    for args, expected in ((["remote","get-url","--all","origin"], url), (["rev-parse","HEAD"],revision)):
        require(nv.output([git,*args],dest,env)==expected, "Wrong origin or revision. Left untouched: "+str(dest))


def download_sample(git, env):
    source = nv.TARGET
    checkout(git,source,nv.URL,nv.REV,env,nv.REV)
    nv.verify(git, source, env)
    run([git, "-c", "core.longpaths=true", "submodule", "update", "--init","--recursive","--checkout"],source,env)
    modules = sp.check_output([git,"submodule","status","--recursive"], cwd=source,env=env)
    require(modules and all(line.startswith(b" ") for line in modules.splitlines()), "Verify NVIDIA submodules.")
    nv.verify(git, source, env)
    return source


def build(engine, budget):
    git, cmake, generator, vs = nv.prerequisites()
    env = build_env(git, cmake)
    if engine.exists():
        engine_patch.source(engine)
    else:
        print("Unreal engine source:", UE_URL, UE_TAG, "=>", engine)
        print("Downloading or using Unreal Engine is subject to https://www.unrealengine.com/eula")
        print("This will download and build the engine on this computer and run Epic's Setup.bat.")
        require(input("Type BUILD to download or press Enter to cancel: ").strip()=="BUILD", "Cancelled.")
    checkout(git, engine, UE_URL, UE_REV, env, "refs/tags/"+UE_TAG)
    setup_done = engine/"Engine/Saved/WLGNativeDependencies"
    if not setup_done.is_file():
        run([engine/"Setup.bat"], engine)
        setup_done.parent.mkdir(parents=True,exist_ok=True)
        setup_done.write_text(UE_REV)
    descriptor = game(engine,budget)
    source = download_sample(git,env)
    stage_sample(source,VENDOR)
    run([cmake,"-S",".","-B","_build","-G",generator,"-A","x64","-DCMAKE_GENERATOR_INSTANCE="+vs,
         "-DDXFOREST_ENABLE_AUDIO=OFF","-DUSE_STREAMLINE_FG=OFF","-DDXFOREST_BUILD_BACKEND_TEST=OFF",
         "-DOMMLOD_BUILD_TESTS=OFF","-DDXFOREST_VALIDATE_SHADERS=ON"],VENDOR,env)
    run([cmake,"--build","_build","--config","RelWithDebInfo","--target",TARGET,"--parallel","4"],VENDOR,env)
    for name in RUNTIME:
        require((VENDOR/BIN/name).is_file(), "Missing runtime file: "+name)
    blob = (VENDOR/BIN/RUNTIME[0]).read_bytes()
    require(all(s in blob for s in (b"WLGStart\0",b"WLGRender\0",b"WLGStop\0")), "Missing renderer exports.")
    engine_patch.apply(engine, SDK)
    run([engine/"GenerateProjectFiles.bat"], engine)
    ubt = engine/"Engine/Build/BatchFiles/Build.bat"
    for name, options in (("UnrealEditor",[]), ("ShaderCompileWorker",[]),
                          ("WLGForestEditor",["-Project="+str(descriptor)])):
        run([ubt,name,"Win64","Development",*options,"-WaitMutex","-NoHotReloadFromIDE"], engine)
    editor = engine/"Engine/Binaries/Win64/UnrealEditor.exe"
    require(b"WLGNativeForestPreviewReady\0" in editor.read_bytes(), "UE editor lacks preview bootstrap export.")
    manifest = build_manifest(engine)
    preview.write_text(PROJECT/STAMP, json.dumps(manifest, indent=2))
    print("Local Win64 build complete. Launch Play-Native.cmd.")


def build_manifest(engine):
    binaries = [VENDOR/BIN/name for name in RUNTIME]
    binaries += [PROJECT/"Plugins/WLGNativeForest/Binaries/Win64/UnrealEditor-WLGNativeForest.dll",
                 PROJECT/"Binaries/Win64/UnrealEditor-WLGForest.dll"]
    return {"project":code_key(), "engine":str(engine), "revision":UE_REV,
            "binaries":{p.relative_to(PROJECT).as_posix():sha(p) for p in binaries}}


def result(text):
    if "WLG_FALLBACK" in text or "WLG_REJECTED_FRAME" in text or "Fatal error:" in text:
        return "FALLBACK_OR_ERROR"
    if (re.search(r"WLG_MAP .+ trees=[1-9]\d*", text) and
        re.search(r"WLG_GPU PTLAS=1 OMM=1 CLAS=1 hitSamples=[1-9]\d* frame=\d+", text) and
        re.search(r"WLG_SWITCH native trees=[1-9]\d*", text) and
        re.search(r"WLG_RESOLVE passes=[1-9]\d* size=\d+x\d+", text)):
        return "GPU_HITS_AND_RESOLVE"
    return "UNCONFIRMED"


def play(engine, budget):
    require((PROJECT/STAMP).is_file(), "Run Build-Native.cmd first.")
    require(preview.read_json(PROJECT/STAMP) == build_manifest(engine),
            "Native sources or binaries changed. Run Build-Native.cmd.")
    require(engine_patch.check(engine,SDK) == "patched", "Engine patch missing.")
    problems = nvidia_forest.gpu_check()
    require(not problems,"\n".join(problems))
    descriptor = game(engine,budget)
    exe = engine/"Engine/Binaries/Win64/UnrealEditor.exe"
    log = PROJECT/"Saved/Logs"/datetime.datetime.now().strftime("Native-%Y%m%d-%H%M%S-%f.log")
    log.parent.mkdir(exist_ok=True,parents=True)
    argv = [str(exe), str(descriptor), preview.LEVEL+"?game=/Script/WLGForest.WLGWalkMode",
            "-game","-dx12","-WLGNativeForest","-windowed","-ResX=1280","-ResY=720","-log","-NoSplash"]
    # One process. No game capture, IPC, external sample window or second swap chain.
    command = sp.list2cmdline(argv) + ' -abslog="'+str(log)+'"'
    print("Starting the WLG native profile. The Nanite forest stays visible while shaders build.")
    print("UE log:",log,flush=True)
    status = sp.run(command, cwd=exe.parent).returncode
    summary = result(log.read_text(encoding="utf-8-sig",errors="replace") if log.is_file() else "")
    print("NVIDIA in Unreal:",summary,"exit:",status)
    require(status == 0 and summary == "GPU_HITS_AND_RESOLVE", "Review the UE log. Play-Forest.cmd remains available.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build","play","check","prepare","restore"))
    parser.add_argument("--ue", type=Path, default=Path(os.environ.get("WLG_NATIVE_UE",DEFAULT)))
    parser.add_argument("--budget", type=int, default=35)
    opts = parser.parse_args()
    require(1<=opts.budget<=100,"PTLAS percentage must be in 1..100.")
    engine = opts.ue.expanduser().resolve()
    if opts.action == "prepare":
        print(game(engine,opts.budget))
        return
    if opts.action == "restore":
        print(engine_patch.restore(engine))
        return
    require(sys.platform == "win32" and sys.maxsize > 2**32,"Win64 is required for build, play and check.")
    require(not any(c in str(engine)+str(ROOT) for c in '\n\r"%!&^|<>'), "Use a simple local development path.")
    if opts.action == "check":
        nv.prerequisites()
        print("Free disk space on project volume (GiB):",shutil.disk_usage(ROOT).free//2**30)
        print("UE source:", engine, "present" if engine.exists() else "download required")
        if engine.exists(): engine_patch.source(engine)
        problems = nvidia_forest.gpu_check()
        require(not problems, "\n".join(problems))
        print("Preliminary checks passed. Actual GPU support is tested at run time.")
    elif opts.action == "build":
        build(engine,opts.budget)
    else:
        play(engine,opts.budget)


if __name__ == "__main__":
    try:
        main()
    except (OSError,ValueError,KeyError,sp.SubprocessError,EOFError) as error:
        sys.exit("WLG: "+str(error))

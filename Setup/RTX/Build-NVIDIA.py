"""Opt-in Windows build of NVIDIA's pinned renderer with the WLG placement reader."""
import ctypes
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))  # UE runs Python with -I.
import wlg_scatter

URL = "https://github.com/nvpro-samples/dx12_forest_ray_tracing.git"
REV = "86e32b7be0cdea001c2f5ec675ee4dffe64e331d"
NAME = "dx12_forest_ray_tracing"
TARGET = Path.home()/"GamesDev"/NAME


def require(ok, message):
    if not ok:
        raise ValueError(message)


def tool(name, other):
    for candidate in [*other, shutil.which(name)]:
        if candidate and Path(candidate).is_absolute() and Path(candidate).is_file():
            return Path(candidate)
    return None


def output(cmd, cwd=None, env=None):
    return sp.check_output(cmd, cwd=cwd, env=env, encoding="utf-8", errors="replace").strip()


def report_toolchain(vs, version, ue59, log):
    # CMake may accept an older Build Tools instance than the pinned UE.
    # Leave final selection to UBT, which can also see other installations.
    tools = Path(vs)/"VC/Tools/MSVC"
    installed = sorted(p.name for p in tools.glob("*") if (p/"bin/Hostx64/x64/cl.exe").is_file())
    lines = ["Visual Studio instance: "+version+" ("+str(vs)+")",
             "MSVC x64 installed: "+(", ".join(installed) or "not detected in this instance")]
    major_minor = tuple(map(int, version.split(".")[:2]))
    if ue59 and major_minor < (17, 14):
        lines.append("WLG: UE 5.9 needs VS 2022 Build Tools 17.14 or newer. "
                     "Update this instance and its MSVC v143 x64 tools in Visual Studio Installer.")
    for line in lines:
        print(line)
        if log is not None:
            print(line, file=log, flush=True)


def prerequisites(*, ue59=False, log=None):
    errors = []
    pf = Path(os.environ["ProgramFiles"])
    git = tool("git.exe", [pf/"Git/cmd/git.exe", Path(os.environ["LOCALAPPDATA"])/"Programs/Git/cmd/git.exe"])
    if not git:
        errors.append("Git for Windows missing: https://git-scm.com/download/win")
    vswhere = Path(os.environ["ProgramFiles(x86)"])/"Microsoft Visual Studio/Installer/vswhere.exe"
    vs = ""
    if vswhere.is_file():
        found = json.loads(output([vswhere, "-latest", "-products", "*", "-requires",
                     "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                     "-version", "[17.0,19.0)", "-format", "json", "-utf8"]).lstrip("\ufeff"))
        if found:
            vs = found[0]["installationPath"]
            vs_version = found[0]["installationVersion"]
    if not vs:
        errors.append("Visual Studio 2022/2026 or Build Tools missing. Use VS Installer > Desktop development with C++ (x64) and Windows SDK.")
    sdk = Path(os.environ["ProgramFiles(x86)"])/"Windows Kits/10/Include"
    if not any(sdk.glob("*/um/d3d12.h")):
        errors.append("Windows SDK headers not found in Windows Kits/10. Check the SDK in Visual Studio Installer.")
    embedded = [Path(vs)/"Common7/IDE/CommonExtensions/Microsoft/CMake/CMake/bin/cmake.exe"] if vs else []
    cmake = tool("cmake.exe", [pf/"CMake/bin/cmake.exe", *embedded])
    generators = []
    if cmake:
        cm_version = re.search(r"cmake version (\d+)\.(\d+)", output([cmake, "--version"]))
        if cm_version and tuple(map(int,cm_version.groups())) >= (3,22):
            generators = re.findall(r"Visual Studio (?:18 2026|17 2022)", output([cmake,"--help"]))
    if not generators:
        errors.append("CMake 3.22+ with the Visual Studio generator required: https://cmake.org/download/ or Visual Studio Installer.")
    vulkan = os.environ.get("VULKAN_SDK")
    if not vulkan or not (Path(vulkan)/"Include/vulkan/vulkan.h").is_file():
        errors.append("Vulkan SDK headers missing. Check VULKAN_SDK and reopen the launcher. https://vulkan.lunarg.com/sdk/home")
    require(not errors, "\n".join(errors))
    gen = next((g for g in generators if g.split()[2] == vs_version.split(".")[0]), None)
    require(gen, "Upgrade CMake to support your Visual Studio installation.")
    report_toolchain(vs, vs_version, ue59, log)
    print("Git:", git, "\nCMake:", cmake, "\nGenerator:", gen, "\nVulkan:", vulkan)
    return git, cmake, gen, vs


def verify(git, folder, env):
    require((folder/".git").is_dir() and not folder.is_symlink() and
            not getattr(folder,"is_junction",lambda:False)() and not (folder/".git").is_symlink(), "Not a standalone Git clone. Existing folder left intact.")
    def query(*args):
        return output([git, "--no-optional-locks", *args], cwd=folder, env=env)
    require(Path(query("rev-parse","--show-toplevel")).resolve() == folder.resolve(), "Unexpected checkout root.")
    require(query("remote","get-url","--all","origin") == URL, "Unexpected origin. No build.")
    require(query("rev-parse","HEAD") == REV, "Different revision. Existing checkout left intact.")
    require(not query("status","--porcelain","--untracked-files=normal","--ignore-submodules=none"),
            "Local changes detected. No reset performed.")
    print("Source revision verified:", REV)


def build_renderer(root, run, cmake, gen, vs):
    # Keep the vendor source unchanged throughout dependency downloads.
    run(cmake,"-S",".","-B","_build","-G",gen,"-A","x64",
        "-DCMAKE_GENERATOR_INSTANCE="+vs, "-DDXFOREST_ENABLE_AUDIO=OFF")
    try:
        wlg_scatter.install(root)
        run(cmake,"--build","_build","--config","RelWithDebInfo","--target",NAME,"--parallel","4")
    finally:
        # Only undo the known edit. A concurrent manual change is never reset.
        wlg_scatter.restore(root)
    exe = root/"_bin/RelWithDebInfo"/(NAME+".exe")
    require(exe.is_file(), "Build ended without the expected EXE.")
    require(wlg_scatter.has_importer(exe), "EXE has no WLG positioning reader. Check the build output.")
    return exe


def main():
    require(sys.platform == "win32" and ctypes.sizeof(ctypes.c_void_p)==8, "Requires 64-bit Windows.")
    git, cmake, gen, vs = prerequisites()
    env = os.environ.copy()
    for key in list(env):
        if key.startswith(("GIT_", "CMAKE_")):
            del env[key]
    env.update(GIT_ALLOW_PROTOCOL="https", GIT_TERMINAL_PROMPT="0", GIT_CONFIG_GLOBAL="NUL",
               GIT_CONFIG_NOSYSTEM="1", GIT_NO_REPLACE_OBJECTS="1")
    env["PATH"] = str(git.parent)+os.pathsep+str(cmake.parent)+os.pathsep+env["PATH"]
    def run(*cmd):
        sp.run(cmd, check=True, cwd=TARGET, env=env)
    require(not TARGET.parent.is_symlink() and not getattr(TARGET.parent,"is_junction",lambda:False)(),
            "Use the manual instructions for redirected GamesDev folders.")
    fresh = not TARGET.exists()
    if not fresh:
        verify(git, TARGET, env)
        for sub in ("_build", "_bin"):
            folder = TARGET/sub
            if folder.exists():
                require((TARGET/".git"/"WLG-build").is_file() and not folder.is_symlink()
                        and not getattr(folder,"is_junction",lambda:False)(),
                        "Existing external build left intact. Use its EXE with NVIDIA-Forest.cmd --exe.")
    print("\nNVIDIA reference sample:", URL, "\nRevision:", REV, "\nDestination:", TARGET)
    print("This builds local C++ code. Git downloads pinned submodules from GitHub/GitLab.")
    print("CMake downloads the Agility SDK, DXC, Slang, DLSS and Streamline from their upstream sources.")
    print("During compilation WLG temporarily patches the verified forest_generator.cpp, then restores it.")
    print("The resulting EXE reads WLG-Positions.csv for tree species and positions in the terrain plane.")
    print("Height, scale and rotation still use the NVIDIA renderer's rules.")
    print("Review NVIDIA-Forest.md and component licenses first. No SDK installation or system changes.")
    if input("Type BUILD and press Enter to proceed, or press Enter to cancel: ").strip()!="BUILD":
        print("Cancelled.")
        return
    if fresh:
        TARGET.mkdir(parents=True,exist_ok=False)
        run(git,"init","--quiet")
        run(git,"remote","add","origin",URL)
        run(git,"fetch","--depth","1","--no-tags","origin",REV)
        require(output([git,"rev-parse","FETCH_HEAD"],TARGET,env)==REV, "Unexpected source revision.")
        run(git,"checkout","--detach",REV)
    verify(git, TARGET, env)
    run(git, "submodule","update","--init","--recursive","--checkout")
    submodules = output([git, "submodule","status","--recursive"],TARGET,env)
    require(submodules and all(line.lstrip()[0] not in "-+U" for line in submodules.splitlines()),
            "Submodule verification failed.")
    verify(git, TARGET, env)
    (TARGET/".git"/"WLG-build").touch(exist_ok=True)
    exe = build_renderer(TARGET, run, cmake, gen, vs)
    verify(git, TARGET, env)
    print("Built WLG renderer:",exe,"\nNext: NVIDIA-Forest.cmd --check, then NVIDIA-Forest.cmd --run")


if __name__=="__main__":
    try:
        main()
    except (ValueError, KeyError, EOFError, OSError, sp.SubprocessError) as error:
        sys.exit("WLG: "+str(error))

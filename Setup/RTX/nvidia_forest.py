"""Local WLG terrain + plant export, system check and standalone NVIDIA DX12 test."""
import argparse
import ctypes
import contextlib
import io
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import uuid

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # The Unreal interpreter runs isolated.
import nvforest
import wlg_biome
import wlg_scatter

ROOT = HERE.parents[1]
LOCAL = ROOT/"Local/RTX"
BINARY = "dx12_forest_ray_tracing.exe"
REV = "86e32b7be0cdea001c2f5ec675ee4dffe64e331d"
MESHES = ROOT/"Data/Boreal"


def source_paths():
    return [*nvforest.layout_files(), ROOT/"Tools/generate.py", HERE/"nvforest.py",
            HERE/"wlg_biome.py", HERE/"nvidia_forest.py",
            *wlg_biome.source_paths(MESHES), *wlg_scatter.source_paths()]


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False)+"\n", encoding="utf-8")


def export(base, budget):
    # A new content key invalidates the NVIDIA cache even for same-size edits.
    key = hashlib.sha256(f"{REV}/{budget}".encode())
    sources = source_paths()
    for item in sources:
        key.update(item.name.encode())
        key.update(hashlib.sha256(item.read_bytes()).digest())
    kind = "Boreal" if sources[0].parent.name == "Boreal" else "Dusk"
    dest = base/(kind+"-"+key.hexdigest()[:16])
    scene = dest/"WLG.nvforest"
    if not dest.exists():
        base.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            out = Path(tmp)/"stage"
            views = []
            with contextlib.redirect_stdout(io.StringIO()):
                config_path = nvforest.generate(out, bench_views=views)
            plants = wlg_biome.export(MESHES, out/"WLG-Plants")
            world = json.loads(sources[0].read_text(encoding="utf-8-sig"))
            total = wlg_scatter.export(world, out)
            print(f"WLG layout: {total} trees, species + ground coordinates.")
            data = json.loads(config_path.read_text(encoding="utf-8"))
            data.update({
                "biome": "WLG-Plants", "forestPtlasMaxInstanceCountPercentage": budget,
                "maxPlantsPerHectareMedium": 0,
                "maxPlantsPerHectareGroundCover": 0,
                "player": {"mode": 1, "preventBelowGround": True, "restrictToTerrainBounds": True},
                "dlss": {"mode": 3, "useRR": True},
                "hdr": False, "hdrCompositing": False,
                "environment": {"dayOfYear": 359, "timeOfDay": 16.25,
                                "cloudCover": 0.32, "skyBrightness": 0.82, "useSkylight": True},
                "rendering": {"toneMapping": {"exposure": -0.22, "highlights": -0.25,
                                             "shadows": 0.015, "saturation": 0.84},
                              "bloom": {"intensity": 0.035, "threshold": 1.65}},
                "lights": {"enabled": False}
            })
            write_json(out/"PlantCounts.json", plants)
            # Camera offset is constant for all WLG views. Camera axes in
            # NVIDIA are (x,height,y) relative to the minimum terrain height.
            y0 = next(v for v in views if v["name"] == "BlueIce")["pos"][2]-data["camera"]["eye"][1]
            def camera_space(v):
                return [v[0], round(v[2]-y0, 4), v[1]]
            first = next(v for v in views if v["name"] == "Porch")
            data["camera"].update(eye=camera_space(first["pos"]), ctr=camera_space(first["target"]))
            write_json(config_path, data)
            bench = {"warmupFrames": 60, "frames": 120, "rounds": 2, "fps": 60,
                     "order": "rotate", "output": "stats.csv",
                     "views": [{"name": v["name"], "camera": {
                        "eye": camera_space(v["pos"]), "ctr": camera_space(v["target"]),
                        "up": [0,1,0], "fov": 63}, "time": 0}
                        for v in views if v["name"] in ("Porch", "BlueIce", "Mill")],
                     "variants": [{"name": "WLG-"+kind}]}
            write_json(out/"WLG-Bench.json", bench)
            out.rename(dest)
    for name in ("Height.exr", "Zones.png", "Canopy.png", "Snow.png", "WLG.nvforest",
                 "WLG-Bench.json", "PlantCounts.json", wlg_scatter.FILENAME,
                 *("WLG-Plants/"+k for k in wlg_biome.output_names())):
        item = dest/name
        if not item.is_file() or not item.stat().st_size:
            raise ValueError(f"Incomplete local output {item}. Rename {dest.name} and retry.")
    print("Scene ready:", scene)
    return scene


def gpu_check():
    import winreg
    sys32 = Path(os.environ["SystemRoot"])/"System32"
    status = []
    # D3D12CreateDevice with a null output probes the default adapter only.
    # A successful query normally returns S_FALSE (1), not S_OK.
    probe = ctypes.WinDLL(str(sys32/"d3d12.dll")).D3D12CreateDevice
    probe.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
    probe.restype = ctypes.c_int32
    iid = ctypes.create_string_buffer(uuid.UUID("189819f1-1db6-4b57-be54-1821339b85f7").bytes_le)
    result = probe(None, 0xB000, iid, None)
    if result < 0:
        status.append(f"Default adapter D3D12 probe failed: HRESULT {result & 0xffffffff:#x}")
    else:
        print("D3D12 default adapter: basic device supported.")
    key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as handle:
            developer = winreg.QueryValueEx(handle, "AllowDevelopmentWithoutDevLicense")[0]
    except OSError:
        developer = None
    if developer != 1:
        status.append("Windows Developer Mode not confirmed. The NVIDIA sample needs preview DXR features.")
    smi = next((p for p in (sys32/"nvidia-smi.exe",
                           Path(os.environ["ProgramFiles"])/"NVIDIA Corporation/NVSMI/nvidia-smi.exe")
                if p.is_file()), None)
    if not smi:
        print("nvidia-smi unavailable. Verify RTX and driver 621.01+ manually.")
    else:
        query = subprocess.run([str(smi), "--query-gpu=name,driver_version,memory.total",
                                "--format=csv,noheader,nounits"], capture_output=True, timeout=15)
        valid = False
        for line in query.stdout.decode(errors="replace").splitlines():
            print("Adapter, driver, VRAM (MiB):", line)
            match = re.search(r"RTX[^,]*,\s*(\d+)\.(\d+)", line, re.I)
            if match and tuple(map(int, match.groups())) >= (621, 1):
                valid = True
        if query.returncode != 0:
            print("Driver query failed. Verify RTX and driver 621.01+ manually.")
        elif not valid:
            status.append("No RTX adapter with NVIDIA driver 621.01+ was detected.")
    print("Resizable BAR, PTLAS, OMM and CLAS support require verification by the DX12 sample.")
    return status


def check_exe(path):
    if not path.is_file() or path.name.lower() != BINARY:
        return [f"Missing {BINARY}. See Setup/RTX/NVIDIA-Forest.md or pass --exe PATH."]
    return [f"Missing runtime: {x}" for x in ("D3D12/D3D12Core.dll","dxcompiler.dll","dxil.dll")
            if not (path.parent/x).is_file()]


def arguments(exe, scene, resolution, bench):
    cmd = [str(exe), str(scene), "--forcedresolution", str(resolution)]
    if bench:
        cmd.extend(["--headless", "1", "--bench", str(scene.with_name("WLG-Bench.json")),
                    "--benchout", "stats.csv", "--vsync", "0"])
    return cmd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    for flag in ("check", "export", "run", "bench"):
        mode.add_argument("--"+flag, action="store_true")
    parser.add_argument("--budget", type=int, default=35, choices=range(5,101), metavar="5..100")
    parser.add_argument("--resolution", type=int, default=720, choices=(720,1080,1440,1620,2160))
    parser.add_argument("--exe", type=Path)
    args = parser.parse_args()
    base = LOCAL/"Scenes"
    if args.export:
        export(base, args.budget)
        return
    if sys.platform != "win32" or struct.calcsize("P") != 8:
        raise ValueError("64-bit Windows required. Use --export for offline conversion.")
    default = Path.home()/"GamesDev/dx12_forest_ray_tracing/_bin/RelWithDebInfo"/BINARY
    exe = (args.exe or default).resolve()
    errors = check_exe(exe) + gpu_check()
    errors.extend(f"Missing WLG source: {p}" for p in source_paths() if not p.is_file())
    for path in (base, exe):
        if str(path).encode("mbcs", "replace").decode("mbcs") != str(path):
            errors.append(f"Path outside the system code page: {path}")
    if errors:
        raise ValueError("\n".join(errors))
    if wlg_scatter.has_importer(exe):
        print("WLG placement importer detected. Look for WLGPTLAS_POSITION_V1 in the renderer log.")
    else:
        print("Stock renderer: procedural placement only. Run Build-NVIDIA.cmd for WLG positions.")
    print("Basic checks passed. No system settings changed.")
    if not (args.run or args.bench):
        return
    scene = export(base, args.budget)
    output = LOCAL/"Runs"/datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    output.mkdir(parents=True)
    env = os.environ.copy()
    env["SL_DISABLE_OTA"] = "1"
    env["DXFOREST_VERBOSE"] = "1"
    print("NVIDIA standalone renderer. Local run folder:", output, flush=True)
    result = subprocess.run(arguments(exe,scene,args.resolution,args.bench), cwd=output, env=env)
    if result.returncode:
        raise ValueError(f"NVIDIA sample exited with code {result.returncode}. Check the console output.")
    if args.bench:
        if not (output/"stats_summary.csv").is_file():
            raise ValueError("Missing summary. No benchmark confirmed.")
        print("GPU timing summary:", output/"stats_summary.csv")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, struct.error, subprocess.SubprocessError) as exc:
        sys.exit("WLG: "+str(exc))

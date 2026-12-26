"""Private UE 5.9 source checkout only, Win64 Development Editor.

Select an isolated preview runtime for this editor. Enable both preview features
together at LaunchWindowsStartup, before the first adapter probe. Never change
an installed engine, the system runtime, or a user's Windows developer settings.
Use restore, then rebuild, before returning this editor to regular use.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import tempfile


LAUNCH = Path("Source/Runtime/Launch/Private/Windows/LaunchWindows.cpp")
ADAPTER = Path("Source/Runtime/D3D12RHI/Private/Windows/WindowsD3D12Device.cpp")
VIEW = Path("Source/Runtime/Engine/Public/SceneViewExtension.h")
RENDER = Path("Source/Runtime/Renderer/Private/DeferredShadingRenderer.cpp")
FILES = (LAUNCH, ADAPTER, VIEW, RENDER)
DLLS = ("D3D12Core.dll", "d3d12SDKLayers.dll")
STAGE = Path("Binaries/Win64/WLGAgility722")
STATE = Path("Saved/WLGNativeForest722")
GUARD = "WITH_EDITOR && UE_BUILD_DEVELOPMENT && !IS_PROGRAM && defined(_M_X64)"
MARK = "WLGNativeForestPreviewReady"
SDK_PACKAGE = "AgilitySDK-1.722.0-preview"

# Keep UE's stable header set throughout RHI. Only the NVIDIA DLL uses
# the preview COM interface definitions. The EXE selects their runtime.
EXPORTS = r'''#if @GUARD@
extern "C"
{
    __declspec(dllexport) extern const uint32 D3D12SDKVersion = 722u;
    __declspec(dllexport) const char* D3D12SDKPath = ".\\WLGAgility722\\";
    static uint32 GWLGPreviewVersion = 0;
    __declspec(dllexport) uint32 WLGNativeForestPreviewReady() { return GWLGPreviewVersion; }
}

static void WLGEnableForestPreview()
{
    // Keep the system loader alive for the lifetime of the process.
    static HMODULE Loader = ::LoadLibraryExW(L"d3d12.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
    using FEnable = HRESULT (WINAPI*)(uint32, const GUID*, void*, uint32*);
    FEnable Enable = Loader ? reinterpret_cast<FEnable>(
        FPlatformProcess::GetDllExport(Loader, TEXT("D3D12EnableExperimentalFeatures"))) : nullptr;
    // Values from the very same NuGet headers used by the renderer.
    const GUID Features[] = {
        @SHADER@, // D3D12ExperimentalShaderModels
        @RAY@     // D3D12RaytracingPreview
    };
    if (Enable && SUCCEEDED(Enable(UE_ARRAY_COUNT(Features), Features, nullptr, nullptr)))
    {
        GWLGPreviewVersion = 722u;
    }
    else
    {
        ::OutputDebugStringW(L"WLG: D3D12 preview activation failed. Check Windows Developer Mode and Agility 722.\n");
    }
}
#elif D3D12_CORE_ENABLED'''
BOOT = '''#if @GUARD@
    if (FParse::Param(CmdLine, TEXT("WLGNativeForest")))
    {
        WLGEnableForestPreview();
    }
#endif
'''
HOOK = '''#if PLATFORM_WINDOWS
#define WLG_FOREST_VIEW_HOOK 1
public:
    virtual void WLGRenderForest_RenderThread(FRDGBuilder&, const FSceneView&, FIntRect, FRDGTextureRef, FRDGTextureRef) {}
#endif'''
BEFORE_FOG = '''#if PLATFORM_WINDOWS
            // Write the forest into linear scene color and depth before sky/fog composition.
            if (!bHasRayTracedOverlay && !IsForwardShadingEnabled(ShaderPlatform))
            {
                for (FSceneViewExtensionRef& ViewExtension : ViewFamily.ViewExtensions)
                {
                    for (FViewInfo& View : Views)
                    {
                        RDG_GPU_MASK_SCOPE(GraphBuilder, View.GPUMask);
                        ViewExtension->WLGRenderForest_RenderThread(
                            GraphBuilder, View, View.ViewRect, SceneTextures.Color.Target, SceneTextures.Depth.Target);
                    }
                }
            }
#endif
'''


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def feature(header, name):
    """Emit only numeric literals, including when a UUID has an inline comment."""
    body = re.search(r"\b" + name + r"\s*=\s*\{([^;]+)\}\s*;", header)
    if not body:
        body = re.search(r"\bDEFINE_GUID\s*\(\s*" + name + r"\s*,([^;)]+)\)", header)
    require(body, "Missing SDK GUID " + name)
    nums = re.findall(r"\b(?:0[xX][a-fA-F0-9]+|[0-9]+)(?=[uUlL]*\b)", body[1])
    widths = [32, 16, 16] + [8]*8
    require(len(nums) == 11 and all(int(n, 0) < (1 << w) for n, w in zip(nums, widths)),
            "Unrecognized SDK GUID " + name)
    return "{ " + ", ".join(nums[:3]) + ", { " + ", ".join(nums[3:]) + " } }"


def sdk_files(sdk):
    native = Path(sdk).resolve(strict=True) / "build/native"
    header = (native/"include/d3d12.h").read_text(encoding="utf-8-sig")
    header = re.sub(r"/\*.*?\*/|//[^\n]*", " ", header, flags=re.DOTALL)
    require(re.search(r"#\s*define\s+D3D12_PREVIEW_SDK_VERSION\s+\(?\s*722\b", header)
            and "D3D12_RAYTRACING_PIPELINE_FLAG_ALLOW_CLUSTERED_GEOMETRY" in header,
            "Expected " + SDK_PACKAGE + " from NVIDIA's CMake build")
    result = {}
    for name in DLLS:
        raw = (native/"bin/x64"/name).read_bytes()
        require(raw[:2] == b"MZ" and len(raw) >= 64, "Invalid runtime " + name)
        offset, = struct.unpack_from("<I", raw, 60)
        require(raw[offset:offset+6] == b"PE\0\0\x64\x86", "Expected an x64 DLL " + name)
        result[name] = raw
    return header, result


def edit(data, anchor, replacement):
    require(data.count(anchor.encode()) == 1, "Unsupported UE 5.9 revision or already patched: " + anchor)
    newline = "\r\n" if b"\r\n" in data else "\n"
    return data.replace(anchor.encode(), replacement.replace("\n", newline).encode())


def patches(originals, header):
    exports = EXPORTS.replace("@GUARD@", GUARD)
    exports = exports.replace("@SHADER@", feature(header, "D3D12ExperimentalShaderModels"))
    exports = exports.replace("@RAY@", feature(header, "D3D12RaytracingPreview"))
    launch, adapter = originals[LAUNCH], originals[ADAPTER]
    require(MARK.encode() not in launch and b"UnrealAgilitySDKLink.inl" in launch,
            "Unexpected editor startup code")
    launch = edit(launch, "#if D3D12_CORE_ENABLED", exports)
    affinity = "uint32 LogicalCoreAffinity = 0;"
    launch = edit(launch, affinity, BOOT.replace("@GUARD@", GUARD) + "\t" + affinity)
    require(launch.index(b"WLGEnableForestPreview();") < launch.rindex(b"ErrorLevel = GuardedMain("),
            "Expected launch before engine startup")
    # A second experimental call with only the shader-model ID can remove the device.
    flag = "CVarExperimentalShaderModels.GetValueOnAnyThread() == 1"
    adapter = edit(adapter, "if (" + flag + ")", "if (" + flag + "\n#if " + GUARD +
                   '\n\t\t&& !FParse::Param(FCommandLine::Get(), TEXT("WLGNativeForest"))\n#endif\n\t)')
    view, render = originals[VIEW], originals[RENDER]
    require(b"WLG_FOREST_VIEW_HOOK" not in view and b"WLGRenderForest_RenderThread" not in render,
            "Unexpected existing WLG hook")
    core = '#include "CoreMinimal.h"'
    view = edit(view, core, core + '\n#if PLATFORM_WINDOWS\n#include "RenderGraphFwd.h"\n#endif')
    last = "virtual bool IsActiveThisFrame_Internal(const FSceneViewExtensionContext& Context) const { return true; }"
    view = edit(view, last, last + "\n" + HOOK)
    fog = "const bool bShouldRenderFog = ShouldRenderFog(ViewFamily);"
    render = edit(render, fog, BEFORE_FOG + "\t\t\t" + fog)
    return {LAUNCH: launch, ADAPTER: adapter, VIEW: view, RENDER: render}


def source(ue):
    root = Path(ue).resolve(strict=True)
    engine = root/"Engine"
    require(not (engine/"Build/InstalledBuild.txt").exists()
            and (root/"Setup.bat").is_file() and (root/"GenerateProjectFiles.bat").is_file(),
            "Use a separate Windows source checkout of Unreal Engine, not an installed build.")
    version = json.loads((engine/"Build/Build.version").read_text(encoding="utf-8-sig"))
    require((version.get("MajorVersion"), version.get("MinorVersion")) == (5, 9), "Expected UE 5.9")
    for item in (*FILES, STATE, STAGE):
        require((engine/item).resolve().is_relative_to(root), "Redirected UE path " + str(item))
    return engine


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        name = Path(f.name)
        f.write(data)
    try:
        if path.exists():
            name.chmod(path.stat().st_mode)
        os.replace(name, path)
    finally:
        name.unlink(missing_ok=True)


def snapshots(engine):
    state = engine/STATE
    info = json.loads((state/"state.json").read_text(encoding="utf-8"))
    originals = {}
    for path in FILES:
        raw = (state/path.name).read_bytes()
        require(digest(raw) == info[path.name]["before"], "Invalid backup " + path.name)
        originals[path] = raw
    return originals, info


def check(ue, sdk):
    """Return 'ready' on an unmodified source tree or 'patched' after apply."""
    engine = source(ue)
    header, dlls = sdk_files(sdk)
    current = {p: (engine/p).read_bytes() for p in FILES}
    saved = (engine/STATE).exists()
    originals = snapshots(engine)[0] if saved else current
    expected = patches(originals, header)
    require(not saved or expected == current, "Patch mismatch. Restore and rebuild the private checkout.")
    for name, raw in dlls.items():
        dest = engine/STAGE/name
        if not saved and not dest.exists() and not dest.is_symlink():
            continue
        require(dest.is_file() and not dest.is_symlink() and dest.read_bytes() == raw,
                "Missing or conflicting editor runtime " + name)
    return "patched" if saved else "ready"


def apply(ue, sdk):
    if check(ue, sdk) == "patched":
        return "patched"
    engine = source(ue)
    header, dlls = sdk_files(sdk)
    originals = {p: (engine/p).read_bytes() for p in FILES}
    output = patches(originals, header)
    state = engine/STATE
    info = {p.name: {"before": digest(raw), "after": digest(output[p])} for p, raw in originals.items()}
    state.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=state.parent) as temp:
        backup = Path(temp)/"backup"
        for p, raw in originals.items():
            write(backup/p.name, raw)
        write(backup/"state.json", json.dumps(info).encode())
        backup.rename(state)
    try:
        for name, raw in dlls.items():
            dest = engine/STAGE/name
            if not dest.exists():
                write(dest, raw)
        for p, raw in output.items():
            require((engine/p).read_bytes() == originals[p], "Concurrent source change " + p.name)
            write(engine/p, raw)
        return check(ue, sdk)
    except Exception:
        restore(ue)
        raise


def restore(ue):
    """Do not remove the DLLs needed by a still-running or not-yet-rebuilt editor."""
    engine = source(ue)
    originals, info = snapshots(engine)
    for p in originals:
        require(digest((engine/p).read_bytes()) in (info[p.name]["before"], info[p.name]["after"]),
                "Manual edit to " + p.name + ". Preserving both versions.")
    for p, raw in originals.items():
        if (engine/p).read_bytes() != raw:
            write(engine/p, raw)
    state = engine/STATE
    for p in originals:
        (state/p.name).unlink()
    (state/"state.json").unlink()
    state.rmdir()
    return "restored. Rebuild the editor before removing Binaries/Win64/WLGAgility722."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "apply", "restore"))
    parser.add_argument("--ue", type=Path, required=True, help="directory containing Engine and Setup.bat")
    parser.add_argument("--sdk", type=Path, help="CMake _deps/" + SDK_PACKAGE)
    args = parser.parse_args()
    if args.action != "restore" and args.sdk is None:
        parser.error("--sdk is required for check and apply")
    try:
        print("WLG UE 5.9:", restore(args.ue) if args.action == "restore"
              else {"check": check, "apply": apply}[args.action](args.ue, args.sdk))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, "WLG: " + str(error) + "\n")

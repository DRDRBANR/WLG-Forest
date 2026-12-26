"""Adapt an isolated copy of the pinned NVIDIA sources to an in-process UE host.

The build driver owns the staging directory and copies WLGForestABI.h there.
Leave the standalone sample and the installed UE distribution unchanged.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCES = ("WLGRenderer.cpp", "WLGHostPaths.hpp", "WLGCamera.hpp")


def _header(name):
    include = '#include "' + name + '"'
    return include, include + '\n#include "WLGHostPaths.hpp"'


# One exact match per edit. Fail rather than applying a partial patch on drift.
EDITS = {
    "dx12/dx12_context.cpp": (
        _header("dx12_context.hpp"),
        ("compiler.init(std::filesystem::path())", 'compiler.init(wlg_host::binary / "dxcompiler.dll")'),
        ('setDebugName(m_device.Get(), "dx12::Context device");', '// The shared device belongs to Unreal.'),
    ),
    "renderer/renderer.cpp": (
        _header("renderer.hpp"),
        ("m_shaderCompiler.init()", 'm_shaderCompiler.init(wlg_host::binary / "dxcompiler.dll")'),
        ("exepath   = nvutils::getExecutablePath().parent_path();", "exepath   = wlg_host::binary;"),
        ("sourceDir = exepath / std::filesystem::path(TARGET_EXE_TO_SOURCE_DIRECTORY);",
         "sourceDir = wlg_host::source;"),
        ("[this] { recompileRayTracingPipelines(); }",
         '[this] { if(!recompileRayTracingPipelines()) requestExit(1, "WLG RT compilation failed"); }'),
        ("[this] { recompileAuxPipelines(); }",
         '[this] { if(!recompileAuxPipelines()) requestExit(1, "WLG compute compilation failed"); }'),
        # Only the NVIDIA beauty trace, instance writes and PTLAS belong here.
        # UE owns temporal filtering, fog, display mapping and presentation.
        ("  runFogCompute(cmd);", "  // Preserve the AO attachment alpha (linear hit distance in metres)."),
        ("  runDlssRayReconstruction(cmd, proj);\n  dx12::cmdMemoryBarrier(cmd);\n\n"
         "  runCompositing(cmd);\n  dx12::cmdMemoryBarrier(cmd);", "  // UE samples this frame before tone mapping."),
    ),
    "renderer/resources.cpp": (
        ('#include "../fatal_error_log.hpp"', '#include <stdexcept>'),
        ('fatalerrorlog::fatal("Shader failures are fatal in headless runs; exiting");',
         "throw std::runtime_error(message);"),
    ),
    "forest/forest_dx12_pipelines.cpp": (
        _header("forest_dx12.hpp"),
        ("exepath = nvutils::getExecutablePath().parent_path();", "exepath = wlg_host::binary;"),
        ("{exepath / std::filesystem::path(TARGET_EXE_TO_SOURCE_DIRECTORY), exepath}",
         "{wlg_host::source, exepath}"),
    ),
    "forest_element.cpp": (
        ("const glm::uvec2 swapExtent = m_app->getWindowSize();",
         "const glm::uvec2 swapExtent = m_app ? m_app->getWindowSize() : glm::uvec2(0);"),
    ),
    "forest/forest_dx12_accel.cpp": (
        _header("forest_dx12.hpp"),
        ("data.addOmmGeometry(geometry.Triangles, micromapInfo, geometry.Flags);",
         "data.addOmmGeometry(geometry.Triangles, micromapInfo, geometry.Flags);\n"
         "      if(m_ommArray.gpuAddress) wlg_host::linkedOmm.store(true);"),
    ),
    "forest/forest_dx12_clusters.cpp": (
        _header("forest_dx12.hpp"),
        ("info.OpacityMicromapArray             = forestDx12.m_ommArray.gpuAddress;",
         "info.OpacityMicromapArray             = forestDx12.m_ommArray.gpuAddress;\n"
         "      if(info.OpacityMicromapArray) wlg_host::linkedOmm.store(true);"),
    ),
}


def patch(root: Path):
    root = Path(root).resolve(strict=True)
    src = root / "src"
    if not src.is_dir() or src.is_symlink() or (root / ".git").exists():
        raise ValueError("Use the disposable NVIDIA source copy, outside a Git working tree")
    replacements = {}
    for name in SOURCES:
        path = src / name
        if path.exists() or path.is_symlink():
            raise ValueError("Already staged: " + name)
        replacements[path] = (HERE / name).read_bytes()
    for name, edits in EDITS.items():
        path = src / name
        if not path.resolve(strict=True).is_relative_to(src) or path.is_symlink():
            raise ValueError("Unexpected source path: " + name)
        body = path.read_text(encoding="utf-8")
        for old, new in edits:
            if body.count(old) != 1:
                raise ValueError(f"NVIDIA revision mismatch in {name}: {old[:64]}")
            body = body.replace(old, new)
        replacements[path] = body.encode("utf-8")
    # Replace even when the disposable tree uses hard links to the clean checkout.
    for path, data in replacements.items():
        temp = path.with_suffix(path.suffix + ".wlg-runtime-tmp")
        with temp.open("xb") as f:
            f.write(data)
        temp.replace(path)

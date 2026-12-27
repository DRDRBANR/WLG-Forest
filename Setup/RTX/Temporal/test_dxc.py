"""Compile complete staged forest shaders with UE's Mac DXC and local NVIDIA headers.

WLG_UE_SOURCE points to Engine, WLG_NVIDIA_SOURCE to the pinned sample, and
WLG_NVPRO_INCLUDE to a directory containing nvdx12/shaders/bindless.h.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "Integrated")]
import native
import temporal_patch


# The Mac engine ships libdxcompiler instead of a command-line executable.
# Compile in memory with DXC's standard include handler and verify nonempty DXIL.
_DRIVER = r"""
#include <dxcapi.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <vector>

int main(int argc, char** argv) {
    if(argc < 4) return 1;
    std::ifstream file(argv[1], std::ios::binary);
    if(!file) return 2;
    std::string source(std::istreambuf_iterator<char>(file), {});
    DxcBuffer input{source.data(), source.size(), DXC_CP_UTF8};
    IDxcUtils* utils = nullptr;
    IDxcIncludeHandler* includes = nullptr;
    IDxcCompiler3* compiler = nullptr;
    if(FAILED(DxcCreateInstance(CLSID_DxcUtils, IID_PPV_ARGS(&utils)))
        || FAILED(utils->CreateDefaultIncludeHandler(&includes))
        || FAILED(DxcCreateInstance(CLSID_DxcCompiler, IID_PPV_ARGS(&compiler)))) return 3;
    std::vector<std::wstring> values;
    for(int i = 2; i < argc; ++i) values.emplace_back(std::filesystem::path(argv[i]).wstring());
    std::vector<LPCWSTR> args;
    for(const auto& v : values) args.push_back(v.c_str());
    IDxcResult* result = nullptr;
    if(FAILED(compiler->Compile(&input, args.data(), uint32_t(args.size()), includes, IID_PPV_ARGS(&result)))) return 4;
    HRESULT status;
    IDxcBlobEncoding* errors = nullptr;
    result->GetErrorBuffer(&errors);
    if(errors) {
        std::cerr.write((const char*)errors->GetBufferPointer(), errors->GetBufferSize());
        errors->Release();
    }
    IDxcBlob* output = nullptr;
    const bool ok = SUCCEEDED(result->GetStatus(&status)) && SUCCEEDED(status)
        && SUCCEEDED(result->GetResult(&output)) && output && output->GetBufferSize();
    if(output) output->Release();
    result->Release();
    compiler->Release();
    includes->Release();
    utils->Release();
    return ok ? 0 : 5;
}
"""


class ForestShaderTest(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("clang++"), "requires Mac clang++")
    @unittest.skipUnless(all(os.environ.get(key) for key in
                             ("WLG_UE_SOURCE", "WLG_NVIDIA_SOURCE", "WLG_NVPRO_INCLUDE")),
                         "requires UE, the pinned NVIDIA sources and nvpro headers")
    def test_full_forest_shaders(self):
        base = Path(os.environ["WLG_UE_SOURCE"]).resolve(strict=True)
        engine = base.parent if base.name == "Source" else base
        lib = engine / "Binaries/ThirdParty/ShaderConductor/Mac"
        headers = engine / "Source/ThirdParty/ShaderConductor/ShaderConductor/External/DirectXShaderCompiler/include/dxc"
        source = Path(os.environ["WLG_NVIDIA_SOURCE"]).resolve(strict=True)
        includes = Path(os.environ["WLG_NVPRO_INCLUDE"]).resolve(strict=True)
        self.assertTrue((includes / "nvdx12/shaders/bindless.h").is_file())
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp).resolve() / "TemporalForest"
            plugin, vendor = project / "Plugins/WLGNativeForest", project / "External/NVIDIA"
            shutil.copytree(native.HERE / "Plugin", plugin)
            native.stage_sample(source, vendor)
            temporal_patch.apply(plugin, vendor)
            dxc = project / "macdxc"
            subprocess.run(["clang++", "-std=c++20", "-I", headers, "-L", lib, "-ldxcompiler",
                            "-Wl,-rpath," + str(lib), "-x", "c++", "-", "-o", dxc],
                           input=_DRIVER, text=True, check=True)
            flags = ["-HV", "2021", "-enable-16bit-types", "-I", "shaders", "-I", ".",
                     "-I", "libs/ommlod/include", "-I", "libs/ommlod/shaders", "-I", includes,
                     "-DFOREST_PTLAS_UPDATE_PATH=0"]
            compute = sorted((vendor / "shaders/forest").glob("*.comp.hlsl"))
            self.assertGreaterEqual(len(compute), 10)
            for path in compute:
                with self.subTest(shader=path.name):
                    subprocess.run([dxc, path.relative_to(vendor), "-T", "cs_6_6", "-E", "main",
                                    "-DFOREST_HAS_SM_6_10=1", *flags], cwd=vendor, check=True)
            for target, sm610 in (("lib_6_10", 1), ("lib_6_9", 0)):
                with self.subTest(raygen=target):
                    subprocess.run([dxc, "shaders/renderer/raytrace_beauty_gi.rgen.hlsl", "-T", target,
                                    "-disable-payload-qualifiers", f"-DFOREST_HAS_SM_6_10={sm610}", *flags],
                                   cwd=vendor, check=True)


if __name__ == "__main__":
    unittest.main()

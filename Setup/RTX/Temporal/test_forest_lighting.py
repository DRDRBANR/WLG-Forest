"""Portable lighting checks. Supply WLG_NVIDIA_SOURCE, WLG_GLM, and optionally WLG_UE_SOURCE."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "Integrated"), str(HERE.parent)]
import forest_lighting as lighting
import native
import temporal_patch
import wlg_biome


def compile_cpp(binary, code, *args):
    subprocess.run(["clang++", "-std=c++20", "-x", "c++", "-", "-o", binary, *args],
                   input=code, text=True, check=True)


# Exercise the real HLSL scalar/vector expressions against GLM, including the
# CPU upload snippet. C++ has no [unroll] and uses GLM's xyz() swizzle.
_CPU = r"""
#define GLM_FORCE_SWIZZLE
#include <glm/glm.hpp>
#include <algorithm>
#include <cassert>
#include <cmath>
#include "WLGForestLight.h"
namespace wlg_host { WLGForestLight lighting{}; }
using float3 = glm::vec3;
using float4 = glm::vec4;
using glm::vec4;
using std::max;
using std::abs;
template<class T> T saturate(T x) { return glm::clamp(x, 0.f, 1.f); }
float rsqrt(float x) { return 1.f / std::sqrt(x); }
#define lerp glm::mix
#define smoothstep glm::smoothstep
struct LightFields {
  // fields
} m_finfo;
static_assert(sizeof(LightFields) == sizeof(WLGForestLight));
#define FRAME_INFO m_finfo
void upload() {
  // upload
}
// shader
int main()
{
  using namespace wlg_host;
  float3 up(0,1,0), down(0,-1,0);
  auto shade = [&](float3 n, bool leaf, bool snow, float x = 0.f) {
    upload();
    return wlgForestLighting(float3(x,0,0), up, n, n, float3(.05f), .003f, leaf, snow);
  };
  lighting.moon[3] = 1.f;
  lighting.sky[3] = 1.f;
  assert(shade(up, false, false) == float3(0));
  lighting.sky[2] = .2f;
  lighting.moonColor[3] = 1.f;
  assert(shade(up, false, true).b > shade(up, true, false).b);
  assert(shade(up, true, false).b > shade(up, false, false).b);
  assert(shade(down, false, true).b > .05f);
  assert(shade(up, false, true).b > shade(down, false, true).b);
  lighting.sky[3] = .5f;
  assert(std::abs(shade(up, false, true).b - .084f) < 1e-5f);
  lighting.moon[3] = 2.f;
  assert(shade(down, false, true).r > .9f);
  assert(shade(up, true, false).r < .03f);
  lighting.moon[3] = 1.f;
  lighting.moonColor[3] = 0.f;
  lighting.moon[1] = -1.f;
  lighting.moonColor[2] = 1.f;
  assert(shade(up, false, false).b == 0.f);
  assert(shade(up, true, false).b > 0.f);
  assert(std::isfinite(shade(up, false, true).b)); // V exactly opposite L
  lighting.moon[1] = 1.f;
  const float cap = shade(up, false, true).b;
  assert(cap > .42f / 3.141593f && cap < 1.10f * .42f / 3.141593f);
  assert(std::abs(shade(up, false, true, .1f).b - cap) > 1e-5f);
  auto distant = [&](float x) {
    return wlgForestLighting(float3(x,0,0), up, up, up, float3(.05f), .20f, false, true);
  };
  assert(distant(.1f) == distant(1.7f));
  lighting.moonColor[2] = 0.f;
  lighting.lamp[7][3] = 4.f;
  lighting.lamp[7][0] = 10.f;
  lighting.lampColor[7][0] = 12.f;
  const float3 right(1,0,0);
  assert(shade(right, false, false, 6.f).r == 0.f);
  assert(shade(right, false, false, 6.01f).r < .00001f);
  assert(shade(right, false, false, 8.f).r > .02f);
  assert(shade(right, false, false, 9.f).r > shade(right, false, false, 8.f).r);
  assert(std::isfinite(shade(float3(0), false, false, 10.f).r));
  assert(shade(right, false, false, 9.f).b == 0.f);
  // A green spray under neutral diffuse sky. Strength should affect only
  // pigment chroma, not luminance, bark, caps or the color of a point lamp.
  lighting = {};
  lighting.moon[3] = lighting.moonColor[3] = 1.f;
  lighting.sky[0] = lighting.sky[1] = lighting.sky[2] = 1.f;
  auto pigment = [&](float neutral, bool leaf, bool snow) {
    lighting.lampColor[0][3] = neutral;
    upload();
    return wlgForestLighting(float3(0), up, up, up, float3(.04f, .22f, .06f), .003f, leaf, snow);
  };
  float3 green = pigment(0, true, false), muted = pigment(.45f, true, false);
  assert(green.g > muted.g && muted.g > muted.r && muted.r > green.r);
  float3 Y(.2126f,.7152f,.0722f);
  assert(std::abs(dot(green - muted, Y)) < 1e-6f);
  assert(pigment(0, false, false) == pigment(1, false, false));
  lighting.sky[3] = .7f;
  assert(pigment(0, false, true) == pigment(1, false, true));
  lighting.sky[0] = lighting.sky[1] = lighting.sky[2] = lighting.sky[3] = 0.f;
  lighting.lamp[0][1] = 1.f;
  lighting.lamp[0][3] = 4.f;
  lighting.lampColor[0][0] = 1.f;
  lighting.lampColor[0][1] = .4f;
  lighting.lampColor[0][2] = .12f;
  float3 warm = pigment(1, true, false);
  assert(warm.r > 0 && std::abs(warm.g/warm.r - .4f) < 1e-5f && std::abs(warm.b/warm.r - .12f) < 1e-5f);
}
"""

# Mac Unreal ships libdxcompiler, but not a dxc CLI executable. A tiny compute
# entry point tests the shader independently of the Windows-only DXR runtime.
_DXC = r"""
#include <dxcapi.h>
#include <iostream>
#include <iterator>
int main()
{
    std::string source(std::istreambuf_iterator<char>(std::cin), {});
    IDxcCompiler3* dxc = nullptr;
    if(FAILED(DxcCreateInstance(CLSID_DxcCompiler, IID_PPV_ARGS(&dxc)))) return 1;
    DxcBuffer input{source.c_str(), source.size(), DXC_CP_UTF8};
    LPCWSTR args[] = {L"-T", L"cs_6_6", L"-E", L"main", L"-HV", L"2021", L"-WX"};
    IDxcResult* result = nullptr;
    if(FAILED(dxc->Compile(&input, args, 7, nullptr, IID_PPV_ARGS(&result)))) return 2;
    HRESULT status;
    result->GetStatus(&status);
    IDxcBlobEncoding* errors = nullptr;
    result->GetErrorBuffer(&errors);
    if(errors) {
        std::cerr.write((const char*)errors->GetBufferPointer(), errors->GetBufferSize());
        errors->Release();
    }
    result->Release();
    dxc->Release();
    return FAILED(status) ? 3 : 0;
}
"""


class ForestLightingTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.shader = lighting.SHADER.read_text(encoding="utf-8")

    def test_isolated_primary_pass(self):
        self.assertIn("LIGHTING_FLAG_PRIMARY_ONLY_NO_SHADOWS", lighting._SHADE)
        self.assertIn("FRAME_INFO.wlgMoon.w > 0.5f", lighting._SHADE)
        for word in ("TraceRay", "shadowRay", "samplePathDimension", "timeMs", "DispatchRaysIndex"):
            self.assertNotIn(word, lighting._SHADE + self.shader)

    def test_snow_material_contract(self):
        # Only read the GLB metadata, not the vertex/index buffers.
        for key in wlg_biome.PLANTS:
            path = HERE.parents[2] / "Data/Boreal" / (key + ".glb")
            with path.open("rb") as stream:
                header = stream.read(20)
                if header.startswith(b"version https://"):
                    self.skipTest("requires Git LFS models")
                self.assertEqual(header[:4], b"glTF")
                materials = json.loads(stream.read(int.from_bytes(header[12:16], "little")))["materials"]
            root = ET.Element("Materials")
            for slot, mat in enumerate(materials):
                wlg_biome.material(root, slot, mat["name"], mat["pbrMetallicRoughness"])
            detected = []
            for exported in root:
                color = exported.find("Map[@Name='Color']")
                r, g, b = [float(color.get("Color" + k)) for k in "RGB"]
                if exported.get("TwoSided") == "0" and not color.get("File") and b > g > r:
                    detected.append(exported.get("Name"))
            self.assertEqual(detected, ["TaigaSnow"], key)

    @unittest.skipUnless(os.environ.get("WLG_GLM") and shutil.which("clang++"), "requires GLM and clang++")
    def test_response(self):
        shader = self.shader.replace("[unroll]", "").replace(".xyz", ".xyz()")
        program = (_CPU.replace("// shader", shader).replace("// fields", lighting._FIELDS)
                   .replace("// upload", lighting._UPLOAD))
        compile_cpp(self.tmp / "cpu", program, "-I", HERE, "-I", os.environ["WLG_GLM"])
        subprocess.run([self.tmp / "cpu"], check=True)

    def test_hlsl_compile(self):
        source = ("#define vec4 float4\nstruct LightFields {" + lighting._FIELDS + "\n};\n"
                  "StructuredBuffer<LightFields> f; RWStructuredBuffer<float3> dst;\n"
                  "#define FRAME_INFO f[idLight]\nstatic uint idLight;\n" + self.shader + """
[numthreads(8,1,1)] void main(uint3 id : SV_DispatchThreadID)
{
  idLight = id.x;
  dst[id.x] = wlgForestLighting(float3(id), normalize(float3(id)), float3(id.zxy),
               float3(id.yzx), float3(0.1,0.2,0.3), id.y*0.001f, id.z==1, id.z==2);
}
""")
        if shutil.which("dxc"):
            path = self.tmp / "test.hlsl"
            path.write_text(source)
            subprocess.run(["dxc", "-T", "cs_6_6", "-E", "main", "-HV", "2021", "-WX",
                            "-Fo", self.tmp / "light.dxil", path], check=True)
            return
        engine = Path(os.environ.get("WLG_UE_SOURCE", ""))
        lib = engine / "Binaries/ThirdParty/ShaderConductor/Mac"
        headers = engine / "Source/ThirdParty/ShaderConductor/ShaderConductor/External/DirectXShaderCompiler/include/dxc"
        if not (lib / "libdxcompiler.dylib").is_file() or not (headers / "dxcapi.h").is_file():
            self.skipTest("requires dxc or Unreal ShaderConductor for Mac")
        compile_cpp(self.tmp / "macdxc", _DXC, "-I", headers, "-L", lib, "-ldxcompiler", "-Wl,-rpath," + str(lib))
        subprocess.run([self.tmp / "macdxc"], input=source, text=True, check=True)

    @unittest.skipUnless(os.environ.get("WLG_NVIDIA_SOURCE"), "requires pinned NVIDIA source")
    def test_stage(self):
        project = self.tmp / "TemporalForest"
        plugin, vendor = project / "Plugins/WLGNativeForest", project / "External/NVIDIA"
        source = Path(os.environ["WLG_NVIDIA_SOURCE"]).resolve(strict=True)
        raygen = Path("shaders/renderer/raytrace_beauty_gi.rgen.hlsl")
        pristine = native.sha(source / raygen)
        shutil.copytree(native.HERE / "Plugin", plugin)
        native.stage_sample(source, vendor)
        temporal_patch.apply(plugin, vendor)
        ray = (vendor / raygen).read_text(encoding="utf-8")
        self.assertIn(lighting._SHADE, ray)
        self.assertIn(lighting._ATMOSPHERE, ray)
        self.assertLess(ray.index(lighting._SHADE), ray.index("    // OMM relative AO"))
        self.assertLess(ray.index("vec3 directLight = computeDirectLighting"), ray.index(lighting._ATMOSPHERE))
        self.assertLess(ray.index(lighting._ATMOSPHERE), ray.index("vec4  cloudResult = approxCloudOcclusion"))
        self.assertIn("vec4(wlgDistance > 0.0f ? result : vec3(0,0,0), wlgDistance)", ray)
        self.assertIn("wlg_host::lighting = view.lighting;", (vendor / "src/WLGRenderer.cpp").read_text())
        self.assertIn(lighting._TAG, (vendor / "src/forest/forest_dx12_init.cpp").read_text())
        cache = (vendor / "src/forest/forest_generator.hpp").read_text()
        self.assertIn("ar(material, type, averageTextureUvDensity)", cache)
        self.assertIn("ar(materials, materialTextures,", cache)
        sparse = (vendor / "shaders/forest/omm_sparse_data_utils.h").read_text()
        self.assertIn("hit.materialIndex += omm.baseMaterialIndex", sparse)
        for test in ("tests/shaders/headers_shared.comp.hlsl", "tests/dx12_backend_test.cpp"):
            self.assertIn("FrameInfo) == 800", (vendor / test).read_text())
        with self.assertRaises(ValueError):
            lighting.patch(plugin, vendor)
        with self.assertRaises(ValueError):
            lighting.patch(plugin, source)
        self.assertEqual(native.sha(source / raygen), pristine)
        if os.environ.get("WLG_GLM") and shutil.which("clang++"):
            compile_cpp(self.tmp / "layout", '#include "renderer/render_shaderio.h"\nint main(){}',
                        "-I", vendor / "shaders", "-I", os.environ["WLG_GLM"])
            self.check_snow_metadata(vendor)

    def check_snow_metadata(self, vendor):
        # Compile the actual staged CPU classifier in the restricted GLM mode
        # seen on Windows. The shader simulator uses a separate swizzle mode.
        forest = (vendor / "src/forest/forest_generator.hpp").read_text()
        material = forest[forest.index("enum MaterialType"):forest.index("struct ForestCreateInfo")]
        init = (vendor / "src/forest/forest_dx12_init.cpp").read_text()
        packing = init[init.index("static uint32_t packAverageTextureUvDensity"):
                       init.index("// ForestDx12::ForestInitContext owns")]
        gltf = (vendor / "shaders/nvpro/dh_scn_desc.h").read_text()
        # No serialization templates are instantiated by this test.
        gltf = gltf.replace("#include <cereal/cereal.hpp>", "")
        source = """
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <glm/gtc/packing.hpp>
#include "scene/scene_shaderio.h"
""" + gltf + "\nnamespace forestgen {\n" + material + "\n}\n" + packing + """
int main() {
    using namespace scene_shaderio;
    forestgen::Material sample{};
    sample.type = forestgen::eMaterialBark;
    sample.averageTextureUvDensity = 2.f;
    sample.material.pbrBaseColorFactor = glm::vec4(.69f, .77f, .84f, 1.f);
    auto flags = [&]() { return materialToPackedMetadata(sample) & MATERIAL_FLAGS_MASK; };
    assert(flags() == (MATERIAL_FLAG_BARK | MATERIAL_FLAG_WLG_SNOW));
    assert((materialToPackedMetadata(sample) >> MATERIAL_TEXTURE_UV_DENSITY_SHIFT) == glm::packHalf1x16(2.f));
    sample.type = forestgen::eMaterialNeedle;
    assert(flags() == MATERIAL_FLAG_NEEDLE);
    sample.type = forestgen::eMaterialBark;
    sample.material.pbrBaseColorTexture.index = 0;
    assert(flags() == MATERIAL_FLAG_BARK);
    sample.material.pbrBaseColorTexture.index = -1;
    sample.material.pbrBaseColorFactor = glm::vec4(.32f, .23f, .13f, 1.f);
    assert(flags() == MATERIAL_FLAG_BARK);
}
"""
        binary = self.tmp / "snow_metadata"
        compile_cpp(binary, source, "-DGLM_FORCE_XYZW_ONLY", "-I", vendor / "shaders", "-I", os.environ["WLG_GLM"])
        subprocess.run([binary], check=True)


if __name__ == "__main__":
    unittest.main()

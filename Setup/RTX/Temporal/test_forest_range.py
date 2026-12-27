"""Verify the range policy and scalar LOD selection independently of the Windows GPU."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "Integrated")]
import forest_range


class ForestRangeTest(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("WLG_NVIDIA_SOURCE"), "requires the pinned NVIDIA sources")
    def test_patch(self):
        import native
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp).resolve() / "TemporalForest"
            vendor, plugin = project / "External/NVIDIA", project / "Plugins/WLGNativeForest"
            plugin.mkdir(parents=True)
            source = Path(os.environ["WLG_NVIDIA_SOURCE"]).resolve(strict=True)
            native.stage_sample(source, vendor)
            forest_range.patch(plugin, vendor)
            cpp = (vendor / "src/WLGRenderer.cpp").read_text()
            self.assertLess(cpp.index("config->applyPostInitSections"), cpp.index("configureRange();"))
            self.assertLess(cpp.index("renderer.render(list);"), cpp.index("reportRange();"))
            shader = (vendor / "shaders/forest/forest_3_register_plants.comp.hlsl").read_text()
            self.assertIn(forest_range._LOD, shader)
            self.assertIn("GET_PARAMS().outOfFrustumDistanceMultiplier", shader)
            self.assertIn("if(GET_PARAMS().freezeLod != 0)", shader)
            with self.assertRaises(ValueError):
                forest_range.patch(plugin, vendor)
            with self.assertRaises(ValueError):
                forest_range.patch(plugin, source)

    @unittest.skipUnless(shutil.which("clang++"), "requires clang++")
    def test_boundaries_and_budget(self):
        code = (_SIM.replace("// Host", forest_range._SESSION)
                .replace("// Threshold", forest_range._GROUP_DISTANCE)
                .replace("// Group", forest_range._GROUP)
                .replace("// LOD", forest_range._LOD))
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "range"
            subprocess.run(["clang++", "-std=c++20", "-x", "c++", "-", "-o", binary],
                           input=code, text=True, check=True)
            subprocess.run([binary], check=True)

    def test_shader_logic(self):
        source = """
struct Info { uint wlgRangeFlags; };
StructuredBuffer<Info> params;
RWStructuredBuffer<uint> dst;
#define GET_PARAMS() params[0]
static const uint RENDER_PLANT_LOD_COUNT = 6;
[numthreads(32,1,1)] void main(uint3 id : SV_DispatchThreadID)
{
    uint plantIndex = id.x, selectedLod = 0, currentRenderLod = id.y;
    float distance = float(id.z), endDistance = 100.f;
    bool useGroup = true;
""" + forest_range._GROUP + forest_range._LOD + """
        ++selectedLod;
        endDistance *= 2.f;
    }
    dst[id.x] = useGroup ? 6u : selectedLod;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            if shutil.which("dxc"):
                shader = dest / "range.hlsl"
                shader.write_text(source)
                subprocess.run(["dxc", "-T", "cs_6_6", "-E", "main", "-HV", "2021", "-WX",
                                "-Fo", dest / "range.dxil", shader], check=True)
                return
            from test_forest_lighting import compile_cpp, _DXC
            base = Path(os.environ.get("WLG_UE_SOURCE", ""))
            engine = base.parent if base.name == "Source" else base
            lib = engine / "Binaries/ThirdParty/ShaderConductor/Mac"
            headers = engine / "Source/ThirdParty/ShaderConductor/ShaderConductor/External/DirectXShaderCompiler/include/dxc"
            if not (lib / "libdxcompiler.dylib").is_file() or not (headers / "dxcapi.h").is_file():
                self.skipTest("requires dxc or Unreal ShaderConductor for Mac")
            compile_cpp(dest / "dxc", _DXC, "-I", headers, "-L", lib, "-ldxcompiler", "-Wl,-rpath," + str(lib))
            subprocess.run([dest / "dxc"], input=source, text=True, check=True)


_SIM = r"""
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <cstdlib>
#include <string>
#include <vector>

struct Info { uint32_t wlgRangeFlags = 0; float outOfFrustumDistanceMultiplier = 8; };
struct Plant { uint32_t uniquePlantIndex = 0; };
struct Level { std::vector<int> elementIndices{0}; };
struct Species { std::array<Level, 6> lods; };
struct Forest {
    std::vector<Plant> plants;
    std::vector<Species> uniquePlants{Species{}};
    uint32_t estimatedMaxInstanceCount = 100000;
};
struct Stats {
    bool drop = false;
    bool instanceBudgetExceeded() const { return drop; }
    int getCurrentInstanceCount() const { return 8000; }
    float getItemOccupancy() const { return .08f; }
    float getLodBudgetThrottle() const { return 1.f; }
};
struct Session {
    struct { Info m_forestInstanceWriteInfo; Forest m_forest; Stats m_forestDx12; } renderer;
    std::string last;
    void log(const char* line) { last = line; }
    // Host
};

Info params;
#define GET_PARAMS() params
bool group(bool useGroup) {
    // Group
    return useGroup;
}
constexpr uint32_t RENDER_PLANT_LOD_COUNT = 6;
float groupThreshold(uint32_t groupIndex, uint32_t oldState) {
    struct { float startDistance = 100.f; } group;
    constexpr uint32_t GROUP_STATE_GEOMETRY = 1;
    // Threshold
    return wlgGroupStart;
}
uint32_t lod(float distance, uint32_t currentRenderLod, uint32_t plantIndex) {
    uint32_t selectedLod = 0;
    float endDistance = 100.f;
    // LOD
        ++selectedLod;
        endDistance *= 2.f;
    }
    return selectedLod;
}

int main() {
    struct Case { const char* value; const char* profile; uint32_t flags; bool invalid; };
    const Case cases[] = {
        {nullptr, "balanced", 1u, false},
        {"", "balanced", 1u, false},
        {"0", "legacy", 0u, false},
        {"1", "extended", 3u, false},
        {"2", "balanced", 1u, true},
        {"1x", "balanced", 1u, true},
    };
    for (const auto& test : cases) {
#ifdef _WIN32
        _putenv_s("WLG_FOREST_RANGE", test.value ? test.value : "");
#else
        if(test.value) setenv("WLG_FOREST_RANGE", test.value, 1);
        else unsetenv("WLG_FOREST_RANGE");
#endif
        const bool stable = (test.flags & 1u) != 0;
        const bool extended = (test.flags & 2u) != 0;
        Session session;
        auto& forest = session.renderer.m_forest;
        forest.plants.resize(6032);
        session.configureRange();
        params = session.renderer.m_forestInstanceWriteInfo;
        assert(params.wlgRangeFlags == test.flags);
        assert(group(true) == !extended && !group(false));
        assert(params.outOfFrustumDistanceMultiplier == (extended ? 3.f : 8.f));
        assert(session.last.find("WLG_RANGE stable=") == 0);
        assert(session.last.find(std::string(" profile=") + test.profile + " ") != std::string::npos);
        assert((session.last.find(" invalidSetting=1") != std::string::npos) == test.invalid);
        session.renderer.m_forestDx12.drop = true;
        session.reportRange();
        assert(session.last.find("budgetExceededFrames=1") != std::string::npos);
        int fine = 0;
        for(uint32_t i = 0; i < 128; ++i) {
            assert(lod(90, 1, i) == 0 && lod(110, 0, i) == 1);
            assert(lod(10000, 0, i) == 5 && lod(0, 5, i) == 0);
            if(lod(100, 7, i) == 0) ++fine;
            if(stable) {
                const float mid = 95.f + ((i * 2654435761u) >> 16u) * (10.f / 65535.f);
                assert(lod(mid + 1, 0, i) == 0 && lod(mid - 1, 1, i) == 1);
            } else {
                assert(lod(100.01f, 0, i) == 1 && lod(99.99f, 1, i) == 0);
            }
        }
        assert(stable ? fine > 50 && fine < 78 : fine == 128);
        forest.uniquePlants[0].lods.back().elementIndices.resize(3);
        session.renderer.m_forestInstanceWriteInfo.outOfFrustumDistanceMultiplier = 6.f;
        session.configureRange();
        params = session.renderer.m_forestInstanceWriteInfo;
        assert(group(true) && forest.estimatedMaxInstanceCount == 100000);
        assert(params.outOfFrustumDistanceMultiplier == (extended ? 3.f : 6.f));
        if(stable) {
            assert(groupThreshold(3, 0) > groupThreshold(3, 1));
            assert(groupThreshold(7, 0) != groupThreshold(3, 0));
        } else {
            assert(groupThreshold(3, 1) == 100.f);
        }
    }
}
"""

if __name__ == "__main__":
    unittest.main()

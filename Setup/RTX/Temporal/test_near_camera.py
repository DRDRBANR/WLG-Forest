"""Verify the staged near-plane edits and simulate NVIDIA's primary ray and UE depth."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import near_camera


class NearCameraTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name).resolve() / "TemporalForest"
        self.plugin = self.project / "Plugins/WLGNativeForest"
        self.vendor = self.project / "External/NVIDIA"
        self.ue = self.plugin / "Source/WLGNativeForest/Private/WLGNativeForest.cpp"
        self.dx = self.vendor / "src/WLGRenderer.cpp"
        stock = HERE.parent / "Integrated"
        self.ue.parent.mkdir(parents=True)
        self.dx.parent.mkdir(parents=True)
        (self.vendor / ".wlg-native-source").touch()
        shutil.copyfile(stock / "Plugin" / self.ue.relative_to(self.plugin), self.ue)
        shutil.copyfile(stock / "Runtime/WLGRenderer.cpp", self.dx)

    def test_patch_precedes_trace(self):
        near_camera.patch(self.plugin, self.vendor)
        ue, dx = self.ue.read_text(), self.dx.read_text()
        self.assertLess(ue.index("Frame.nearClipM ="), ue.index("Platform.Render(Frame)"))
        self.assertLess(dx.index("setCamera(camera"), dx.index("setClipPlanes("))
        self.assertLess(dx.index("setClipPlanes("), dx.index("renderer.render(list)"))
        with self.assertRaises(ValueError):
            near_camera.patch(self.plugin, self.vendor)

    def test_unknown_host_leaves_plugin_unchanged(self):
        pristine = self.ue.read_bytes()
        self.dx.write_text("changed renderer")
        with self.assertRaises(ValueError):
            near_camera.patch(self.plugin, self.vendor)
        self.assertEqual(self.ue.read_bytes(), pristine)

    @unittest.skipUnless(os.environ.get("WLG_GLM") and shutil.which("clang++"), "requires GLM and clang++")
    def test_branches_at_center_and_edges(self):
        binary = self.project / "near"
        program = _SIM.replace("// UE code", near_camera._UE).replace("// DXR code", near_camera._DXR)
        subprocess.run(["clang++", "-std=c++20", "-I", os.environ["WLG_GLM"], "-I", HERE,
                        "-x", "c++", "-", "-o", binary], input=program, text=True, check=True)
        subprocess.run([binary], check=True)


_SIM = r"""
#include <algorithm>
#include <cassert>
#include <glm/glm.hpp>
#include <glm/ext/matrix_clip_space.hpp>
#include <glm/gtc/packing.hpp>
#include "WLGTemporalLens.h"

struct Camera {
    glm::vec2 planes{.01f, 100000.f};
    int updates = 0;
    glm::vec2 getClipPlanes() const { return planes; }
    void setClipPlanes(glm::vec2 p) { planes = p; ++updates; }
} camera;
auto* g_cameraManip = &camera;
struct { double M[4][4]; } P;
struct { float nearClipM; } Frame;
bool Started = false, failed = false;
namespace FMath { bool IsFinite(float x) { return std::isfinite(x); } }
void require(bool ok, const char*) { assert(ok); }
#define Fail(...) failed = true
#define UE_LOG(...) ((void)0)
void setView() {
    // UE code
    const auto& view = Frame;
    // DXR code
}

int main() {
    setView();
    assert(failed && camera.updates == 0);
    failed = false;
    const WLGTemporalLens lens{.92f, 1.64f, -.00044f, .00072f};
    for (double cm : {10., 2., .1, 25.}) {
        int lastUpdates = camera.updates;
        for (double z22 : {0., -cm / (80000. - cm)}) {
            P.M[2][2] = z22;
            P.M[3][2] = (1. - z22) * cm;
            setView();
            assert(!failed && camera.updates == lastUpdates + 1);
            assert(std::abs(Frame.nearClipM * 100. - cm) < 1.e-5);
            auto proj = glm::perspectiveRH_ZO(1., 1., double(camera.planes.x), double(camera.planes.y));
            glm::mat4 inv = glm::inverse(WLGTemporal::RayProjection(proj, lens));
            for (float x : {-1.f, 0.f, 1.f}) for (float y : {-1.f, 0.f, 1.f}) {
                glm::vec4 h = inv * glm::vec4(x, y, 0, 1);
                assert((inv * glm::vec4(x, y, 1, 1)).w > 0);
                float tMin = glm::length(glm::vec3(h) / h.w);
                float scale = glm::length(glm::vec3((x + lens.shiftX) / lens.scaleX,
                                                    (y + lens.shiftY) / lens.scaleY, 1));
                // A branch just in front of the plane must not mask a valid tree behind it.
                assert(.99f * Frame.nearClipM * scale < tMin && tMin < 2.f * scale);
                for (float hit : {tMin, 2.f * scale}) {
                    float alpha = glm::unpackHalf1x16(glm::packHalf1x16(hit));
                    float deviceZ = float(z22) + float(P.M[3][2]) / (100.f * alpha / scale);
                    assert(deviceZ > 0 && deviceZ <= 1);
                }
            }
        }
    }
}
"""

if __name__ == "__main__":
    unittest.main()

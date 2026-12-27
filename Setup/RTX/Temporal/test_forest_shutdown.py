"""Exercise the actual staged shutdown code with a deterministic fake loader."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import forest_shutdown
import temporal_patch


class ForestShutdownTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        project = Path(tmp.name).resolve() / "TemporalForest"
        self.plugin = project / "Plugins/WLGNativeForest"
        self.vendor = project / "External/NVIDIA"
        source = HERE.parent / "Integrated"
        shutil.copytree(source / "Plugin", self.plugin)
        ue = self.plugin / "Source/WLGNativeForest/Private"
        self.view = ue / "WLGNativeForest.cpp"
        self.platform = ue / "WLGPlatform.cpp"
        self.renderer = self.vendor / "src/WLGRenderer.cpp"
        self.renderer.parent.mkdir(parents=True)
        (self.vendor / ".wlg-native-source").touch()
        shutil.copyfile(source / "Runtime/WLGRenderer.cpp", self.renderer)
        self.view.write_text(temporal_patch._play_in_editor(temporal_patch._plugin(self.view.read_text())))

    def test_teardown(self):
        forest_shutdown.patch(self.plugin, self.vendor)
        view = self.view.read_text()
        self.assertIn("Scanned.IsExplicitlyNull() && !Target.load()", view)
        self.assertLess(view.index("Shutdown();"), view.index("Scanned.Reset();"))
        self.assertLess(view.index("Scanned.Reset();"), view.index("WLG_SESSION_END"))
        steps = ["Target.store(nullptr)", "WLG_STOP stage=enqueue", "WLGTeardown", "WLG_STOP stage=render_thread",
                 "if (Probe && !Probe->IsReady())",
                 "SubmitAndBlockUntilGPUIdle()", "Probe.Reset()", "Platform.Stop()",
                 "FlushRenderingCommands()", "WLG_STOP stage=done"]
        pos = view.index("void Shutdown()")
        for item in steps:
            pos = view.index(item, pos) + len(item)
        renderer = self.renderer.read_text()
        self.assertIn("checkStartup();\n      renderer.runInitStage(Stage(i));\n      checkStartup();", renderer)
        self.assertIn("checkStartup();\n    auto owner = std::make_unique<Session>();", renderer)
        with self.assertRaises(ValueError):
            forest_shutdown.patch(self.plugin, self.vendor)

    def test_no_partial_edits_on_changed_source(self):
        before = self.view.read_bytes(), self.platform.read_bytes()
        self.renderer.write_text(self.renderer.read_text().replace("delete old;", "delete previous;"))
        with self.assertRaises(ValueError):
            forest_shutdown.patch(self.plugin, self.vendor)
        self.assertEqual(before, (self.view.read_bytes(), self.platform.read_bytes()))
        (self.vendor / ".git").mkdir()
        with self.assertRaisesRegex(ValueError, "staged TemporalForest"):
            forest_shutdown.patch(self.plugin, self.vendor)

    @unittest.skipUnless(shutil.which("clang++"), "requires clang++")
    def test_worker_lifetime(self):
        forest_shutdown.patch(self.plugin, self.vendor)
        cpp = self.renderer.read_text()
        platform = self.platform.read_text()
        exported = cpp[cpp.index('extern "C" __declspec(dllexport) void WLGCancelStart()'):
                       cpp.index('extern "C" __declspec(dllexport) int WLGRender(')]
        stop = platform[platform.index("void FWLGPlatform::Stop()"):]
        code = (_HARNESS.replace("// FLAG", forest_shutdown._CANCEL)
                .replace("// EXPORTS", exported.replace("__declspec(dllexport)", ""))
                .replace("// STOP", stop))
        binary = self.plugin.parent / "cancel"
        subprocess.run(["clang++", "-std=c++20", "-pthread", "-x", "c++", "-", "-o", binary],
                       text=True, input=code, check=True)
        subprocess.run([binary], check=True, timeout=10)


_HARNESS = r"""
#include <atomic>
#include <cassert>
#include <chrono>
#include <future>
#include <stdexcept>
#include <thread>
#define UE_LOG(...) ((void)0)
#define TEXT(S) S
#define check(...) ((void)0)
using namespace std::chrono_literals;
// FLAG
int* active = nullptr;
// EXPORTS

std::atomic<bool> workerDone{false};
int unloaded = 0;
struct FPlatformProcess {
    static auto GetDllExport(void*, const char*) { return &WLGCancelStart; }
    static void FreeDllHandle(void*) {
        assert(workerDone && !active && !wlgCancelRequested);
        ++unloaded;
    }
};
template<class T> struct TFuture {
    std::future<T> future;
    bool IsValid() { return future.valid(); }
    bool IsReady() { return future.wait_for(0s) == std::future_status::ready; }
    void Wait() { future.wait(); }
};
struct FWLGPlatform {
    TFuture<bool> Bootstrap;
    bool Started = true;
    void* Library = this;
    void* RenderFn = nullptr;
    void (*StopFn)() = &WLGStop;
    void Stop();
};
// STOP
int main() {
    // Close before WLGStart, during a stage, then after a successful second PIE.
    for (int which = 0; which < 3; ++which) {
        FWLGPlatform p;
        std::promise<void> fence;
        workerDone = false;
        int stages = 0;
        p.Bootstrap.future = std::async(std::launch::async, [&] {
            try {
                if (which == 0) {
                    fence.set_value();
                    while (!wlgCancelRequested) std::this_thread::yield();
                }
                checkStartup();
                for (int i = 0; i < 4; ++i) {
                    checkStartup();
                    ++stages;
                    if (which == 1 && i == 0) {
                        fence.set_value();
                        while (!wlgCancelRequested) std::this_thread::yield();
                    }
                    checkStartup();
                }
                active = new int(1);
                workerDone = true;
                return true;
            } catch (const std::runtime_error&) {
                workerDone = true;
                return false;
            }
        });
        if (which == 2) p.Bootstrap.Wait();
        else fence.get_future().wait();
        p.Stop();
        p.Stop();
        assert(stages == (which == 2 ? 4 : which));
        assert(unloaded == which + 1);
    }
}
"""

if __name__ == "__main__":
    unittest.main()

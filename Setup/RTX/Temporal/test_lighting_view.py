"""Exercise the actual PIE light selector with mutable worlds, without starting an editor."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


HERE = Path(__file__).resolve().parent

# Substitute only the small subset of UE used by the game-thread header.
# Expired weak pointers deliberately differ from slots that were never filled.
STUBS = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>
using int32 = int;
using uint32 = unsigned;
#define TEXT(S) S
std::vector<std::string> reports;
#define UE_LOG(Category, Level, ...) do { char line[512]; std::snprintf(line, sizeof(line), __VA_ARGS__); reports.emplace_back(line); } while (0)
struct FPlatformTime { static inline double now = 0; static double Seconds() { return now; } };
struct FCriticalSection {};
struct FScopeLock { explicit FScopeLock(FCriticalSection*) {} };
uint32 HashCombineFast(uint32 a, uint32 b) { return 31*a + b; }
template<class T> struct TAutoConsoleVariable {
    T value;
    TAutoConsoleVariable(const char*, T v, const char*): value(v) {}
    T GetValueOnGameThread() { return value; }
};
template<class T> struct TWeakObjectPtr {
    T* ptr;
    TWeakObjectPtr(T* p = nullptr) : ptr(p) {}
    T* Get() const { return ptr && ptr->alive ? ptr : nullptr; }
    bool IsValid() const { return Get() != nullptr; }
    bool IsExplicitlyNull() const { return !ptr; }
    void Reset() { ptr = nullptr; }
};
template<int> struct TInlineAllocator {};
template<class T, class Alloc = void> struct TArray : std::vector<T> {
    void Add(T v) { this->push_back(v); }
    int Num() const { return int(this->size()); }
    void Reset() { this->clear(); }
    void Sort(auto cmp) { std::sort(this->begin(), this->end(), cmp); }
    bool ContainsByPredicate(auto fn) const { return std::any_of(this->begin(), this->end(), fn); }
};
namespace FMath {
    auto Max(auto a, auto b) { return std::max(a,b); }
    auto Min(auto a, auto b) { return std::min(a,b); }
    auto Clamp(auto x, auto a, auto b) { return std::clamp(x,a,b); }
    float SmoothStep(float a, float b, float x) { return std::clamp((x-a)/(b-a),0.f,1.f); }
}
struct FVector {
    double X=0,Y=0,Z=0;
    FVector operator-() const { return {-X,-Y,-Z}; }
    FVector operator*(double f) const { return {X*f,Y*f,Z*f}; }
    static double Distance(FVector a,FVector b) { return std::hypot(a.X-b.X,a.Y-b.Y,a.Z-b.Z); }
};
struct FLinearColor {
    float R=1,G=1,B=1;
    FLinearColor operator*(FLinearColor b) const { return {R*b.R,G*b.G,B*b.B}; }
};
struct USceneComponent;
template<class T> using TInlineComponentArray = std::vector<T>;
struct AActor {
    bool hidden = false;
    TInlineComponentArray<USceneComponent*> components;
    bool IsHidden() const { return hidden; }
    void GetComponents(auto& dst) { dst = components; }
};
struct UWorld { bool alive = true; int scans=0; AActor actor; };
template<class T> struct TActorIterator {
    T* actor;
    explicit TActorIterator(UWorld* w) : actor(&w->actor) { ++w->scans; }
    explicit operator bool() const { return actor; }
    T* operator->() const { return actor; }
    void operator++() { actor = nullptr; }
};
struct USceneComponent {
    static inline uint32 nextId = 1;
    uint32 id = nextId++;
    UWorld* world = nullptr;
    bool visible = true, alive = true, registered = true;
    float Intensity = 1.f;
    virtual ~USceneComponent() = default;
    UWorld* GetWorld() const { return world; }
    bool IsVisible() const { return visible; }
    bool IsRegistered() const { return registered; }
    AActor* GetOwner() const { return &world->actor; }
    uint32 GetUniqueID() const { return id; }
    FLinearColor GetLightColor() const { return {}; }
    template<class T> bool IsA() const { return dynamic_cast<const T*>(this); }
};
template<class T> T* Cast(USceneComponent* c) { return dynamic_cast<T*>(c); }
struct UDirectionalLightComponent : USceneComponent { FVector GetForwardVector() { return {1,0,0}; } };
struct USkyLightComponent : USceneComponent {};
enum class ELightUnits { Candelas };
struct ULocalLightComponent : USceneComponent {
    static float GetUnitsConversionFactor(ELightUnits, ELightUnits) { return 1; }
};
struct UPointLightComponent : ULocalLightComponent {
    FVector GetComponentLocation() { return {}; }
    ELightUnits IntensityUnits = ELightUnits::Candelas;
    float AttenuationRadius = 450;
};
struct USpotLightComponent : UPointLightComponent {};
struct UExponentialHeightFogComponent : USceneComponent {
    bool bEnableVolumetricFog = false;
    float VolumetricFogDistance = 400, VolumetricFogScatteringDistribution = .125f, VolumetricFogExtinctionScale = 1;
    void SetVolumetricFog(bool b) { bEnableVolumetricFog = b; }
    void SetVolumetricFogDistance(float d) { VolumetricFogDistance = d; }
    void SetVolumetricFogScatteringDistribution(float d) { VolumetricFogScatteringDistribution = d; }
    void SetVolumetricFogExtinctionScale(float d) { VolumetricFogExtinctionScale = d; }
};
"""

SCENARIO = r"""
int main() {
    UWorld play, other;
    UDirectionalLightComponent sun, alternate, foreign;
    USkyLightComponent sky;
    UPointLightComponent lamp;
    UExponentialHeightFogComponent fog;
    auto& components = play.actor.components;
    components = {&sun, &alternate, &sky, &lamp, &fog};
    for (auto* c : components) c->world = &play;
    foreign.world = &other;
    components.insert(components.begin(), &foreign);
    foreign.Intensity = 100;
    alternate.Intensity = 3;
    FWLGWorldLighting view;
    auto frame = [&] { view.Capture(&play, {}, 0); view.UpdateFog(true); return view.Read(); };
    auto light = frame();
    assert(light.moonColor[0] == 1 && light.sky[0] > 0 && light.lamp[0][3] > 0);
    assert(light.lampColor[0][3] == 0 && light.lampColor[0][1] > 0);
    CWLGNeedleSaturation.value = .55f;
    auto tuned = frame();
    assert(std::abs(tuned.lampColor[0][3] - .45f) < .00001f);
    assert(tuned.lampColor[0][1] == light.lampColor[0][1]);
    assert(CWLGMist.value == 0 && !fog.bEnableVolumetricFog);
    std::reverse(components.begin(), components.end());
    for (int i=0; i<120; ++i) assert(frame().moonColor[0] == 1);
    assert(play.scans == 3 && reports.size() == 1);
    sun.visible = false;
    assert(frame().moonColor[0] == 3);
    alternate.registered = false;
    assert(frame().moonColor[0] == 0);
    sun.visible = true;
    for (int i=0; i<6; ++i) light = frame();
    assert(light.moonColor[0] == 1);
    sun.alive = false;
    components.erase(std::find(components.begin(), components.end(), &sun));
    alternate.registered = true;
    assert(frame().moonColor[0] == 3);
    lamp.world = &other;
    assert(frame().lamp[0][3] == 0);
    CWLGNeedleSaturation.value = -1;
    assert(frame().lampColor[0][3] == 1);
    CWLGNeedleSaturation.value = 2;
    assert(frame().lampColor[0][3] == 0);
    assert(reports.size() == 1);
    FPlatformTime::now += 1.1;
    CWLGMode.value = 2;
    assert(frame().moon[3] == 2);
    assert(reports.size() == 2 && reports.back().find("mode=2") != std::string::npos);
    CWLGMist.value = 1;
    frame();
    assert(fog.bEnableVolumetricFog && fog.VolumetricFogDistance == 3800);
    view.Capture(&other, {}, 0);
    assert(view.Read().moonColor[0] == 0 && view.Read().sky[0] == 0);
    assert(!fog.bEnableVolumetricFog && fog.VolumetricFogDistance == 400);
    assert(fog.VolumetricFogScatteringDistribution == .125f && fog.VolumetricFogExtinctionScale == 1);
    for (int i=0; i<120; ++i) view.Capture(&other, {}, 0);
    assert(other.scans == 3);
    fog.bEnableVolumetricFog = true; // authored map setting, not ours to undo
    frame();
    view.Reset();
    assert(fog.bEnableVolumetricFog && fog.VolumetricFogDistance == 400);
    assert(view.Read().moon[3] == 0);
    play.actor.hidden = true;
    assert(frame().moonColor[0] == 0);
}
"""


class LightingViewTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "requires clang++")
    def test_selection_recovery_and_pie_reset(self):
        body = (HERE / "WLGLightingView.h").read_text(encoding="utf-8")
        body = "\n".join(line for line in body.splitlines() if not line.startswith("#"))
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "light_view"
            source = STUBS + '\n#include "WLGForestLight.h"\n' + body + SCENARIO
            subprocess.run(["clang++", "-std=c++20", "-x", "c++", "-", "-I", HERE, "-o", binary],
                           input=source, text=True, check=True)
            subprocess.run([binary], check=True)


if __name__ == "__main__":
    unittest.main()

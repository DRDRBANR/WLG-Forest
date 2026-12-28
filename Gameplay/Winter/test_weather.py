"""Weather smoke checks. WLG_UE_SOURCE and WLG_UE_SYNTAX_RSP enable the UE syntax pass."""
import os
from pathlib import Path
import shutil
import subprocess
import runpy
import unittest

HERE = Path(__file__).resolve().parent
HEADER = (HERE / "WLGWeather.h").read_text(encoding="utf-8")


class WeatherTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires clang++ or MSVC")
    def test_whiteout_and_wrap(self):
        # Compile the actual interpolation and reset paths against a small
        # stand-in. Read the one-metre contrast from the resulting fog state.
        state = HEADER[HEADER.index("    struct FFogState"):HEADER.index("    struct FGrain")]
        wrap = HEADER[HEADER.index("    static double Wrap"):HEADER.index("\npublic:")]
        code = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <iostream>
struct FLinearColor {
    float r, g, b, a;
    FLinearColor operator+(FLinearColor x) const { return {r+x.r,g+x.g,b+x.b,a+x.a}; }
    FLinearColor operator-(FLinearColor x) const { return {r-x.r,g-x.g,b-x.b,a-x.a}; }
    FLinearColor operator*(float x) const { return {r*x,g*x,b*x,a*x}; }
    bool operator==(const FLinearColor&) const = default;
};
namespace FMath {
    float Clamp(float x, float a, float b) { return std::clamp(x,a,b); }
    float Lerp(float a, float b, float s) { return a*(1-s)+b*s; }
    float SmoothStep(float a, float b, float t) {
        float s = Clamp((t-a)/(b-a), 0.f, 1.f);
        return s*s*(3.f-2.f*s);
    }
    double FloorToDouble(double x) { return std::floor(x); }
    float Abs(float x) { return std::abs(x); }
}
struct FHaze {
    float FogDensity=.069f, FogHeightFalloff=.122f, StartDistance=560.f, EndDistance=130000.f;
    float FogCutoffDistance=100000.f, FogMaxOpacity=.87f;
    FLinearColor FogInscatteringLuminance{.101f,.158f,.264f,1}, DirectionalInscatteringLuminance{.084f,.082f,.14f,1};
    bool operator==(const FHaze&) const = default;
    bool IsVisible() { return true; }
    bool IsRegistered() { return true; }
    void SetFogDensity(float x) { FogDensity=x; }
    void SetFogHeightFalloff(float x) { FogHeightFalloff=x; }
    void SetStartDistance(float x) { StartDistance=x; }
    void SetEndDistance(float x) { EndDistance=x; }
    void SetFogCutoffDistance(float x) { FogCutoffDistance=x; }
    void SetFogMaxOpacity(float x) { FogMaxOpacity=x; }
    void SetFogInscatteringColor(FLinearColor c) { FogInscatteringLuminance=c; }
    void SetDirectionalInscatteringColor(FLinearColor c) { DirectionalInscatteringLuminance=c; }
};
struct AExponentialHeightFog {
    FHaze haze;
    bool hidden = false;
    bool IsHidden() const { return hidden; }
    FHaze* GetComponent() { return &haze; }
};
struct UWorld { AExponentialHeightFog actor; };
template<class T> struct TActorIterator {
    T* p;
    explicit TActorIterator(UWorld* world): p(&world->actor) {}
    T* operator->() { return p; }
    explicit operator bool() const { return p; }
    void operator++() { p=nullptr; }
};
struct WeakFog {
    FHaze* p = nullptr;
    FHaze* Get() { return p; }
    void Reset() { p = nullptr; }
    void operator=(FHaze* other) { p=other; }
};
#define UE_LOG(...) ((void)0)
struct Weather {
    WeakFog Haze;
    float FogRetry=0, AppliedStorm=-1;
    // STATE
    // WRAP
};
int main() {
    Weather weather;
    UWorld world;
    auto& f = world.actor.haze;
    const FHaze original = f;
    weather.UpdateFog(&world, .1f, 0.f);
    assert(f == original);
    world.actor.hidden = true;
    weather.UpdateFog(&world, .1f, .8f);
    assert(f == original);
    world.actor.hidden = false;
    weather.UpdateFog(&world, 1.f, .01f);
    float prev = original.FogDensity;
    for (int i=1; i<=100; ++i) {
        weather.UpdateFog(&world,.1f,i/100.f);
        assert(f.FogDensity >= prev && f.StartDistance >= 0.f);
        assert(f.FogMaxOpacity <= 1.f && f.FogMaxOpacity >= original.FogMaxOpacity);
        prev = f.FogDensity;
    }
    assert(!f.FogHeightFalloff && !f.StartDistance && !f.EndDistance && !f.FogCutoffDistance);
    assert(f.FogMaxOpacity == 1.f && f.FogInscatteringLuminance.b > f.FogInscatteringLuminance.r);
    // SceneCore.cpp scales density by 1/1000. At zero height falloff,
    // CalculateLineIntegralShared uses its Taylor limit log(2).
    auto T = [&](double cm) { return std::exp2(-std::log(2.) * f.FogDensity * cm / 1000.); };
    assert(T(50) > .13 && T(50) < .16);
    assert(T(98) > .02 && T(100) < .02 && T(150) < .003 && T(200) < .0004);
    std::cout << "T(0.5/1/1.5/2m) " << T(50) << " " << T(100) << " " << T(150) << " " << T(200) << std::endl;
    // The full range of gusts on the way to the door keeps the same
    // dense curtain behind the foreground hands and radio.
    for (float s : {.650f, .672f, .694f}) {
        weather.UpdateFog(&world, .1f, s);
        assert(f.StartDistance > 160.f && f.StartDistance < 200.f);
        assert(f.FogDensity > 9.f && f.FogMaxOpacity > .99f);
    }
    weather.UpdateFog(&world, .1f, .35f);
    weather.UpdateFog(&world, .1f, 0.f);
    assert(f == original);
    f.StartDistance = 11.f;
    weather.UpdateFog(&world, .1f, 1.f);
    weather.RestoreFog();
    assert(f.StartDistance == 11.f);
    for (double r : {112., 440., 1350.}) {
        for (double x : {-62341., -r, 0., r, 46030.}) {
            double y = Weather::Wrap(x,r);
            assert(y >= -r && y < r);
            assert(Weather::Wrap(x + 2*r,r) == y);
        }
    }
}
"""
        run_cpp = runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"]
        run_cpp(code.replace("// STATE", state).replace("// WRAP", wrap))

    @unittest.skipUnless(shutil.which("clang++") and os.environ.get("WLG_UE_SOURCE") and
                         os.environ.get("WLG_UE_SYNTAX_RSP"), "requires Unreal headers and compiler arguments")
    def test_unreal_syntax(self):
        base = Path(os.environ["WLG_UE_SOURCE"])
        rsp = Path(os.environ["WLG_UE_SYNTAX_RSP"]).resolve(strict=True)
        # Override UE's -Wno-c++11-narrowing to catch MSVC C2397 on the Mac.
        subprocess.run(["clang++", "-fsyntax-only", "@" + str(rsp), "-Werror=c++11-narrowing",
                        "-I", HERE, "-x", "c++", "-"],
                       input='#include "WLGWeather.h"\n', text=True, check=True,
                       cwd=base / "Source" if (base / "Source").is_dir() else base)


if __name__ == "__main__":
    unittest.main()

"""Render cues in memory without an audio device. Optionally type-check with UE headers."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
HEADER = (HERE / "WLGFoley.h").read_text(encoding="utf-8")


class FoleyTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "requires clang++")
    def test_waveforms_and_stop(self):
        # Only the UE types are stubbed. Capture what would reach SpawnSound2D.
        code = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>
using int16 = std::int16_t;
using int32 = std::int32_t;
using uint8 = std::uint8_t;
struct UWorld { bool bIsTearingDown=false, bAllowAudioPlayback=true; };
namespace FMath {
    bool IsFinite(float x) { return std::isfinite(x); }
    int RoundToInt32(float x) { return int(std::round(x)); }
    float Clamp(float x, float a, float b) { return std::clamp(x,a,b); }
}
template<class T> struct TArray : std::vector<T> {
    void SetNumUninitialized(int n) { this->resize(n); }
    T* GetData() { return this->data(); }
};
template<class T> struct TWeakObjectPtr {
    T* P = nullptr;
    void operator=(T* p) { P=p; }
    bool IsValid() const { return P && P->Valid; }
    T* Get() { return IsValid() ? P : nullptr; }
    void Reset() { P=nullptr; }
};
int GetTransientPackageAsObject() { return 0; }
constexpr int NAME_None=0, RF_Transient=1;
template<class T> T* NewObject(int,int,int) { static T t; t=T{}; return &t; }
struct USoundWaveProcedural {
    int NumChannels=0;
    bool bLooping=true;
    float Duration=0;
    std::vector<int16> Samples;
    void SetSampleRate(int r) { assert(r==24000); }
    void QueueAudio(const uint8* b,int bytes) {
        Samples.resize(bytes/2);
        std::memcpy(Samples.data(), b, bytes);
    }
};
struct UAudioComponent {
    bool Valid=true;
    int Stops=0;
    float Delay=0;
    std::vector<int16> Samples;
    void Stop() { assert(Valid); Stops++; }
    void StopDelayed(float d) { Delay=d; }
    double Rms(int a=0, int b=0) const {
        if (!b) b=int(Samples.size());
        double sum=0;
        for (int i=a;i<b;i++) sum += double(Samples.at(i))*Samples[i];
        return std::sqrt(sum/(b-a));
    }
};
UAudioComponent sounds[16];
int count=0;
namespace UGameplayStatics {
    UAudioComponent* SpawnSound2D(UWorld*, USoundWaveProcedural* w, float,float,float,
                                  void*, bool persist, bool destroy) {
        assert(!persist && destroy && !w->bLooping && w->NumChannels==1);
        assert(w->Samples.size()==std::round(w->Duration*24000));
        auto& c=sounds[count++];
        c.Samples=w->Samples;
        assert(c.Samples.front()==0 && c.Samples.back()==0);
        for (int s:c.Samples) assert(std::abs(s)<12500);
        return &c;
    }
}
// FOLEY
int main() {
    UWorld w;
    FWLGFoley f;
    f.Glass(nullptr);
    w.bIsTearingDown=true; f.Radio(&w);
    w.bIsTearingDown=false; w.bAllowAudioPlayback=false; f.Crack(&w);
    w.bAllowAudioPlayback=true;
    for (float t : {NAN, INFINITY, -1.f, 0.f}) f.Murmur(&w,t,0);
    assert(count==0);
    f.Murmur(&w,2.f,0); f.Glass(&w); f.Crack(&w); f.Portal(&w); f.Radio(&w);
    assert(count==5);
    for (int i=0;i<5;i++) {
        const auto& c=sounds[i];
        assert(c.Delay >= c.Samples.size()/24000. && c.Delay <= c.Samples.size()/24000.+.1);
        assert(c.Rms()>100 && c.Rms()<3200);
    }
    const auto& g=sounds[1];
    assert(g.Rms(360,1200)>500 && g.Rms(6000,6840)>500 && g.Rms(4250,5700)<75);
    assert(sounds[0].Rms()>1200 && sounds[0].Samples.size()==48000);
    f.Murmur(&w,2.f,1);
    assert(sounds[0].Stops==1 && sounds[1].Stops==0 && sounds[0].Samples!=sounds[5].Samples);
    sounds[4].Valid=false; // UE already released the radio.
    f.Tick(.9f);
    assert(sounds[1].Stops==1 && sounds[2].Stops==1 && !sounds[3].Stops && !sounds[5].Stops);
    f.Reset(); f.Reset();
    for (int i=0;i<6;i++) assert(sounds[i].Stops==(i==4 ? 0 : 1));
    f.Murmur(&w,100.f,2);
    assert(sounds[6].Samples.size()==8*24000);
    f.Tick(9.f);
    assert(sounds[6].Stops==1);
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "foley"
            source = code.replace("// FOLEY", HEADER[HEADER.index("#include <algorithm>"):])
            subprocess.run(["clang++", "-std=c++20", "-x", "c++", "-", "-o", target],
                           input=source, text=True, check=True)
            subprocess.run([target], check=True)

    @unittest.skipUnless(shutil.which("clang++") and os.environ.get("WLG_UE_SOURCE") and
                         os.environ.get("WLG_UE_SYNTAX_RSP"), "requires Unreal headers and compiler arguments")
    def test_unreal_syntax(self):
        base = Path(os.environ["WLG_UE_SOURCE"])
        rsp = Path(os.environ["WLG_UE_SYNTAX_RSP"]).resolve(strict=True)
        subprocess.run(["clang++", "-fsyntax-only", "@" + str(rsp), "-Werror=c++11-narrowing",
                        "-Werror=deprecated-declarations", "-I", HERE, "-x", "c++", "-"],
                       input='#include "WLGFoley.h"\n', text=True, check=True,
                       cwd=base / "Source" if (base / "Source").is_dir() else base)


if __name__ == "__main__":
    unittest.main()

"""Render cues in memory without an audio device. Optionally type-check with UE headers."""
import os
from pathlib import Path
import shutil
import subprocess
import runpy
import unittest

HERE = Path(__file__).resolve().parent
HEADER = (HERE / "WLGFoley.h").read_text(encoding="utf-8")


class FoleyTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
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
    float Delay=0, Fade=0, Gain=0;
    void FadeOut(float d,float v) { assert(v==0); Fade=d; }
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
UAudioComponent sounds[23];
namespace WLGSoundMix {
    enum EBus { Effects, Voice };
    void Track(UAudioComponent* c,EBus,float gain) { assert(c->Gain==gain); }
}
int count=0;
namespace UGameplayStatics {
    UAudioComponent* SpawnSound2D(UWorld*, USoundWaveProcedural* w, float gain,float,float,
                                  void*, bool persist, bool destroy) {
        assert(!persist && destroy && !w->bLooping && w->NumChannels==1);
        assert(w->Samples.size()==std::round(w->Duration*24000));
        auto& c=sounds[count++];
        c.Gain=gain;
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
    f.Question(&w);
    const auto& q = sounds[7];
    assert(q.Samples.size()==35760 && q.Rms()>900 && q.Rms()<3200);
    assert(q.Samples.front()==0 && q.Samples.back()==0);
    assert(q.Rms(28600,30500)>q.Rms(20800,21900)*2);
    f.Tick(2.f);
    assert(q.Stops==1);
    f.Chime(&w);
    const auto& bell = sounds[8];
    assert(bell.Samples.size()==42480 && bell.Rms()>250 && bell.Rms()<2600);
    assert(bell.Rms(600,1800)>bell.Rms(35000,41000)*3);
    f.Tick(2.2f);
    assert(bell.Stops==1);
    // A catch can interrupt an earlier reply. Never leave two bells playing.
    f.Chime(&w);
    f.Tick(.35f);
    f.Chime(&w);
    assert(sounds[9].Stops==1 && sounds[10].Stops==0);
    f.Reset();
    assert(sounds[10].Stops==1);
    f.Wind(&w,0);
    f.Boot(&w,1);
    f.Wind(&w,1,.30f);
    f.FadeWind();
    assert(sounds[11].Gain==1.f && sounds[13].Gain==.30f && sounds[13].Fade==.94f && !sounds[12].Fade);
    assert(sounds[11].Samples!=sounds[13].Samples);
    assert(sounds[11].Stops==1 && sounds[12].Stops==0);
    for (int i=11; i<14; ++i) assert(sounds[i].Rms()>30 && sounds[i].Rms()<3000);
    f.Tick(8.f);
    assert(sounds[12].Stops==1 && sounds[13].Stops==1);
    // Repeated taps cannot stop the independent strain or fracture tails.
    f.FrozenTap(&w,0);
    f.IceStrain(&w);
    f.FrozenTap(&w,1);
    f.IceBreak(&w);
    assert(count==18 && sounds[14].Stops==1 && !sounds[15].Stops && !sounds[16].Stops);
    const auto& tap=sounds[16];
    const auto& strain=sounds[15];
    const auto& split=sounds[17];
    assert(tap.Samples.size()==3360 && tap.Samples!=sounds[14].Samples);
    assert(tap.Rms(0,480)>500 && tap.Rms(2400,3360)<50);
    assert(strain.Samples.size()==12000 && strain.Rms(9600,12000)>3*strain.Rms(0,2400));
    assert(split.Samples.size()==21120 && split.Rms(0,960)>900);
    // The switch clicks at 120 ms, with a much quieter scatter afterwards.
    assert(split.Rms(2880,3360)>2*split.Rms(2400,2880));
    assert(split.Rms(2880,3360)>tap.Rms(0,480) && split.Rms(12000,21120)<250);
    for (int i=14;i<18;i++) for (int s:sounds[i].Samples) assert(std::abs(s)<8500);
    f.Tick(.6f);
    assert(tap.Stops==1 && !strain.Stops && !split.Stops);
    f.Reset();
    assert(strain.Stops==1 && split.Stops==1);
    f.Crack(&w);
    f.Quench(&w);
    assert(count==20 && !sounds[18].Stops);
    const auto& hiss=sounds[19];
    assert(hiss.Samples.size()==25440 && hiss.Rms(0,600)>hiss.Rms(4200,6800));
    assert(hiss.Rms(4200,6800)>4*hiss.Rms(22000,25000));
    f.Reset();
    assert(hiss.Stops==1);
    f.IceStep(&w,0,false); f.IceStep(&w,1,true); f.LakeSplit(&w);
    assert(count==23 && sounds[20].Stops==1 && sounds[21].Stops==0);
    assert(sounds[20].Samples!=sounds[21].Samples && sounds[20].Gain<sounds[21].Gain);
    assert(sounds[21].Samples.size()==5880 && sounds[22].Samples.size()==23040);
    assert(sounds[20].Rms(100,560)>3*sounds[20].Rms(3360,5700));
    assert(sounds[22].Rms(6400,9600)>sounds[22].Rms(21500,23040)*4);
    f.Reset();
}
"""
        source = code.replace("// FOLEY", HEADER[HEADER.index("#include <algorithm>"):])
        runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"](source)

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

"""Check the mill escape mix and the Play streaming path on a stand-alone CPU."""
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent

MOCK = r"""
#include <cassert>
#include <vector>
#include <cstring>

using int16=std::int16_t;
using uint8=std::uint8_t;
struct UWorld { bool bIsTearingDown=false, bAllowAudioPlayback=true; };
template<class T> struct TArray : std::vector<T> {
    void SetNumUninitialized(int n) { this->resize(n); }
    T* GetData() { return this->data(); }
};
template<class T> struct TWeakObjectPtr {
    T* p=nullptr;
    void operator=(T* q) { p=q; }
    T* Get() { return p; }
    bool IsValid() { return p!=nullptr; }
    void Reset() { p=nullptr; }
};
constexpr int RF_Transient=1, NAME_None=0;
int GetTransientPackageAsObject(){return 0;}
template<class T> T* NewObject(int,int,int){ static T t; t=T{}; return &t; }
struct USoundWaveProcedural {
    int NumChannels=0;
    bool bLooping=true;
    float Duration=0;
    std::vector<int16> Samples;
    void SetSampleRate(int sr) { assert(sr==24000); }
    void QueueAudio(const uint8* b,int bytes) {
        assert(bytes>0 && bytes<=24000 && !(bytes%2));
        const auto start=Samples.size();
        Samples.resize(start+bytes/2);
        std::memcpy(Samples.data()+start,b,bytes);
    }
};
struct UAudioComponent {
    int Stops=0;
    float Delay=0;
    void Stop(){ ++Stops; }
    void StopDelayed(float d){ Delay=d; }
};
UAudioComponent audio[12];
namespace WLGSoundMix {
    enum EBus { Effects };
    void Track(UAudioComponent* c,EBus bus) { assert(c && bus==Effects); }
}
USoundWaveProcedural* clip=nullptr;
int count=0;
namespace UGameplayStatics {
    UAudioComponent* SpawnSound2D(UWorld*,USoundWaveProcedural* w,float,float,float,void*,bool persist,bool destroy) {
        assert(!persist && destroy && !w->bLooping && w->NumChannels==1);
        assert(w->Samples.size()<=6000 && w->Samples.size()>0);
        clip=w;
        return &audio[count++];
    }
}
"""

RUN = r"""
int main() {
    using namespace WLGRaidDSP;
    UWorld w;
    FWLGRaidAudio scene;
    scene.Tick(nullptr,0.);
    w.bIsTearingDown=true; scene.Tick(&w,0.);
    w.bIsTearingDown=false; w.bAllowAudioPlayback=false; scene.Tick(&w,0.);
    w.bAllowAudioPlayback=true; scene.Tick(&w,-1.); scene.Tick(&w,23.);
    assert(count==0);

    // Every sample must agree with the reference mix, even if tick cadence
    // and audio packet boundaries no longer align with individual syllables.
    std::vector<int16> samples(Length);
    FRenderer mix;
    mix.Render(samples.data(),Length);
    assert(samples.front()==0 && samples.back()==0);
    for (int i:samples) assert(std::abs(i)<12500);
    auto rms=[&](int a,int b) {
        double power=0;
        for(int i=a*24;i<b*24;++i) power+=double(samples.at(i))*samples.at(i);
        return std::sqrt(power/((b-a)*24));
    };
    assert(rms(500,1200)>1300 && rms(1800,4100)>1400);
    assert(rms(5450,6200)>2000 && rms(7740,7980)>1900);
    assert(rms(8150,8800)>2000 && rms(9100,9550)>2000);
    assert(rms(10000,11200)>1900 && rms(12000,13400)>2050);
    assert(rms(14840,14980)>rms(14300,14700)*1.3);
    assert(rms(15230,15350)>rms(15120,15220)*1.15);
    assert(rms(16600,17000)>1900 && rms(20950,21250)>rms(17800,18200)*2);
    assert(rms(22250,22500)>200 && rms(22800,23000)<650);

    for(int fps : {5,30,144}) {
        int begin=count;
        for (int tick=0;tick<23*fps;++tick) {
            double t=double(tick)/fps;
            scene.Tick(&w,t);
            assert(count==begin+1);
            assert(clip->Samples.size()<=std::min(Length,int(Rate*t)+Rate/4));
        }
        assert(clip->Samples==samples && audio[begin].Delay>23.f);
        scene.Tick(&w,23.);
        scene.Reset();
        assert(audio[begin].Stops==1);
    }
    // A skip, rewind or world change cannot leave the siren playing.
    scene.Tick(&w,0.);
    scene.Tick(&w,14.);
    assert(count==5 && audio[3].Stops==1 && clip->Samples.size()==6000);
    scene.Tick(&w,2.);
    assert(count==6 && audio[4].Stops==1 && clip->Duration==21.f);
    w.bIsTearingDown=true;
    scene.Tick(&w,2.1);
    assert(audio[5].Stops==1);
}
"""


class RaidAudioTest(unittest.TestCase):
    def test_mix_and_timeline(self):
        foley = (HERE / "WLGFoley.h").read_text(encoding="utf-8")
        raid = (HERE / "WLGRaidAudio.h").read_text(encoding="utf-8")
        source = foley[foley.index("#include <algorithm>"):foley.index("class FWLGFoley")]
        source += MOCK + raid[raid.index("namespace WLGRaidDSP"):] + RUN
        compile_cpp = runpy.run_path(str(HERE / "test_hunt.py"))["compile_cpp"]
        with tempfile.TemporaryDirectory() as tmp:
            cpp, exe = Path(tmp)/"raid.cpp", Path(tmp)/"raid_audio.exe"
            cpp.write_text(source, encoding="utf-8")
            compile_cpp(cpp, exe)
            subprocess.run([exe], cwd=tmp, check=True)


if __name__ == "__main__":
    unittest.main()

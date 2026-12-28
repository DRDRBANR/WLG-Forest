"""Capture the same PCM buffers and stop calls produced by the cabin scene."""
from pathlib import Path
import runpy
import shutil
import unittest

HERE = Path(__file__).resolve().parent


class JuiceAudioTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which('clang++') or shutil.which('cl'), 'requires C++20')
    def test_knocks_door_picks_and_murmur(self):
        foley = (HERE / 'WLGFoley.h').read_text(encoding='utf-8')
        juice = (HERE / 'WLGJuiceAudio.h').read_text(encoding='utf-8')
        program = foley[foley.index('#include <algorithm>'):foley.index('class FWLGFoley')]
        program += r"""
#include <cassert>
#include <cstring>
#include <vector>
using int16=std::int16_t;
using uint8=std::uint8_t;
#define TEXT(x) x
struct UWorld { bool bIsTearingDown=false, bAllowAudioPlayback=true; };
template<class T> struct TArray : std::vector<T> {
    void SetNumUninitialized(int n) { this->resize(n); }
    T* GetData() { return this->data(); }
};
template<class T> struct TWeakObjectPtr {
    T* p=nullptr;
    void operator=(T* q) { p=q; }
    T* Get() { return p; }
    void Reset() { p=nullptr; }
};
constexpr int RF_Transient=1, NAME_None=0;
int GetTransientPackageAsObject(){return 0;}
template<class T> T* NewObject(int,int,int){ static T t; t=T{}; return &t; }
struct USoundWave {};
struct USoundWaveProcedural {
    int NumChannels=0;
    bool bLooping=true;
    float Duration=0;
    std::vector<int16> Samples;
    void SetSampleRate(int sr) { assert(sr==24000); }
    void QueueAudio(const uint8* b,int bytes) {
        Samples.resize(bytes/2);
        std::memcpy(Samples.data(),b,bytes);
    }
};
struct UAudioComponent {
    int Stops=0, Fades=0;
    float Delay=0;
    std::vector<int16> Data;
    void Stop(){ ++Stops; }
    void StopDelayed(float d){ Delay=d; }
    void FadeOut(float d,float v){ assert(d>0.f && v==0.f); ++Fades; }
    double rms(int start=0,int end=0) const {
        if (!end) end=int(Data.size())/24;
        double sum=0;
        for(int i=start*24;i<end*24;i++) sum+=double(Data.at(i))*Data.at(i);
        return std::sqrt(sum/((end-start)*24));
    }
};
UAudioComponent sounds[16];
namespace WLGSoundMix {
    enum EBus { Effects, Voice, Music };
    void Track(UAudioComponent* c,EBus bus,float gain=1.f) {
        assert(c && gain==(bus==Music ? .18f : 1.f));
    }
}
bool trackExists=false;
int count=0, loads=0;
namespace FPackageName {
    bool DoesPackageExist(const char* s) {
        assert(!std::strcmp(s,"/Game/WLG_Story/Audio/S_JuiceDoor")); return trackExists;
    }
}
template<class T> T* LoadObject(void*,const char* s) {
    assert(trackExists && !std::strcmp(s,"/Game/WLG_Story/Audio/S_JuiceDoor.S_JuiceDoor"));
    static T t;
    ++loads;
    return &t;
}
namespace UGameplayStatics {
    UAudioComponent* SpawnSound2D(UWorld*,USoundWave*,float v,float,float,void*,bool,bool) {
        assert(trackExists && v>0.f && v<.4f);
        return &sounds[count++];
    }
    UAudioComponent* SpawnSound2D(UWorld*,USoundWaveProcedural* w,float,float,float,void*,bool persist,bool destroy) {
        assert(!persist && destroy && !w->bLooping && w->NumChannels==1);
        assert(w->Samples.size()==std::round(w->Duration*24000));
        auto& c=sounds[count++];
        c.Data=w->Samples;
        assert(c.Data.front()==0 && c.Data.back()==0);
        for (int s:c.Data) assert(std::abs(s)<12500);
        assert(c.rms()>400 && c.rms()<3200);
        return &c;
    }
}
"""
        program += juice[juice.index('namespace WLGJuiceDSP'):]
        program += r"""
int main() {
    UWorld w;
    FWLGJuiceAudio a;
    a.Knock(&w,0); a.Knock(&w,4); a.Line(&w,-1); a.Line(&w,4);
    a.Open(nullptr); w.bIsTearingDown=true; a.Open(&w);
    w.bIsTearingDown=false; w.bAllowAudioPlayback=false; a.Knock(&w,1); a.Keys(&w);
    assert(count==0 && loads==0);
    w.bAllowAudioPlayback=true;
    for(int i=1;i<=3;i++) a.Knock(&w,i);
    assert(sounds[0].Data!=sounds[1].Data && sounds[1].Data!=sounds[2].Data);
    assert(sounds[2].rms()>sounds[0].rms());
    for(int i=0;i<3;i++) assert(sounds[i].rms(0,20)>10*sounds[i].rms(120,250));
    a.Open(&w);
    assert(count==4 && !loads && sounds[3].rms(300,660)>400);
    const int durations[]={2200,2500,1650,3100};
    for(int i=0;i<4;i++) {
        a.Line(&w,i);
        assert(sounds[4+i].Data.size()==durations[i]*24);
        assert(sounds[4+i].rms()>1200);
    }
    assert(sounds[4].rms(515,670)==0 && sounds[7].rms(2230,2395)==0);
    a.Keys(&w);
    assert(count==9 && sounds[8].rms(0,200)>4*sounds[8].rms(400,580));
    for(int i=0;i<9;i++) {
        assert(sounds[i].Stops==int(i>=4 && i<7));
        const double seconds=sounds[i].Data.size()/24000.;
        assert(sounds[i].Delay>=seconds && sounds[i].Delay<seconds+.1);
    }
    a.Finish(); a.Reset(); a.Reset();
    for(int i=0;i<9;i++) assert(sounds[i].Stops==1);
    trackExists=true;
    a.Open(&w); a.Line(&w,0);
    assert(count==12 && loads==1 && sounds[10].Stops==0);
    a.Finish();
    assert(sounds[10].Fades==1 && sounds[11].Fades==0);
    a.Reset();
    for(int i=9;i<12;i++) assert(sounds[i].Stops==1);
}
"""
        runpy.run_path(str(HERE/'test_hands.py'))['run_cpp'](program)


if __name__ == '__main__':
    unittest.main()


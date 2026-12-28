"""Exercise the score through player stops, a cut and the first radio hiss."""
from pathlib import Path
import runpy
import shutil
import unittest

HERE = Path(__file__).resolve().parent


class StormMusicTest(unittest.TestCase):
    def test_story_binding(self):
        manifest = HERE.parents[1] / "Setup/RTX/Temporal/temporal_patch.py"
        self.assertIn("WLGStormMusic.h", runpy.run_path(str(manifest))["WINTER_HEADERS"])
        story = (HERE / "WLGWinter.h").read_text(encoding="utf-8")
        self.assertIn("Shot.Music.Bind();", story)
        self.assertIn("Shot.Music.Walk(World,Dt,Blizzard.Progress.Walking", story)
        shot = (HERE / "WLGStormShot.h").read_text(encoding="utf-8")
        self.assertRegex(shot, r"T=Hiss;\s*Music.Reset\(\);\s*Sound.Radio\(World\);")
        self.assertLess(shot.index("Music.Fade(T/(Hiss-.20))"), shot.index("if (Prev<Hiss && T>=Hiss)"))
        self.assertIn("Shot.Reset();", story)

    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_score(self):
        controller = (HERE / "WLGStormMusic.h").read_text(encoding="utf-8")
        program = r"""
#include <cassert>
#include <cmath>
#include <cstring>
#include <vector>
#define TEXT(x) x
struct UWorld { bool bAllowAudioPlayback=true, bIsTearingDown=false; bool AllowAudioPlayback() const { return bAllowAudioPlayback; } };
#include <algorithm>
namespace FMath {
    double Min(double a,double b){return std::min(a,b);}
    double Clamp(double x,double a,double b){return std::clamp(x,a,b);}
    double SmoothStep(double a,double b,double x){
        double u=Clamp((x-a)/(b-a),0.,1.);
        return u*u*(3.-2.*u);
    }
}
template<class T> struct TWeakObjectPtr {
    T* p=nullptr;
    void operator=(T* q){p=q;}
    T* Get(){return p;}
    T* operator->(){return p;}
    bool IsValid(){return p!=nullptr;}
    void Reset(){p=nullptr;}
};
template<class T> using TSharedPtr=TWeakObjectPtr<T>;
template<class T> using TArray=std::vector<T>;
template<class T> T* Cast(void* p){return static_cast<T*>(p);}
using FSoftObjectPath=const char*;
struct USoundWave { bool bLooping=true; } sound;
bool present=false, ready=false;
namespace FPackageName {
    bool DoesPackageExist(const char* key) {
        assert(!std::strcmp(key,"/Game/WLG_Story/Audio/MX_Whiteout"));
        return present;
    }
}
struct FStreamableHandle {
    bool HasLoadCompleted(){return ready;}
    USoundWave* GetLoadedAsset(){assert(ready);return &sound;}
};
struct UAssetManager {
    static UAssetManager GetStreamableManager(){return {};}
    FStreamableHandle* RequestAsyncLoad(TArray<FSoftObjectPath> p){
        assert(present && p.size()==1);
        assert(!std::strcmp(p[0],"/Game/WLG_Story/Audio/MX_Whiteout.MX_Whiteout"));
        static FStreamableHandle h;
        return &h;
    }
};
struct UAudioComponent {
    int starts=0,stops=0;
    float gain=0;
    void SetVolumeMultiplier(float v){assert(starts>stops && v>=0.f && v<=1.f);gain=v;}
    void Stop(){assert(starts>stops);++stops;gain=0;}
} device;
namespace UGameplayStatics {
    UAudioComponent* SpawnSound2D(UWorld*,USoundWave*,float v,float pitch,float offset,void*,bool persist,bool destroy) {
        assert(device.starts==device.stops && v>0.f && v<.01f);
        assert(pitch==1.f && offset==0.f && !persist && destroy);
        ++device.starts;
        device.gain=v;
        return &device;
    }
}
"""
        program += controller[controller.index("class FWLGStormMusic"):]
        program += r"""
int main() {
    UWorld world;
    FWLGStormMusic music;
    auto walk=[&](double walking,bool ending=false,double veil=0.,bool cuts=true){
        music.Walk(&world,.01f,walking,ending,veil,cuts);
    };
    music.Bind(); walk(1.); // Missing optional package.
    present=true;
    music.Bind(); walk(1.); // Loading.
    ready=true;
    walk(0.);
    assert(device.starts==0);
    for(int pass=0; pass<2; ++pass){
        music.Bind();
        for(int i=1;i<=405;++i){
            walk(i*.01);
            assert(std::abs(device.gain-FMath::SmoothStep(0.,4.,i*.01))<.001);
        }
        // Stand still longer than one loop, then turn at the terrain boundary.
        for(int i=0;i<18000;++i) walk(4.05);
        walk(42.,false,1.,false);
        assert(device.starts==pass+1 && device.gain==1.f);
        if(pass==0){
            walk(78.,true,1.);
            assert(device.gain==1.f);
            for(int i=1;i<=935;++i){
                music.Fade(i/915.);
                assert(std::abs(device.gain-(1.-FMath::SmoothStep(0.,915.,i)))<1.e-6);
            }
        } else {
            for(int i=0;i<=118;++i){
                walk(60.,true,i/118.,false);
                assert(std::abs(device.gain-(1.-FMath::SmoothStep(0.,118.,i)))<1.e-6);
            }
        }
        walk(78.);
        assert(device.gain==0 && device.starts==device.stops);
    }
    music.Bind();
    for(int i=0;i<50;++i) walk(1.);
    assert(device.gain>0);
    music.Reset(); music.Reset();
    assert(device.starts==3 && device.stops==3 && !device.gain);
}
"""
        runpy.run_path(str(HERE / 'test_hands.py'))['run_cpp'](program)


if __name__ == "__main__":
    unittest.main()

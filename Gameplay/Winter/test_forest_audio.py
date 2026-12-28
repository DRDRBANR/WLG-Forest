"""Run the actual forest controller and raid clock with a mock UE audio device."""
from pathlib import Path
import runpy
import shutil
import unittest

HERE = Path(__file__).resolve().parent


class ForestAudioTest(unittest.TestCase):
    def test_story_binding(self):
        manifest = HERE.parents[1] / "Setup/RTX/Temporal/temporal_patch.py"
        headers = runpy.run_path(str(manifest))["WINTER_HEADERS"]
        self.assertIn("WLGForestAudio.h", headers)
        story = (HERE / "WLGWinter.h").read_text(encoding="utf-8")
        self.assertIn("Forest.Bind();", story)
        tick = story[story.index("Forest.Tick("):].split(";", 1)[0]
        self.assertIn("Phase==EPhase::Walk && !Entrance.Inside() && !Preview", tick)
        self.assertIn("Pawn->GetActorLocation(),Eye,Cabin.RoomFrame(),Mill.RoomFrame(),Raid.Progress()", tick)
        storm = story[story.index("void BeginStorm("):].split("Hunt.Reset();", 1)[0]
        self.assertIn("Forest.Reset();", storm)

    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_outdoor_loop(self):
        controller = (HERE / 'WLGForestAudio.h').read_text(encoding="utf-8")
        clock = (HERE / 'WLGRaidBeat.h').read_text(encoding="utf-8")
        program = r"""
#include <cassert>
#include <cmath>
#include <cstring>
#include <vector>
#define TEXT(x) x
struct UWorld { bool bAllowAudioPlayback=true, bIsTearingDown=false; bool AllowAudioPlayback() const { return bAllowAudioPlayback; } };
namespace WLGSoundMix {
    enum EBus {Effects, Voice, Music};
    float Levels[]={1.f,1.f,1.f};
}
struct FVector { double X,Y,Z; };
struct FTransform {
    double X,Y;
    // 90 degree yaw. Use buildings far apart and away from world origin.
    FVector InverseTransformPosition(FVector p) const { return {p.Y-Y,X-p.X,p.Z}; }
};
namespace FMath {
    double Abs(double a){return std::abs(a);}
    double Max(double a,double b){return std::max(a,b);}
    double Min(double a,double b){return std::min(a,b);}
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
        assert(!std::strcmp(key,"/Game/WLG_Story/Audio/AMB_Forest_Loop"));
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
        assert(!std::strcmp(p[0],"/Game/WLG_Story/Audio/AMB_Forest_Loop.AMB_Forest_Loop"));
        static FStreamableHandle h;
        return &h;
    }
};
struct UAudioComponent {
    int starts=0,stops=0;
    float gain=0;
    bool paused=false;
    void SetVolumeMultiplier(float v){gain=v;}
    void SetPaused(bool p){assert(paused!=p); paused=p;}
    void Stop(){++stops; paused=false;}
    float heard() const {return starts>stops && !paused ? gain : 0.f;}
} device;
namespace UGameplayStatics {
    UAudioComponent* SpawnSound2D(UWorld*,USoundWave*,float v,float pitch,float offset,void*,bool persist,bool destroy) {
        assert(device.starts==device.stops && v>0.f && v<.02f);
        assert(pitch==1.f && offset==0.f && !persist && destroy);
        ++device.starts;
        device.gain=v;
        return &device;
    }
}
"""
        program += clock[clock.index("struct FWLGRaidBeat"):]
        program += controller[controller.index("class FWLGForestAudio"):]
        program += r"""
int main() {
    UWorld world;
    FWLGForestAudio forest;
    FWLGRaidBeat raid;
    const FTransform cabin={2000,3000}, mill={9000,-2000};
    const FVector open={0,0,96}, loft={0,0,-5800};
    auto tick=[&](FVector body,FVector eye,bool outside=true){
        forest.Tick(&world,.01f,outside,body,eye,&cabin,&mill,raid);
        return device.heard();
    };
    forest.Bind();
    assert(!tick(open,open)); // No package yet.
    present=true;
    forest.Bind();
    assert(!tick(open,open)); // Loading.
    ready=true;
    assert(!tick(open,open,false) && !tick(loft,open) && !tick(open,loft));
    auto& fx=WLGSoundMix::Levels[WLGSoundMix::Effects];
    fx=0.f;
    assert(!tick(open,open) && !device.starts);
    fx=1.f;
    const float full=float(std::pow(10.,-22./20.));
    auto emerge=[&](){
        for(int i=1;i<=150;++i) {
            const float gain=tick(open,open);
            assert(std::abs(gain-full*FWLGRaidBeat::Ease(0.,1.4,i*.01))<1.e-6);
        }
    };
    emerge();
    assert(std::abs(tick(open,open)-full)<1.e-6);
    assert(std::abs(tick(open,{2000,3510,165})-.5f*full)<1.e-6);
    assert(std::abs(tick({9000,-1200,95},open)-.5f*full)<1.e-6);
    // The effects slider scales the loop once. Music and voices cannot change it.
    WLGSoundMix::Levels[WLGSoundMix::Music]=WLGSoundMix::Levels[WLGSoundMix::Voice]=0.f;
    fx=.5f;
    for(int i=0;i<60;++i) assert(std::abs(tick(open,open)-.5f*full)<1.e-6);
    assert(std::abs(tick(open,{2000,3510,165})-.25f*full)<1.e-6);
    fx=0.f;
    assert(!tick(open,open) && device.paused);
    fx=1.f;
    emerge();
    assert(device.starts==1 && device.stops==0);
    // Either participant can enter first. A cut or teleport must mute instantly.
    for(FVector p : {FVector{2000,3420,96},{1650,2650,190},{9000,-1290,96},
                     {9000,-1727,165},{9454,-2709,90},{9000,-2001,125}}) {
        assert(!tick(open,p) && !tick(p,open) && !tick(p,p));
        assert(device.paused && device.starts==1 && device.stops==0);
        emerge();
    }
    forest.Pause(); // Temporarily unpossessed.
    assert(!device.heard());
    emerge();
    world.bAllowAudioPlayback=false;
    assert(!tick(open,open));
    world.bAllowAudioPlayback=true;
    emerge();
    assert(raid.Start(true));
    while(raid.Active()) {
        raid.Tick(.01);
        const double expected=full*(1.-raid.Ease(raid.Takeoff-1.2,raid.Takeoff,raid.Time));
        assert(std::abs(tick(open,open)-expected)<.00001);
    }
    assert(device.starts==1 && device.stops==1 && !tick(open,open));
    raid={};
    assert(!tick(open,open)); // No re-entry without a new world binding.
    forest.Bind();
    for(int i=0;i<400;++i) forest.Tick(&world,1.f/240.f,true,open,open,&cabin,&mill,raid);
    assert(std::abs(device.heard()-full)<1.e-6);
    forest.Tick(&world,.01f,true,open,open,&cabin,nullptr,raid);
    assert(!device.heard()); // Missing room transform cannot leak audio.
    forest.Reset(); forest.Reset();
    assert(!tick(open,open) && device.starts==2 && device.stops==2);
}
"""
        runpy.run_path(str(HERE / 'test_hands.py'))['run_cpp'](program)


if __name__ == "__main__":
    unittest.main()

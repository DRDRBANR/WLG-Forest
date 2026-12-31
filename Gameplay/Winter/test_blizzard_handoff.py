"""Replay the handoff from the airborne tow team to the parked snow rig."""
from pathlib import Path
import os
import re
import runpy
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
WINTER = HERE
RAID = (WINTER / 'WLGRaid.h').read_text('utf-8')
SWARM = (WINTER / 'WLGSwarm.h').read_text('utf-8')
STORY = (WINTER / 'WLGWinter.h').read_text('utf-8')


def code():
    raid = RAID
    tick = raid[raid.index('const FTransform Frame=Cart();'):raid.index('if (!E.Storm) return false;')]
    tick = tick[:tick.index('if (T<B::Recover)\n        {')] + tick[tick.index('if (E.Timber)'):]
    assert tick.count('Place(PC,Pawn);') == 1
    assert tick.count('Swarm.Escape(') == 1
    opacity = re.search(r'FWLGStormWalk::Fade\(Canvas,(Window\(.+?\)),false\);',raid)[1]
    return r"""
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
#include "WLGRaidBeat.h"
#define CHECK(x) if(!(x)){std::fprintf(stderr,"failed at %d: %s\n",__LINE__,#x);std::exit(1);}
#define UE_LOG(...)
using B=FWLGRaidBeat;
using FTransform=int;
struct Rig {
    bool airborne=false,parked=false;
    int snaps=0,steps=0;
    void Escape(bool placed,double,const FTransform&,double) {
        CHECK(!parked);
        airborne=true;
    }
    void Storm(bool placed,double,bool reset=false){
        CHECK(placed);
        if(reset){CHECK(!parked); ++snaps;}
        else{CHECK(parked); ++steps;}
        airborne=false;parked=true;
    }
    bool CargoBed()const{return parked;}
};
struct Bundle {
    bool parked=false;
    void Lift(double) {}
    void FollowSled(float,bool snow){parked=snow;}
};
void test(double fps,bool skip,bool legacy) {
    double Dt=1./fps;
    B clock;
    bool PC=false,Pawn=false;
    int placements=0,leaks=0,visible=0;
    Rig Swarm;
    Bundle Mill;
    auto Cart=[](){return 0;};
    auto Place=[&](bool& camera,bool& actor){camera=actor=true;++placements;};
    CHECK(clock.Start(true));
    while(clock.Active()){
        const auto E=clock.Tick(Dt,skip);
        const double T=clock.Time;
        auto Window=[T](double begin,double a,double b,double end){
            return B::Ease(begin,a,T)*(1.-B::Ease(b,end,T));};
        const double fade=""" + opacity + r""";
        if(legacy){
            Swarm.Escape(Pawn,Dt,Cart(),T);
            if(E.Place)Place(PC,Pawn);
        } else {
""" + tick + r"""
        }
        if(E.Place)CHECK(fade==1.);
        if(T<B::Recover){
            CHECK(Swarm.airborne && !PC && !Pawn);
        } else if(clock.Active()){
            CHECK(PC && Pawn);
            if(!legacy)CHECK(Swarm.parked && Mill.parked && !Swarm.airborne);
            if(fade<1.){
                ++visible;
                if(Swarm.airborne) ++leaks;
            }
        }
        if(E.Storm){
            CHECK(!clock.Active() && T>=23. && placements==1 && fade==0.);
            // This is where FWLGWinter::UpdateSwarm takes over. The parked
            // rig must neither get reset nor consume its first pause twice.
            if(!legacy){
                CHECK(Swarm.snaps==1 && Swarm.steps==0);
                Swarm.Storm(Pawn,Dt);
                CHECK(Swarm.snaps==1 && Swarm.steps==1);
            }
        }
    }
    CHECK(visible>0 && leaks==(legacy?visible:0));
    if(!skip)std::printf("%.0f fps old=%d post-cut visible frames in flight formation %d/%d\n",fps,legacy,leaks,visible);
}
int main(){
    for(double fps : {5.,10.,15.,24.,30.,60.,120.,144.})
        for(bool skip : {false,true})
            for(bool legacy : {true,false})test(fps,skip,legacy);
}
"""


class RaidHandoff(unittest.TestCase):
    def test_timing(self):
        compile_cpp = runpy.run_path(str(WINTER/'test_hunt.py'))['compile_cpp']
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            cpp=root/'handoff.cpp'
            exe=root/('handoff.exe' if os.name=='nt' else 'handoff')
            cpp.write_text(code(),encoding='utf-8')
            compile_cpp(cpp,exe)
            subprocess.run([exe],check=True,cwd=root)

    def test_visibility_and_cargo(self):
        # The rig remains in the same actor. Rebuild all glows, tails and
        # collision immediately, keeping the six harnessed fireflies.
        storm=SWARM[SWARM.index('void Storm(APawn*'):SWARM.index('static FTransform HallPose(')]
        for endpoint in ['Convoy=Lost=true;', 'Joined=Racing=NetReady=false;',
                         'I=Pullers; I<Total; ++I) Flyers[I]->SetVisibility(false)',
                         'const bool Snap=!Convoy || Reposition ||',
                         'SnowTow(Pawn,Foot,Dt,Snap)', 'MoveSled(Frame,Dt,Snap)',
                         'Hitch(Frame,121.,Centre);','Glitter(Centre,Snap,Dt,false);']:
            self.assertIn(endpoint,storm)
        self.assertIn('if (Clear || !Visible || !Tail.Ready',SWARM)
        self.assertGreaterEqual(SWARM.count('I<(Convoy ? Pullers : Total)'),2)
        self.assertIn('!Convoy && I<288',SWARM)
        self.assertIn('Base=Foot+FVector(-389.,0.,0.)',SWARM)
        self.assertIn('if (Raid.Tick(PC,Pawn,Dt,Mill,Swarm)) BeginStorm(Pawn);',STORY)
        update=STORY[STORY.index('void UpdateSwarm('):]
        self.assertLess(update.index('if (Raid.Active()) return;'),update.index('else Swarm.Storm(Pawn,Dt,'))
        self.assertIn('if (!Raid.Active() && !Finale.Firewood().Claimed()) Mill.FollowSled(Dt,Swarm.CargoBed());',STORY)
        self.assertIn('TEXT("Продолжай идти")',STORY)
        self.assertIn('Mill.FollowSled(0.f,Swarm.CargoBed());',RAID)

    def test_snow_sled_follows_one_lane(self):
        tow = SWARM[SWARM.index("    void TowOnSnow("):SWARM.index("    FTransform SnowTow(")]
        runpy.run_path(str(WINTER / "test_hands.py"))["run_cpp"](r"""
#include <cassert>
#include <cmath>
#include <algorithm>
namespace FMath {
    double Min(double a,double b){return std::min(a,b);}
    double Clamp(double x,double a,double b){return std::clamp(x,a,b);}
}
struct FVector {
    double X=0.,Y=0.,Z=0.;
    FVector operator+(FVector b) const {return {X+b.X,Y+b.Y,Z+b.Z};}
};
struct Route {
    FVector Base;
    double SnowSpeed=0.,Yaw=38.,Speed=0.;
""" + tow + r"""
};
int main(){
    for (int Hz : {15, 30, 60, 144}) {
        Route S;
        S.TowOnSnow({200.,-50.,1890.},0.,true);
        assert(S.Yaw==0. && S.Base.X==-189.);
        double dt=1./Hz;
        for(int i=1;i<=Hz*15;++i){
            double t=i*dt, prev=S.Base.X;
            double x=200.+std::min(t,9.)*185.;
            S.TowOnSnow({x,120.*std::sin(5.*t),1890.},dt,false);
            assert(S.Base.Y==-50. && S.Yaw==0. && S.Base.X>=prev);
            assert(x-S.Base.X>=388.999 && (S.Base.X-prev)<=295.001*dt);
            if(t>2. && t<8.) assert(S.Base.X>prev);
        }
        assert(std::abs(S.Base.X-(200.+9.*185.-389.))<.03);
        double stopped=S.Base.X;
        for(int i=0;i<Hz*2;++i) S.TowOnSnow({stopped,200.,1890.},dt,false);
        assert(S.Base.X==stopped && S.Yaw==0.);
    }
}
""")

    def test_nearest_pair_behind_view(self):
        # Worst-case x of the nearest pair for the actual hitch offsets.
        for s in ('V(3600.,0.,0.)','V(3869.,0.,0.)'):
            self.assertIn(s,RAID)
        for s in ('FVector(103.3, 0., 21.7)', 'FVector(23.+Row*18.+Speed*3.+2.',
                  'FVector(54. + Row*54. + Speed*9. + 4.', 'Pullers = 6;'):
            self.assertIn(s,SWARM)
        # The flight formation even at minimum bob put two pullers ahead.
        self.assertGreater(3600-3869+103.3*1.32+54+2*54-4,0)
        # At rest, even including the eye-to-mesh offset, all are >180 cm behind.
        self.assertLess(-389+103.3*1.32+23+2*18+2+5.8,-180)


if __name__ == '__main__':
    unittest.main()

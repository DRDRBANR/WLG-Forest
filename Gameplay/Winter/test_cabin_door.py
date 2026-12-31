"""Replay the actual cabin hinge maths and footstep selector on the CPU."""
from pathlib import Path
import math
import os
import re
import runpy
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
WINTER = HERE
DOOR = (HERE / 'WLGCabinDoor.h').read_text('utf-8')


def source(name):
    return (WINTER / name).read_text('utf8')


def run(program):
    compile_cpp = runpy.run_path(str(WINTER/'test_hunt.py'))['compile_cpp']
    with tempfile.TemporaryDirectory() as tmp:
        cwd=Path(tmp)
        cpp=cwd/'door.cpp'
        exe=cwd/('door.exe' if os.name=='nt' else 'door')
        cpp.write_text(program,encoding='utf-8')
        compile_cpp(cpp,exe)
        subprocess.run([exe],check=True,cwd=cwd)


PROGRAM = r"""
#include <cmath>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
struct FMath {
    static double Max(double a,double b){return std::max(a,b);}
    static double Min(double a,double b){return std::min(a,b);}
    static double Clamp(double x,double a,double b){return std::clamp(x,a,b);}
};
#define CHECK(x) if(!(x)){std::fprintf(stderr,"failed at %d: %s\n",__LINE__,#x);std::exit(1);}
""" + DOOR[DOOR.index('struct FWLGCabinSwing'):DOOR.index('// Separate from')] + r"""
using S=FWLGCabinSwing;

// Independent distance to the true oriented box in local XY.
double gap(double a,double x,double y){
    const double r=S::Radians(a);
    const double u=x*std::cos(r)+(y-75.)*std::sin(r);
    const double v=x*std::sin(r)-(y-75.)*std::cos(r);
    return std::hypot(std::max(0.,std::abs(u)-S::Half),
                      std::max(0.,std::abs(v-S::Span*.5)-S::Span*.5));
}
void exercise(int fps,double sign,double radius,double y){
    S s;
    double dt=1./fps;
    int starts=0;
    auto frame=[&](double X,bool use=false){
        const double before=s.Degrees();
        const bool start=s.Tick(dt,X*sign,y,radius,use);
        double after=s.Degrees();
        CHECK(start==(before==0. && after!=0.));
        if(start) ++starts;
        for(int i=1;i<=12;++i){
            const double a=before+(after-before)*i/12.;
            CHECK(gap(a,X*sign,y)+.001>=radius);
        }
    };
    auto stay=[&](double x,double sec){
        for(int k=0;k<int(std::ceil(sec*fps));++k)frame(x);
    };
    // Hand on the door, unlatched. It opens away from the visitor.
    const double contact=radius+S::Half;
    stay(contact,1.);
    CHECK(s.Direction==0);
    frame(contact,true);
    stay(contact,1.3);
    CHECK(s.Direction==-sign && s.Phase==1.);
    // Manual close before crossing, then open a second time.
    frame(121.,true);stay(121.,1.4);
    CHECK(!s.Direction);
    frame(123.,true);stay(123.,1.3);
    CHECK(s.Phase==1.);
    for(int x=107;x>=-107;--x)frame(x);
    CHECK(s.Crossed);
    // The trigger has fired. Standing inside the arc must block auto-close.
    stay(-107.,3.);
    CHECK(s.Phase==1.);
    // Reversing course and stopping in the sill also holds it.
    stay(0.,2.);
    CHECK(s.Phase==1.);
    frame(0.,true);stay(0.,1.5);
    CHECK(s.Requested && !s.Closing && s.Phase==1.);
    stay(-222.,1.3);
    CHECK(!s.Direction);
    // Second direction: normal crossing with automatic delay.
    frame(-116.,true);stay(-116.,1.4);
    CHECK(s.Direction==sign && s.Phase==1.);
    for(double x=-104.;x<=222.;x+=155.*dt)frame(x);
    stay(229.,.1);
    CHECK(s.Phase==1.);
    stay(229.,2.8);
    CHECK(!s.Direction);
    // Step back towards the opening mid-close. The door reverses.
    frame(116.,true);stay(116.,1.4);
    for(int i=0;i<fps*3 && !s.Closing;++i)frame(-228.);
    CHECK(s.Closing && s.Phase<1.);
    stay(20.,1.1);
    CHECK(s.Phase==1. && !s.Closing && starts==4);
    stay(273.,3.);
    CHECK(!s.Direction);
    // No crossing: back off without walking through.
    frame(116.,true);stay(116.,1.2);stay(285.,3.);
    CHECK(!s.Direction && starts==5);
}
int main(){
    // Neither a zero delta nor a blocked sweep can consume the first creak.
    S stalled;
    CHECK(!stalled.Tick(0.,-120.,0.,42.,true));
    CHECK(!stalled.Tick(.04,0.,88.,42.,false) && stalled.Phase==0.);
    CHECK(stalled.Tick(.04,-120.,0.,42.,false));
    CHECK(!stalled.Tick(.04,-120.,0.,42.,false));
    for(int fps : {10,15,24,30,60,144})
        for(double sign : {-1.,1.})
            for(double radius : {34.,42.})
                for(double y : {-27.,0.,27.})exercise(fps,sign,radius,y);
    for(double a : {-95.,95.})
        for(double y : {-27.,0.,27.})
            for(int x=-255;x<=255;++x)CHECK(gap(a,x,y)>=42.);
    for(int y=-75;y<=75;++y)CHECK(gap(0.,0.,y)<42.);
    // Search all initial positions at rest on a coarse grid. Skip those that
    // are already inside the body, e.g. a contrived invalid teleport.
    for(int sign : {-1,1})for(double q : {.1,.3,.5,.7,.9,1.})
        for(bool closing : {false,true})
            for(int x=-212;x<=212;x+=11)for(int y=-145;y<=108;y+=11){
                S s;s.Direction=sign;s.Phase=q;s.Closing=closing;
                const double a=s.Degrees();
                if(gap(a,x,y)<42.)continue;
                s.Tick(.1,x,y,42.,false);
                const double b=s.Degrees();
                for(int i=1;i<=14;++i)CHECK(gap(a+(b-a)*i/14.,x,y)>=41.999);
            }
}
"""


class DoorTest(unittest.TestCase):
    def test_motion(self):
        run(PROGRAM)

    def test_wiring(self):
        cabin = source('WLGCabin.h')
        winter = source('WLGWinter.h')
        self.assertIn('Front.Build(A,Cabin)',cabin)
        self.assertNotIn('Block({511,92,104}',cabin)
        self.assertIn('WLGContact::Box(',DOOR)
        self.assertEqual(DOOR.count('Sound.FrontDoor('),1)
        self.assertIn('if (Started) Sound.FrontDoor(Body->GetWorld());',DOOR)
        self.assertNotIn('Sound.Open(',DOOR)
        self.assertIn('Scene.Init(Frame,Leaf,C,Mesh)',cabin)
        self.assertIn('Scene.Tick(PC,Pawn,Dt,Free && !Used',cabin)
        self.assertIn('CabinFree && Cabin.Inside(',winter)
        self.assertIn('CanKnock && CabinFree && !Trail.Active()',winter)
        branch = winter[winter.index('if (Cabin.Computer.Tick('):winter.index('const bool FrontEdge=')]
        self.assertIn('SeatHeld=Use;',branch)
        self.assertIn('return;',branch)
        self.assertIn('FrontEdge=Use && !SeatHeld && !Trail.Offered',winter)
        for guard in ('!Visit.Tapping()', '!Visit.Playing()', '!Busy()', '!Raid.Active()',
                      '!Mill.Picking()', '!Hunt.Active()', '!Entrance.Kit().Busy()', '!Dialogue()'):
            self.assertIn(guard,winter[winter.index('const bool CabinFree='):winter.index('const bool ComputerFree=')])
        root=WINTER.parents[1]
        mesh=root/'Unreal/Content/WLG_Story/Props/Cabin/SM_WLG_Cabin/StaticMeshes/SM_WLG_Cabin.uasset'
        raw=mesh.read_bytes()
        for slot in re.findall(r'Slot\(TEXT\("(M_Cabin_\w+)"\)\)',DOOR):
            self.assertIn(slot.encode(),raw)

    def test_walk(self):
        cabin = source('WLGCabin.h')
        self.assertIn('if (P.Z+Size.Z*.5<=0.) C->ComponentTags.Add(TEXT("WLG_CabinFloor"))',cabin)
        self.assertIn('Block({504,0,-11},{168,548,22})',cabin)
        self.assertIn('Block({610,0,-16},{44,248,16})',cabin)
        self.assertIn('Block({654,0,-20},{44,260,8})',cabin)
        walk=source('WLGWalkView.h')
        step=walk[walk.index('if (Footsteps &&'):walk.index('if (Exhale>0.')]
        rec=(WINTER/'WLGRecordings.h').read_text('utf-8')
        foot=rec[rec.index('inline bool Foot('):].split('\n    }',1)[0]+'}'
        run(r"""
#include <cstring>
#include <cassert>
#define TEXT(x) x
using int32=int;
struct UWorld{};
struct Player { UWorld* GetWorld(){return nullptr;} } player;
struct Floor {
    const char* Tag;
    bool ComponentHasTag(const char* x)const{return !std::strcmp(Tag,x);}
} sill{"WLG_CabinFloor"},barn{"WLG_MillFloor"},snow{"Landscape"};
struct Movement{
    struct {
        struct { Floor* ground; Floor* GetComponent(){return ground;} } HitResult;
    }CurrentFloor;
} movement;
namespace WLGRecordings {
    const char* Cue="";
    bool Fx(UWorld*, const char* n, int, float gain) {assert(gain>.89f && gain<.90f);  Cue=n; return true; }
""" + foot + r"""
}
int main(){
    auto* M=&movement;
    auto* Pawn=&player;
    bool IceSurface=false;
    int IceTake=0;
    struct IceSteps {
        void IceStep(UWorld*,int,bool running){WLGRecordings::Cue=running ? "IceRun" : "IceWalk";}
    } Steps;
    bool Footsteps=true;
    double D=1.;
    int Foot=0;
    struct { bool Air; double Step,Running; } Gait{false,1.,0.};
    auto check=[&](Floor* f, bool Outside, const char* expected){
        M->CurrentFloor.HitResult.ground=f;
        WLGRecordings::Cue="";
""" + step + r"""
        assert(!std::strcmp(WLGRecordings::Cue,expected));
    };
    check(&sill,true,"WoodWalk");
    check(&sill,false,"WoodWalk");
    check(&barn,true,"WoodWalk");
    check(&snow,true,"SnowWalk");
    Gait.Running=1.;
    check(&sill,true,"WoodRun");
    check(&sill,false,"WoodRun");
    check(&snow,true,"SnowRun");
    IceSurface=true;
    check(&snow,true,"IceRun");
    Gait.Running=0.;
    check(&snow,true,"IceWalk");
    assert(IceTake==2);
    IceSurface=false;
    Gait.Running=1.;
    Gait.Air=true; check(&sill,true,"");
}
""")


if __name__ == '__main__':
    unittest.main()

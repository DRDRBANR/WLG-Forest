"""Compile and exercise the real inventory independently of the editor."""
from pathlib import Path
import runpy
import shutil
import unittest

HERE = Path(__file__).resolve().parent


class FieldKit(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_captive_turns_and_separate_voices(self):
        run = runpy.run_path(str(HERE/"test_hands.py"))["run_cpp"]
        hud = (HERE/"WLGFieldHUD.h").read_text(encoding="utf-8")
        state = hud[hud.index("struct FWLGMillTask"):hud.index("    struct FFieldPainter")]
        run('#include "' + (HERE/'WLGFieldKit.h').as_posix() + '"\n' +
            '#include "' + (HERE/'WLGPrologue.h').as_posix() + '"\n' +
            '#include <cassert>\nnamespace FMath { double Max(double x,double y){return x>y?x:y;} }\n'
            + state + r"""
};
int main(){
    FWLGFieldHUD h;
    FWLGFieldKit k;
    FWLGPrologue flow;
    flow.Beat=FWLGPrologue::EBeat::Free;
    auto tick=[&](){return h.Tick(flow,k,1./60.,false,false,false,false,true);};
    k.Net=k.HasNet=true;
    for(int i=0;i<500;++i) assert(!tick() && h.Voice==0.);
    h.HasClimbed=true;
    tick();
    assert(h.Changed==0. && h.JustDone==1);
    for(int i=0;i<80;i++) tick();
    assert(h.Changed>1.05);
    k.Target=38; k.Red=true;
    int count=0;
    for(int i=0;i<2400;++i) if(tick()){
        assert(h.Line==count%8 && h.Voice>2.);
        ++count;
    }
    assert(count>=8 && h.GoldLine==0);
    k.Choice=FWLGFieldKit::EChoice::Free;
    assert(!tick() && h.Voice==0.);
    k.Finish(true);
    assert(!tick() && k.Stored==0);
    k.Red=false; k.Target=7;
    for(int i=0;i<48;++i) tick();
    assert(h.Line==0 && h.GoldLine==1 && h.Voice>0.);
    assert(h.RedLine==count%8);
}
""")

    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_shoulder_and_map_boundary(self):
        run = runpy.run_path(str(HERE/"test_hands.py"))["run_cpp"]
        run('#include "' + (HERE/'WLGForestLimits.h').as_posix() + '"\n' + r"""
#include <cassert>
#include <initializer_list>
int main() {
    for(double dt : {1./24,1./60,1./120}) {
        FWLGTowPace team;
        for(int i=0;i<100;++i) assert(team.Step(460+i%30,dt)==0.);
        double gap=670.;
        for(int i=0;i<5/dt;++i) {
            const double move=team.Step(gap,dt);
            assert(move>=0. && move<=665.*dt);
            gap-=move;
        }
        assert(gap>=370. && gap<=371. && team.Direction==0);
        assert(team.Step(-100.,dt)==0. && team.Step(-670.,dt)<0.);
        assert(team.Step(20.,dt)==0.);
    }
    FWLGForestLimits map;
    assert(map.Follows(800.*800.,false));
    assert(map.Follows(1000.*1000.,true));
    assert(!map.Follows(1000.*1000.,false));
    assert(!map.Follows(1110.*1110.,true));
    assert(!map.AtEdge(-13100.,-4900.,9.) && !map.AtEdge(17000.,4500.,9.));
    assert(!map.AtEdge(4000.,11000.,9.));
    // The trigger is relative to the local stretch of trail, even if the
    // parked sled is still on the other side of the lake.
    assert(!map.HalfwayToEdge(-16149.,-4900.,-13100.,-4900.));
    assert( map.HalfwayToEdge(-16150.,-4900.,-13100.,-4900.));
    assert(!map.HalfwayToEdge(8100.,10249.,8100.,4500.));
    assert( map.HalfwayToEdge(8100.,10250.,8100.,4500.));
    assert(!map.HalfwayToEdge(8100.,-5749.,8100.,4500.));
    assert( map.HalfwayToEdge(8100.,-5750.,8100.,4500.));
    assert(!map.HalfwayToEdge(15399.,4500.,11600.,4500.));
    assert( map.HalfwayToEdge(15400.,4500.,11600.,4500.));
    // A diagonal exit hits the first side, including on translated snow.
    FWLGForestLimits shifted{1000.,21000.,-3000.,9000.};
    assert(!shifted.HalfwayToEdge(16999.,5999.,14000.,3000.));
    assert( shifted.HalfwayToEdge(17000.,6000.,14000.,3000.));
    assert(!shifted.HalfwayToEdge(14000.,3000.,14000.,3000.));
    for (double s=-1.;s<=1.;s+=2.) {
        assert(!map.AtEdge(s*18200.,0.,9.));
        assert(map.AtEdge(s*18400.,0.,9.));
        assert(!map.AtEdge(0.,s*15000.,9.));
        assert(map.AtEdge(0.,s*15200.,9.));
        assert(!map.AtEdge(0.,s*15990.,0.));
    }
}
""")

    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_equipment_catching_and_release(self):
        run = runpy.run_path(str(HERE/"test_hands.py"))["run_cpp"]
        run('#include "' + (HERE/'WLGFieldKit.h').as_posix() + '"\n' + r"""
#include <cassert>
#include <initializer_list>
using Bag=FWLGFieldKit;
using Keys=Bag::FInput;
int main() {
 for (int fps:{30,60,120}) {
    Bag b;
    double dt=1./fps;
    auto frame=[&](Keys k={},bool control=true){
        b.Tick(dt,true,true,control,k);
        b.StartStroke(true);
    };
    auto wait=[&](double n){for (int i=0;i<fps*n;++i) frame();};
    b.Tick(dt,false,false,true,{.Net=true,.Radio=true,.Swing=true});
    assert(!b.ShowRadio() && !b.ShowNet() && !b.Pending);
    frame();
    assert(b.ShowNet() && b.ShowRadio());
    wait(2.2);
    assert(!b.ShowNet() && !b.ShowRadio());
    frame({.Net=true});
    assert(b.ShowNet() && !b.ShowRadio());
    frame({.Radio=true});
    assert(b.ShowNet() && b.ShowRadio());
    b.Lowered=true;
    frame({.Stow=true,.Bag=true,.Swing=true,.Inspect=true});
    assert(!b.ShowNet() && !b.ShowRadio() && !b.Inspect && !b.Open);
    assert(b.Net && b.Radio && !b.Stroke && !b.Pending);
    b.Lowered=false;
    frame();
    assert(b.ShowNet() && b.ShowRadio());
    frame({.Stow=true});
    frame({.Inspect=true});
    assert(!b.ShowNet() && b.ShowRadio());
    frame();
    assert(!b.ShowRadio());
    frame({.Net=true,.Radio=true,.Bag=true},false);
    assert(!b.ShowNet() && !b.ShowRadio() && !b.Open);
    b.BlockSwing=true;
    frame({.Swing=true});
    assert(!b.Pending && !b.Stroke);
    b.BlockSwing=false;
    auto sweep=[&](){
        frame({.Swing=true});
        assert(b.Stroke && !b.Window());
        wait(.22);
        assert(b.Window() && b.ShowNet());
    };
    auto decide=[&](bool keep){
        wait(.8);
        assert(b.Deciding() && !b.ShowNet() && !b.ShowRadio());
        frame({.Decide=true,.Mouse=55.});
        assert(b.Deciding());
        frame();
        assert(b.Drag==0.);
        for(int i=0;i<fps*.24;++i) frame({.Decide=true,.Mouse=keep?-11.:11.});
        assert(b.Choice==(keep?Bag::EChoice::Jar:Bag::EChoice::Free));
        wait(b.Labelling()?.90:1.);
        if (b.Labelling()){
            assert(!b.Done() && b.Stored==0 && b.Sticker()==0. && b.Ink()==0.);
            wait(.80);
            assert(b.Sticker()==1. && b.Ink()==0.);
            wait(.85);
            assert(b.Ink()>0. && b.Ink()<1.);
            wait(1.05);
            assert(!b.Done() && b.Ink()==1.);
            wait(1.2);
        }
        assert(b.Done());
        b.Finish(true);
    };
    sweep();
    assert(!b.Catch(9,false,.01) && b.Window());
    assert(b.Catch(32,true,1.));
    decide(false);
    assert(b.Stored==0 && b.Ink()==0. && b.Sticker()==0. && b.Successes==0);
    assert(b.HandledRed);
    auto released=b;
    sweep();
    assert(b.Catch(9,false,.01) && !b.CanStore());
    wait(.8);
    for(int i=0;i<fps*.36;++i) frame({.Decide=true,.Mouse=-15.});
    assert(b.Deciding() && !b.Labelling());
    frame();
    decide(false);
    b=released;
    sweep();
    assert(b.Catch(32,true,1.));
    decide(true);
    assert(b.Stored==1 && b.Ink()==1. && b.Sticker()==1. && b.Reds==1);
    double previous=2.;
    for(int i=0;i<5;++i){
        sweep();
        assert(b.Chance(false)<previous);
        previous=b.Chance(false);
        assert(b.Catch(i,false,.01));
        assert(!b.Catch(i+1,true,0.));
        decide(false);
    }
    sweep();
    assert(!b.Catch(5,false,0.) && !b.Window());
    assert(!b.Catch(6,true,0.));
    wait(1.);
    sweep();
    assert(b.Catch(32,true,1.));
    decide(true);
    assert(b.Stored==2 && b.Reds==2 && b.Successes==5);
    sweep();
    assert(b.Catch(33,true,1.));
    b.Finish(false);
    assert(b.Stored==2 && !b.Busy() && !b.ShowNet());

    // A press shakes the jar once. Looking at the catch never changes it.
    auto jar=[&](Keys keys,bool control=true){
        keys.CanJar=true;
        b.Tick(dt,true,true,control,keys);
        b.MoveJar(dt,true);
    };
    int shakes=0;
    for (int j=0;j<2;++j) {
        double previous=b.ShakePhase;
        for (int i=0;i<2/dt;++i) {
            jar({.Jar=i==0});
            assert(b.ShowJar() && !b.ShowNet() && !b.ShowRadio());
            if (previous>b.ShakePhase) ++shakes;
            previous=b.ShakePhase;
        }
        assert(b.ShakePhase==1. && b.JarLift==1. && shakes==j+1);
    }
    jar({.Radio=true});
    assert(!b.ShowJar() && b.ShowRadio());
    jar({.Jar=true});
    jar({},false);
    assert(b.JarLift==0. && !b.ShowJar() && b.Stored==2 && b.Reds==2);
 }
}
""")

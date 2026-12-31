"""Replay the actual hunt and mill dialogue state machines without a world."""
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
WINTER = HERE if (HERE / 'test_hunt.py').exists() else HERE.parents[2] / 'Gameplay/Winter'

PROGRAM = r"""
#include "WLGHunt.h"
#include "WLGMillLock.h"
#include <cassert>
#include <initializer_list>
#include <cmath>

void ranger(float dt, bool cuts, int first){
    using S=FWLGHunt::S;
    using I=FWLGHunt::FInput;
    FWLGHunt q;
    q.Begin();
    assert(!q.Dialogue());
    for(int i=0;i<1000 && q.Step==S::Approach;++i) q.Tick(dt,{.Cut=cuts});
    assert(q.Step==S::Hello && q.Dialogue());
    // Fast-forward a single word, not the camera. A held key cannot also
    // answer the first question, even with a long camera still running.
    q.Tick(dt,{.Cut=cuts,.Use=true,.Advance=true});
    assert(q.Step==S::Choose && !q.Dialogue() && q.Asked==0);
    q.Tick(dt,{.Cut=cuts,.Use=true}); assert(q.Asked==0);
    q.Tick(dt,{.Cut=cuts});
    q.Tick(dt,{.Cut=cuts,.Click=first});
    assert(q.Line()==first+1 && q.Asked==(1<<first));
    q.Tick(dt,{.Cut=cuts,.Advance=true});
    assert(q.Step==S::Choose && q.Dialogue() && q.Selected==1-first);
    q.Tick(dt,{.Use=true,.Advance=true});
    assert(q.Step==S::Choose && !q.Dialogue() && q.Asked==(1<<first));
    q.Tick(dt,{.Use=true}); assert(q.Step==S::Choose);
    q.Tick(dt,{}); q.Tick(dt,{.Use=true});
    assert(q.Line()==2-first && q.Asked==3);
    for(auto step:{S::Warning,S::Deal,S::Instructions,S::ReturnView}){
        assert(q.Dialogue()); q.Tick(dt,{.Advance=true}); assert(q.Step==step && !q.Age);
    }
    if(cuts) for(int i=0;i<100;++i){
        q.Tick(dt,{.Cut=true,.Advance=true});
        assert(q.Step==S::ReturnView && !q.Age && !q.RedVisit());
    }
    // Repeated Space or held E cannot skip a camera or a hand-off, or
    // accidentally answer the guest before his first line has started.
    for(auto next:{S::Gift,S::TurnToRed,S::FlyIn,S::Question}){
        const auto start=q.Step;
        const float minimum=start==S::ReturnView ? q.ReturnSeconds : start==S::Gift ? q.GiftSeconds :
                            start==S::TurnToRed ? q.TurnSeconds : q.FlySeconds;
        int frames=0;
        while(q.Step==start && ++frames<500){
            assert(q.Presenting() && !q.Dialogue() && !q.CanCatch());
            assert(q.RedVisit()==(start==S::TurnToRed || start==S::FlyIn));
            q.Tick(dt,{.Use=true,.CaughtRed=true,.Advance=true});
        }
        assert(q.Step==next && frames*dt>=minimum-.001f && !q.Age);
    }
    for(auto step:{S::Yes,S::Invite,S::Lead}){
        assert(q.Dialogue()); q.Tick(dt,{.Advance=true}); assert(q.Step==step);
    }
    assert(!q.Dialogue() && q.Calls==0);
}

void lock(double dt){
    FWLGMillLock a,b;
    using Phase=FWLGMillLock::EPhase;
    a.Tick(dt,true,false,false,0.,false);
    b.Tick(dt,true,false,false,0.,false);
    int voices=0;
    for(int i=0;i<5000 && !a.Offer();++i){
        const bool skip=a.Caption()>=0;
        const auto ea=a.Tick(dt,false,false,false,.11,true,skip);
        const auto eb=b.Tick(dt,false,false,false,.11,true);
        assert(a.Time==b.Time && a.Cycle==b.Cycle && a.Axis==b.Axis && a.Turn==b.Turn);
        assert(a.Phase==Phase::Denis && a.Broken==b.Broken && a.Offer()==b.Offer());
        assert(ea.Snap==eb.Snap && ea.Offered==eb.Offered && !ea.HandOff);
        if(ea.Voice>=0){
            assert(ea.Voice==voices++ && a.Caption()==ea.Voice);
            if(voices>1) assert(skip);
        } else if(skip)assert(voices==4 && a.Caption()==-1);
    }
    assert(voices==4 && a.Offer() && a.Time>=16.-1.e-6);
    // Aborting a partially completed attempt cannot replay its protest.
    FWLGMillLock l;
    l.Tick(dt,true,false,false,0.,false);
    for(int i=0;i<1000 && l.Caption()<0;++i) l.Tick(dt,false,false,false,0.,false);
    assert(l.Caption()==0);
    assert(l.Tick(dt,false,true,false,0.,false).Cancel && l.Caption()==-1);
    l.Tick(dt,true,false,false,0.,false);
    assert(l.Caption()==-1);
    int expected=1;
    for(int i=0;i<1500 && !l.Offer();++i){
        const auto event=l.Tick(dt,false,false,false,0.,false);
        if(event.Voice>=0)assert(event.Voice==expected++);
    }
    assert(expected==4);
}

int main(){
    for(int fps:{15,23,30,60,120,144}){
        for(bool cuts:{false,true})for(int first:{0,1})ranger(1.f/fps,cuts,first);
        lock(1./fps);
    }
}
"""

class DialogueAdvanceTest(unittest.TestCase):
    def test_ranger_choices_and_lock_clock(self):
        compile_cpp = runpy.run_path(str(WINTER/'test_hunt.py'))['compile_cpp']
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('WLGHunt.h', 'WLGMillLock.h'):
                (root/name).write_bytes((HERE/name).read_bytes())
            source = root/'advance.cpp'
            exe = root/('advance.exe' if os.name == 'nt' else 'advance')
            source.write_text(PROGRAM,encoding='utf-8')
            compile_cpp(source,exe)
            subprocess.run([exe],check=True,cwd=root)


if __name__ == '__main__':
    unittest.main()

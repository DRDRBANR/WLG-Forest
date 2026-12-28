"""Check the downhill cut with the same clock and mission transitions as Play."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from test_hunt import compile_cpp

PROGRAM = r"""
#include "WLGHunt.h"
#include "WLGSledRun.h"
#include <cassert>
#include <cmath>

int main() {
    using S=FWLGHunt::S;
    FWLGSledRun jump;
    jump.Time=jump.Takeoff;
    assert(jump.Height()==0. && jump.Tuck()==0.);
    jump.Time=(jump.Takeoff+jump.Landing)*.5;
    assert(std::abs(jump.Height()-78.4)<1e-6 && jump.Tuck()==0.);
    jump.Time=jump.Takeoff+(jump.Landing-jump.Takeoff)*.66;
    assert(jump.Tuck()==0. && jump.Height()>60.);
    jump.Time=jump.Takeoff+(jump.Landing-jump.Takeoff)*.85;
    assert(jump.Tuck()>.5 && jump.Tuck()<.65);
    jump.Time=jump.Landing+.15;
    assert(jump.Settle()>.99);
    jump.Assisted=true;
    assert(jump.Settle()==0.);
    for (int fps : {5, 15, 24, 30, 60, 120, 240}) for (bool assisted : {false,true}) {
        FWLGHunt quest;
        quest.To(assisted ? S::Carry : S::Chase);
        FWLGHunt::FInput input;
        input.AtSled = !assisted;
        input.Landed = assisted;
        input.Board = true;
        quest.Tick(.02f,input);
        assert(quest.Step==S::Ride && quest.Active() && !quest.Pursuit());
        FWLGSledRun ride;
        ride.Assisted=assisted;
        assert(ride.Height()==0. && ride.Speed()==0. && ride.Progress()==0.);
        double previous=0., top=0., stance=0., step=0., view=0.;
        int bursts=0;
        for(int frame=0; ride.Time<ride.End; ++frame) {
            assert(frame<(fps<10 ? 10 : fps)*(ride.End+1.));
            const double dt=1./fps;
            const double gap=ride.Time<1. ? 3200. : ride.Time<4. ? 923. : 1080.;
            if (ride.Advance(dt,gap)) { assert(ride.Time>=4.); ++bursts; }
            assert(ride.Speed()>=0. && ride.Speed()<=1.);
            assert(ride.Progress()+1e-10>=previous && ride.Progress()<=1.);
            assert(ride.Progress()-previous<=dt*.24+1e-8);
            previous=ride.Progress();
            if (ride.Time<ride.Launch) assert(previous==0.);
            if (ride.Time>=ride.Landing) assert(ride.Height()==0. && ride.Tuck()==1.);
            if (ride.Time<=ride.Stop) assert(ride.Stand()==0. && ride.SideStep()==0. && ride.FirstPerson()==0.);
            if (ride.SideStep()>0.) assert(ride.Stand()>.7 && ride.Speed()==0.);
            if (ride.FirstPerson()>0.) assert(ride.Stand()==1. && ride.SideStep()>.45);
            if (ride.FirstPerson()==1.) assert(ride.Turn()==1. && ride.StepDown()==1.);
            assert(ride.Stand()>=stance && ride.SideStep()>=step && ride.FirstPerson()>=view);
            stance=ride.Stand(); step=ride.SideStep(); view=ride.FirstPerson();
            if (ride.Height()>top) top=ride.Height();
            quest.Tick(float(dt),input);
            assert(quest.Step==S::Ride);
        }
        assert(assisted ? top==0. : top>77. && top<78.401);
        assert(stance==1. && step==1. && view==1.);
        assert(bursts==1 && ride.Air>2. && ride.Speed()<1e-9);
        assert(std::abs(ride.Progress()-1.)<1e-9);
        input.Stopped=true;
        quest.Tick(.02f,input);
        assert(!quest.Active() && quest.Step==S::Safe);
        for (int i=0;i<30;++i) quest.Tick(.1f,input);
        assert(quest.Step==S::Done);
    }
    FWLGSledRun stuck;
    for (int i=0;i<90;++i) assert(!stuck.Advance(.1,1049.));
    assert(stuck.Air<0.);
}
"""

class SledTest(unittest.TestCase):
    def test_sprint_rescue_and_gap(self):
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder)/"sled.cpp"
            exe = src.with_suffix(".exe")
            src.write_text("#include <initializer_list>\n" + PROGRAM, encoding="utf-8")
            compile_cpp(src, exe)
            subprocess.run([exe], check=True)

if __name__ == "__main__":
    unittest.main()

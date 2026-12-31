"""Exercise the mill lock, handoff and quest state without an Unreal world."""
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent

PROGRAM = r"""
#include "WLGMillLock.h"
#include <cassert>
#include <cmath>
#include <initializer_list>

using Lock = FWLGMillLock;
using Phase = Lock::EPhase;

bool quiet(Lock::FEvents e) {
    return !e.Start && !e.Cancel && !e.Snap && !e.Offered && !e.HandOff &&
           !e.Slap && !e.Release && !e.End && e.Voice==-1;
}

void replay(int fps, int mode) {
    const double dt=1.f/fps;
    Lock lock;
    assert(quiet(lock.Tick(dt,false,false,true,1.,true)) && !lock.Active());
    assert(lock.Tick(dt,true,false,true,0.,false).Start);
    assert(lock.Phase==Phase::Denis && lock.Active() && !lock.Offer());
    constexpr double lines[]={2.10,3.04,4.08,5.06};
    int snaps=0, voices=0;
    auto at=[&](double mark) {
        assert(lock.Time>=mark-1.e-6 && lock.Time<mark+dt+1.e-6);
    };
    // Let ten attempts run. Even perfect alignment and repeated start or
    // premature handoff inputs cannot seat a pin or release the latch.
    for (int i=0;i<20*fps+1;++i) {
        double target=snaps%2 ? -.42 : .48;
        double shift=mode==0 ? 0. : mode==1 ? target-lock.Axis : (i%2 ? -3. : 3.);
        auto e=lock.Tick(dt,mode==2,false,snaps<8,shift,mode!=0);
        assert(!e.Start && !e.Cancel && !e.HandOff && !e.Slap && !e.Release && !e.End);
        assert(lock.Phase==Phase::Denis && lock.Active() && std::abs(lock.Axis)<=1.);
        if (e.Snap) {
            ++snaps;
            at(snaps*2.);
            assert(lock.Turn==0. && lock.Cycle<dt+1.e-6);
        }
        assert(e.Offered==(e.Snap && snaps==8));
        assert(lock.Offer()==(snaps>=8) && lock.Broken==snaps);
        if (mode==1 && lock.Cycle>.5) assert(lock.Turn>.99);
        if (e.Voice!=-1) {
            assert(voices<4 && e.Voice==voices);
            at(lines[voices++]);
        }
        int caption=(voices && lock.Time<=6.48) ? voices-1 : -1;
        assert(lock.Caption()==caption);
    }
    assert(snaps==10 && voices==4);
    auto handoff=lock.Tick(dt,false,false,true,0.,false);
    assert(handoff.HandOff && !handoff.Release && !handoff.Snap);
    assert(lock.Phase==Phase::Chat && lock.Time==0. && !lock.Offer());
    int broken=0, slap=0, release=0, end=0;
    constexpr double marks[]={1.68,2.95,4.07,5.08,6.00};
    int number=1;
    for (int i=0;i<11*fps;++i) {
        // All inputs are ignored during the cutscene, even cancel.
        auto e=lock.Tick(dt,true,true,true,-3.,true);
        assert(!e.Start && !e.Cancel && !e.HandOff && !e.Offered && e.Voice==-1);
        assert(lock.Caption()==-1 && !lock.Offer());
        if (e.Snap) {
            assert(!slap && broken<5 && !lock.HelperInFrame());
            at(marks[broken++]);
            assert(lock.ShownAttempt()==broken && lock.SinceSnap()<dt+1.e-6);
        }
        if (e.Slap) { ++slap; at(7.); assert(broken==5 && lock.HelperInFrame()); }
        if (e.Release) { ++release; at(8.70); assert(slap==1 && broken==5); }
        if (e.End) { ++end; at(9.74); assert(release==1); }
        assert(lock.ShownAttempt()>=number && lock.ShownAttempt()<=number+1);
        number=lock.ShownAttempt();
        assert(lock.ChatBroken==broken && lock.Active()==!end);
    }
    assert(number==5 && broken==5 && slap==1 && release==1 && end==1);
    lock.Leave();
    assert(lock.Phase==Phase::Done && quiet(lock.Tick(dt,true,false,true,0.,true)));
}

void cancel(int completed) {
    Lock lock;
    assert(lock.Tick(.1,true,false,false,0.,false).Start);
    for (int i=0;i<20*completed+8;++i)
        lock.Tick(.1,false,false,false,.1,true);
    assert(lock.Tick(.1,false,true,true,0.,false).Cancel);
    assert(!lock.Active() && !lock.Offer() && lock.Caption()==-1);
    assert(quiet(lock.Tick(30.,false,false,true,0.,false)));
    assert(lock.Tick(.1,true,false,false,0.,false).Start);
    assert(lock.Broken==completed && lock.Cycle==0. && lock.Turn==0. && lock.Axis==0.);
    assert(lock.Offer()==(completed>=8));
    if (completed==8) {
        assert(lock.Tick(.1,false,false,true,0.,false).HandOff);
        return;
    }
    for (int i=1;i<=20;++i) {
        auto e=lock.Tick(.1,false,false,false,0.,false);
        assert(e.Snap==(i==20));
        if (e.Offered) {
            assert(completed==7 && i==20);
            assert(lock.Tick(.1,false,false,true,0.,false).HandOff);
        }
    }
}

// Skip exactly one protest. The shot consumes Time and ChatBroken only.
void skipOne(int fps,int line) {
    Lock real, skip;
    bool skipped=false;
    for (int i=0;i<30*fps;++i) {
        const double dt=1./fps;
        const bool press=!skipped && skip.Caption()==line;
        const auto a=real.Tick(dt,true,false,true,0.,true);
        const auto b=skip.Tick(dt,true,false,true,0.,true,press);
        skipped|=press;
        if (press) assert(skip.Caption()==(line==3 ? -1 : line+1));
        assert(a.HandOff==b.HandOff && a.Snap==b.Snap && a.Slap==b.Slap && a.Release==b.Release);
        assert(real.Phase==skip.Phase && real.Time==skip.Time && real.ChatBroken==skip.ChatBroken);
        assert(real.Cycle==skip.Cycle && real.Turn==skip.Turn && real.Broken==skip.Broken);
    }
    assert(skipped && skip.Phase==Phase::Done);
}

int main() {
    static_assert(Lock::Tries==5 && Lock::LastSnap<Lock::Arrival && Lock::Arrival<Lock::Bonk);
    static_assert(Lock::Bonk<Lock::TakeOver && Lock::TakeOver<Lock::Unlock);
    static_assert(Lock::Finish-Lock::Unlock+Lock::MaxStep<1.34); // Mill::Slide
    for (int fps : {15,23,30,60,120,144}) {
        for (int mode : {0,1,2}) replay(fps,mode);
        for (int line=0;line<4;++line) skipOne(fps,line);
    }
    for (int completed : {0,1,2,3,7,8}) cancel(completed);
    Lock lock;
    lock.Tick(.01,true,false,false,0.,false);
    assert(quiet(lock.Tick(-1.,false,false,false,0.,false)) && lock.Time==0.);
    assert(quiet(lock.Tick(9.,false,false,false,0.,false)) && std::abs(lock.Time-.15)<1.e-7);
    // A hitch can land a protest and the second snap on the same frame.
    for (int i=0;i<38;++i) lock.Tick(.1,false,false,false,0.,false);
    auto both=lock.Tick(.14,false,false,false,0.,false);
    assert(both.Snap && both.Voice==2 && lock.Caption()==2);
}
"""


class MillLockTest(unittest.TestCase):
    def test_breaks_handoff_cancel_and_cutscene(self):
        compile_cpp = runpy.run_path(str(HERE/"test_hunt.py"))["compile_cpp"]
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/"mill_lock.cpp"
            exe = Path(tmp)/("mill_lock.exe" if os.name == "nt" else "mill_lock")
            source.write_text(PROGRAM, encoding="utf-8")
            compile_cpp(source, exe)
            subprocess.run([exe], cwd=tmp, check=True)

    def test_picks_gate_hud_and_standalone_mill(self):
        # Replay the production quest logic and lock call without UE rendering.
        mill = (HERE / 'WLGMill.h').read_text(encoding="utf-8")
        hud = (HERE / 'WLGFieldHUD.h').read_text(encoding="utf-8")
        logic = hud[hud.index('struct FWLGMillTask'):hud.index('struct FFieldPainter')]
        fields = mill[mill.index('enum class EStep'):mill.index('Step=EStep::Away;')+len('Step=EStep::Away;')]
        state = mill[mill.index('double Age='):mill.index('static UStaticMesh* Mesh')]
        tasks = mill[mill.index('void SetPicks('):mill.index('bool AtThreshold(')]
        # Feed the exact start condition passed to the UE scene into the pure model.
        start = re.search(r'Pick\.Tick\(\s*PC,\s*Pawn,\s*Dt,\s*([^,]+),\s*Pressed,', mill)
        self.assertIsNotNone(start)
        program = r"""
#include "WLGMillLock.h"
#include "WLGPrologue.h"
#include "WLGFieldKit.h"
#include <cassert>
struct FMath { static double Max(double a, double b) { return a>b ? a : b; } };
""" + logic + "};\nstruct Mill {\n" + fields + state + tasks + """
    FWLGMillLock Lock;
    void Press(bool Pressed=true, bool Focused=true) {
        Prompt=Focused;
        Lock.Tick(.016,""" + start.group(1) + """,false,false,0.,false);
    }
};
int main() {
    Mill m;
    FWLGFieldHUD hud;
    FWLGPrologue flow;
    FWLGFieldKit kit;
    flow.Beat=FWLGPrologue::EBeat::Free;
    using Page=FWLGFieldHUD::EPage;
    auto check=[&](Page page, int checks, bool picks) {
        hud.Tick(flow,kit,.016,false,false,false,false,false,m.Task());
        assert(hud.Page==page && hud.Checks==checks && hud.HasPicks==picks);
    };
    m.SetPicks(true,false,false,false);
    check(Page::Trail,0,false);
    m.SetPicks(true,false,true,false);
    check(Page::Cabin,0,false);
    m.SetPicks(true,false,true,true);
    check(Page::Cabin,1,false);
    m.SetPicks(true,false,false,false);
    check(Page::Cabin,0,false);
    m.Step=Mill::EStep::Locked;
    m.Press();
    assert(!m.Lock.Active() && !m.Lock.Broken);
    // Even when the player starts at the mill and has never seen the cabin.
    m=Mill{};
    m.Step=Mill::EStep::Locked;
    m.SetPicks(true,false,false,false);
    m.Press();
    check(Page::Cabin,0,false);
    assert(!m.Lock.Active());
    // A normal handoff updates the objective before entering the mill area.
    m=Mill{};
    m.SetPicks(true,true,true,true);
    check(Page::Mill,0,true);
    m.SetPicks(true,true,false,false);
    m.Step=Mill::EStep::Locked;
    m.Entered=true;
    m.Press(false,true);
    m.Press(true,false);
    assert(!m.Lock.Active());
    m.Press();
    assert(m.Lock.Active());
    check(Page::Mill,1,true);
    m.Step=Mill::EStep::Accessible;
    check(Page::Mill,3,true);
    m.Step=Mill::EStep::Taken;
    check(Page::Mill,7,true);
    m.Age=3.;
    check(Page::Escape,1,true);
    m=Mill{};
    m.SetPicks(false,false,false,false);
    m.Step=Mill::EStep::Locked;
    m.Press();
    assert(m.Lock.Active());
    check(Page::Mill,0,false);
}
"""
        compile_cpp = runpy.run_path(str(HERE/"test_hunt.py"))["compile_cpp"]
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/"picks.cpp"
            exe = Path(tmp)/("picks.exe" if os.name == "nt" else "picks")
            source.write_text(program, encoding="utf-8")
            compile_cpp(source, exe)
            subprocess.run([exe], cwd=tmp, check=True)


if __name__ == "__main__":
    unittest.main()

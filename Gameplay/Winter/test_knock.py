"""Exercise the actual input, contacts and subtitle timeline in C++."""
from pathlib import Path
import math
import os
import runpy
import subprocess
import tempfile
import unittest

HERE = Path(__file__).parent
CPP = r"""
#include "WLGKnock.h"
#include <cassert>
#include <initializer_list>
#include <cmath>

void play(int fps,bool fast)
{
    double dt=1./fps;
    FWLGKnock k;
    int hits=0, opens=0, keys=0, voice=0, ends=0, fades=0;
    for (int i=0;i<24*fps;++i) {
        const int interval=fast ? 2 : fps;
        const bool press=i==0 || i==interval || i==2*interval;
        auto event=k.Tick(dt,true,!k.Playing(),press,press);
        if (event.Knock) {
            assert(event.Knock==++hits);
            assert(k.Contact()>.20);
            assert(k.Playing()==(hits==3));
        }
        assert(k.Angle()>=0. && k.Angle()<=68.);
        if (hits<3) assert(k.Angle()==0. && !k.Given && k.Caption()==-1);
        if (event.Open) { assert(hits==3 && !k.Given); ++opens; }
        if (event.Line>=0) {
            assert(opens==1 && event.Line==voice++);
            assert(k.Caption()==event.Line && k.Angle()>65.);
        }
        if (event.Keys) {
            assert(k.Given && voice==3 && k.Caption()==2);
            assert(k.Grasp()>.90 && k.Angle()>65.);
            ++keys;
        }
        if (event.Fade) ++fades;
        if (event.Finish) { assert(k.Done && !k.Playing() && k.Angle()==0.); ++ends; }
    }
    assert(hits==3 && opens==1 && voice==4 && keys==1 && ends==1 && fades==1);
    assert(k.Done && k.Given && !k.Prompt);
    for (int i=0;i<fps*3;++i) assert(!k.Tick(dt,true,true,i%2,i%2).Knock);
}
int main()
{
    for (int fps:{10,15,24,30,60,120,144,240}) {
        play(fps,true); play(fps,false);
        const double dt=1./fps;
        FWLGKnock k;
        for (int i=0;i<fps;++i) k.Tick(dt,false,true,true,true);
        for (int i=0;i<fps;++i) k.Tick(dt,true,true,true,true);
        assert(k.Hits==0 && k.Prompt);
        k.Tick(dt,true,true,false,false);
        for(int i=0;i<fps*3;++i) k.Tick(dt,true,true,true,true);
        assert(k.Hits==1 && !k.Playing());
        k.Tick(dt,false,false,false,false);
        assert(!k.Hits && !k.Prompt);
        for (int i=0;i<fps;++i) k.Tick(dt,true,false,i%2,i%2);
        assert(!k.Hits);
        k.Tick(dt,true,true,false,false);
        for (int i=0;i<fps*3;++i) k.Tick(dt,true,true,false,i%fps==0);
        assert(k.Playing());
        k.Interrupt();
        assert(!k.Given && !k.Done && !k.Playing());
        k.Given=true; k.Interrupt();
        assert(k.Done && k.Given && !k.Playing());
    }
}
"""


class KnockTest(unittest.TestCase):
    def test_press_and_release(self):
        compile_cpp = runpy.run_path(str(HERE/'test_hunt.py'))['compile_cpp']
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'knock.cpp'
            path.write_text(CPP, encoding='utf-8')
            exe = Path(temp)/('knock.exe' if os.name == 'nt' else 'knock')
            compile_cpp(path, exe)
            subprocess.run([exe], cwd=temp, check=True, timeout=15)

    def test_hinged_door(self):
        # The furthest point of the leaf cannot reach Denis after his swept step.
        room = (HERE/'WLGCabin.h').read_text(encoding='utf-8')
        self.assertIn('Stop->SetupAttachment(Leaf)',room)
        self.assertIn('{-228.,201.6,0.}',room)
        self.assertIn('{-3.,-70.2,106.}',room)
        self.assertIn('{4.5,70.5,103.5}',room)
        for degrees in range(69):
            a=math.radians(degrees)
            x,y=189*math.cos(a)-123.6*math.sin(a)+3,-189*math.sin(a)-123.6*math.cos(a)+70.2
            self.assertGreater(math.hypot(max(0,abs(x)-4.5),max(0,abs(y)-70.5)),42)

    def test_story_owns_one_gift(self):
        scene=(HERE/'WLGJuiceScene.h').read_text(encoding='utf-8')
        story=(HERE/'WLGWinter.h').read_text(encoding='utf-8')
        self.assertIn('Я сейчас сделаю свои магические дела и приду.',scene)
        self.assertIn('Mill.SetPicks(Cabin.Ready(),Visit.Given',story)
        self.assertIn('Mill.NeedsPicks()',story)
        self.assertIn('Cabin.Draw(Canvas)',story)
        self.assertIn('Entrance.TakePicks(Cabin.HandleGrip(),Visit.Grasp(),Dt)',story)
        self.assertNotIn('TeleportTo',scene)
        self.assertIn('if (Event.Knock==3) Lock(PC,Pawn,P)',scene)
        self.assertIn('PC->SetIgnoreMoveInput(false)',scene)
        self.assertIn('PC->SetIgnoreLookInput(false)',scene)


if __name__ == '__main__':
    unittest.main()

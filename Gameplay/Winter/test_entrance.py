"""Run the same prologue state machine that ships in the Temporal plugin."""
import runpy
import math
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


class EntranceTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "requires C++20")
    def test_idle_held_keys_crossing_and_gaze(self):
        code = r"""
#include "WLGPrologue.h"
#include <cassert>
#include <initializer_list>
using B = FWLGPrologue::EBeat;
using L = FWLGPrologue::ELine;
int main() {
    for (int fps : {5, 15, 20, 30, 60, 144, 240}) {
        FWLGPrologue p;
        int lines[8]{}, answered=0;
        auto tick = [&](bool use=false, bool near=false, bool cross=false, bool look=false) {
            auto last = p.Line();
            bool reply = p.Answer;
            p.Tick(1.f/fps,{use,near,cross,look});
            if (p.Line()!=last && p.Line()!=L::None) ++lines[int(p.Line())];
            if (reply!=p.Answer) ++answered;
            if (p.Inside()) assert(!p.VisibleRack());
            if (!p.Inside()) assert(p.HasRadio);
        };
        auto wait = [&](B b) {
            for(int i=0; p.Beat!=b && i<fps*30; ++i) tick();
            assert(p.Beat==b);
        };
        auto tap = [&]{tick(); tick(true,true);};
        // Compiling shaders and holding use from the previous window cannot skip the opening.
        p.Tick(14.f,{true,true,true,true});
        assert(p.Hold() && p.Beat==B::Loft && p.T<=.101f);
        for(int i=0; i<fps*16; ++i) tick(true,true,true,true);
        assert(p.Beat==B::Basket && !p.Hold());
        tick(); tick(true); tick(true,true);
        assert(p.Beat==B::Basket);
        tap(); assert(p.Beat==B::Splinter && p.Hold());
        wait(B::Desk);
        tick(true,false); assert(!p.PlayingShot());
        tap(); assert(p.PlayingShot() && p.Hold());
        for(int i=0; i<fps*30 && !p.Answer; ++i) tick(true,true);
        assert(p.Answer && p.PlayingShot() && p.T>=4.15f && p.T<4.26f);
        for(int i=0; i<fps*20; ++i) tick(true,true);
        assert(answered==1 && p.Beat==B::Radio && !p.HasRadio && !p.Hold());
        tap(); assert(p.HasRadio && p.Beat==B::Door);
        for(int i=0; i<fps*4; ++i) tick(true,true,true);
        assert(p.Beat==B::Door);
        tap(); assert(p.Beat==B::Opening && p.Hold());
        wait(B::Crossing);
        for(int i=0; i<fps*5; ++i) tick(false,true,false,true);
        assert(p.Inside() && !p.Hold());
        tick(false,false,true);
        assert(p.Beat==B::ReturnLook && p.Hold() && !p.Inside());
        while (p.Beat==B::ReturnLook) {
            assert(p.VisibleRack()==(p.T>=3.65f));
            assert(p.Line()==L::None);
            tick(false,false,true,true);
        }
        assert(!p.Hold() && p.Beat==B::Notice && p.VisibleRack());
        for(int i=0; i<fps*2; ++i) {
            tick(false,false,false,true); tick();
            assert(p.Beat==B::Notice && p.Focus==0.f);
        }
        for(int i=0; i<fps*2 && p.Beat==B::Notice; ++i) tick(false,false,false,true);
        assert(p.Line()==L::Found && p.Beat==B::Shirt);
        tap();
        for(int i=0; i<fps*13; ++i) tick(true,true);
        assert(p.Beat==B::Shirt && !p.HasNet);
        tap(); assert(p.Beat==B::Net && !p.HasNet);
        for(int i=0; i<fps*2; ++i) tick(true,true);
        assert(!p.HasNet);
        tap(); assert(p.Beat==B::Equipped && p.HasNet && p.HasRadio);
        wait(B::Free);
        for(int i=0; i<fps*10; ++i) tick(true,true,true,true);
        assert(!p.Active() && !p.Hold() && answered==1);
        for(int i=1;i<=7;++i) assert(lines[i]==1);
    }
}
"""
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'entry'
            subprocess.run(['clang++','-std=c++20','-I',HERE,'-x','c++','-','-o',path],
                           text=True,input=code,check=True)
            subprocess.run([path],check=True,cwd=temp)

    def test_portal_and_dryer_framing(self):
        doc = runpy.run_path(str(HERE/'build_story.py'))['layout']()
        portal = doc['waypoints']['portal']
        heading = math.radians(portal['yaw']+63.)
        eye = [val+2.4*d for val,d in zip(portal['p'],(math.cos(heading),math.sin(heading)))]
        dx,dy = [val-start for val,start in zip(doc['props']['dryer']['p'],eye)]
        self.assertTrue(3.<math.hypot(dx,dy)<8.5)
        offset = math.remainder(math.degrees(math.atan2(dy,dx)-heading),360.)
        self.assertTrue(-120.<offset<-90.)
        self.assertGreater(180.+offset,60.)
        self.assertLess(math.degrees(math.atan(1.62/2.1)),42.)

    def test_staging(self):
        plugin = (HERE / 'WLGWinter.h').read_text(encoding='utf-8')
        self.assertNotIn('Play(Event(TEXT("intro")))', plugin)
        self.assertIn('Entrance.RestoreHouse()',plugin)
        self.assertIn('Entrance.Present(',plugin)
        source = (HERE / 'WLGEntrance.h').read_text(encoding='utf-8')
        self.assertIn('Flow.VisibleRack()',source)
        self.assertIn('!World->LineTraceTestByChannel',source)
        self.assertIn('Foley.Murmur',source)
        self.assertEqual(source.count('Foley.Glass(World)'),2)
        self.assertIn('Portal.Transfer(',source)
        self.assertIn('Ах, вот где она!',source)
        self.assertIn('WLG_Story',source)

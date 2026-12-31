"""Compile the game's FWLGHunt and replay controller inputs at different frame rates."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


def compile_cpp(source, exe):
    """Compile a standalone C++20 test in its temporary directory, including Winter headers."""
    source, exe = Path(source).resolve(), Path(exe).resolve()
    env = os.environ.copy()
    cl = shutil.which("cl") if os.name == "nt" else None
    if os.name == "nt" and not (cl and env.get("INCLUDE") and env.get("LIB")):
        # A normal PowerShell session on the game PC has no developer-shell environment.
        pf = Path(env.get("ProgramFiles(x86)", "C:/Program Files (x86)"))
        tools = pf/"Microsoft Visual Studio/2022/BuildTools/VC/Tools/MSVC"
        sdk = pf/"Windows Kits/10"
        compilers = sorted(tools.glob("*/bin/Hostx64/x64/cl.exe"))
        kits = sorted((sdk/"Include").glob("*/ucrt/stdio.h"))
        if compilers and kits:
            cl = compilers[-1]
            vc, version = cl.parents[3], kits[-1].parents[1].name
            inc, lib = sdk/"Include"/version, sdk/"Lib"/version
            env["PATH"] = str(cl.parent) + os.pathsep + env["PATH"]
            env["INCLUDE"] = os.pathsep.join(map(str, [vc/"include", inc/"ucrt", inc/"shared", inc/"um"]))
            env["LIB"] = os.pathsep.join(map(str, [vc/"lib/x64", lib/"ucrt/x64", lib/"um/x64"]))
    if cl:
        cmd = [cl, "/nologo", "/utf-8", "/EHsc", "/std:c++20", "/I"+str(HERE),
               source, "/Fe:"+str(exe)]
    elif clang := shutil.which("clang++"):
        cmd = [clang, "-std=c++20", "-I", HERE, source, "-o", exe]
    else:
        raise unittest.SkipTest("requires clang++ or MSVC with the Windows SDK")
    subprocess.run(cmd, check=True, cwd=exe.parent, env=env)


PROGRAM = r"""
using TCHAR = char;
#define TEXT(x) x
#include "WLGHuntPanel.h"
#include <string>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>

using S = FWLGHunt::S;
using Input = FWLGHunt::FInput;

static void check(bool passed, const char* expr, int line) {
    if (!passed) {
        std::fprintf(stderr, "Hunt test line %d failed: %s\n", line, expr);
        std::exit(1);
    }
}
#define CHECK(expr) check((expr), #expr, __LINE__)

static void run(int fps, bool cut, int first, bool mouse) {
    std::printf("fps=%d cut=%d first=%d mouse=%d\n", fps, cut, first, mouse);
    const float dt = 1.f / fps;
    FWLGHunt h;
    auto tick = [&](Input in = {}) { h.Tick(dt, in); };
    auto press = [&](Input in) { tick(); tick(in); };
    auto stay = [&](int frames, Input in) {
        const auto step = h.Step;
        for (int i=0; i<frames; ++i) {
            tick(in);
            CHECK(h.Step==step);
        }
    };
    auto timed = [&](S next, float seconds, Input in) {
        const S from = h.Step;
        int frames = 0;
        while (h.Step==from && frames<fps*10) { tick(in); ++frames; }
        CHECK(h.Step==next);
        CHECK(frames*dt>=seconds-.001f && frames*dt<=seconds+dt+.001f);
    };
    const Input use{.Use=true};
    const Input held{.AtSled=true, .Use=true};
    auto numeric = [](int n) { return Input{.First=n==0,.Second=n==1}; };
    auto choose = [&](int n) { return mouse ? Input{.Click=n} : numeric(n); };

    // Nothing advances during a preview unless gameplay explicitly begins.
    stay(fps,held);
    CHECK(h.Step==S::Waiting && !h.Active() && h.Age==0.f);
    h.Begin();
    CHECK(h.Talking() && h.Active() && h.Line()==-1);
    h.Tick(0.f,{});
    h.Tick(-dt,{});
    CHECK(h.Step==S::Approach && h.Age==0.f);
    if (cut) {
        const Input film{.Cut=true,.Use=true};
        timed(S::Hello,2.85f,film);
        CHECK(h.Line()==0);
        stay(fps*5,film);  // A paused or long camera shot cannot expose the menu.
        tick(use);
    } else {
        tick(use);
        CHECK(h.Step==S::Hello && h.Line()==0);
        timed(S::Choose,3.15f,use);
    }
    CHECK(h.Step==S::Choose && h.Line()==-1 && h.Asked==0);
    stay(fps,use); // held throughout the cut and greeting
    CHECK(!h.Available(-1) && !h.Available(2));
    press({.Click=2});
    CHECK(h.Asked==0 && h.Step==S::Choose);
    tick({.Point=1});
    CHECK(h.Selected==1);
    tick({.Move=true});
    stay(fps,{.Move=true});
    CHECK(h.Selected==0 && h.Asked==0);
    // A real click or a number key overrides the last hovered option.
    tick({.Point=1-first});
    tick(choose(first));
    CHECK(h.Line()==first+1 && h.Asked==(1<<first));
    CHECK(!h.Available(first) && h.Available(1-first) && h.Selected==1-first);
    timed(S::Choose,first==0 ? 3.55f : 5.9f,choose(first));
    stay(fps,choose(1-first)); // no release, even if the pointer crossed the other row
    press(numeric(first));
    press({.Click=first});
    press({.Point=first,.Click=first});
    press({.Move=true});
    CHECK(h.Step==S::Choose && h.Asked==(1<<first) && h.Selected==1-first);
    press(mouse ? Input{.Click=1-first} : use);
    CHECK(h.Asked==3 && !h.Available(0) && !h.Available(1));
    CHECK(h.Line()==2-first);
    timed(S::Warning,first==0 ? 5.9f : 3.55f,held);
    CHECK(h.Line()==3 && h.Talking());
    timed(S::Deal,5.15f,held);
    CHECK(h.Line()==4);
    timed(S::Instructions,2.7f,held);
    CHECK(h.Line()==5);
    timed(S::ReturnView,3.65f,held);
    CHECK(h.Active() && h.Transition() && !h.Dialogue() && !h.RedVisit());
    timed(S::Gift,FWLGHunt::ReturnSeconds,held);
    CHECK(h.Active() && h.Lesson() && !h.Talking() && !h.Calling() && h.Line()==-1);
    CHECK(h.Presenting() && !h.RedVisit());
    timed(S::TurnToRed,FWLGHunt::GiftSeconds,held);
    CHECK(h.Active() && h.RedVisit() && !h.RedTalk());
    timed(S::FlyIn,h.TurnSeconds,held);
    CHECK(h.Active() && h.RedVisit() && !h.RedTalk());
    timed(S::Question,FWLGHunt::FlySeconds,held);
    CHECK(h.RedTalk() && h.Dialogue());
    timed(S::Yes,3.05f,held);
    timed(S::Invite,1.28f,held);
    timed(S::Lead,5.1f,held);
    CHECK(!h.Presenting() && !h.RedVisit());
    stay(fps*5,held);
    CHECK(!h.CanCatch());
    tick({.Use=true,.ReadPoster=true});
    CHECK(h.Step==S::Bait && !h.CanCatch());
    stay(fps*2,held);
    CHECK(h.CanCatch() && h.Calls==0);
    tick({.Use=true,.CaughtRed=true});
    stay(fps*12,held);
    press({.Use=true,.CanCall=false});
    CHECK(h.Step==S::Practice && h.CanCatch() && !h.Calling());
    for (int i=0; i<3; ++i) {
        CHECK(h.Step==(i==0 ? S::Practice : S::Search) && h.Calling()==(i!=0) && h.Calls==i);
        stay(fps,{.Crossed=true,.Use=true});  // Held key cannot call again.
        press(use);
        CHECK(h.Step==S::Listen && h.Calls==i+1);
        timed(S::Follow,.85f,{.Crossed=true,.Use=true});
        for (int j=0; j<4; ++j) press(use);  // Repeated calls cannot skip travel.
        stay(fps,{.AtSled=true,.Watching=true,.Use=true});
        CHECK(h.Step==S::Follow && h.Calls==i+1 && !h.Pursuit());
        tick({.Crossed=true,.Use=true});
    }
    CHECK(h.Step==S::Encounter && !h.Calling() && !h.Pursuit() && h.Active());
    timed(S::Reversal,4.f,{.Crossed=true,.AtSled=true,.Watching=true,.Use=true});
    CHECK(h.Step==S::Reversal && h.Active() && h.Pursuit());
    timed(S::Chase,FWLGHunt::RevealSeconds,{.Crossed=true,.Watching=true});
    CHECK(h.Pursuit() && h.Watch==0.f);

    // Time alone, an obstructed gaze and a backward sprint must all be safe.
    stay(fps*90,{});
    stay(fps*5,{.Watching=true,.Moving=true});
    constexpr Input look{.Watching=true};
    stay(fps*3,look);
    stay(fps,{});
    CHECK(h.Watch==0.f);
    stay(fps*3,look);
    tick({.Watching=true,.Moving=true});
    CHECK(h.Watch==0.f);
    const auto chase = h;
    stay(fps*2,look);
    const float accumulated = h.Watch;
    stay(fps/6,{});
    CHECK(h.Watch==accumulated);
    for (int n=0; h.Step==S::Chase; ++n) {
        CHECK(n<=fps*2);
        tick(look);
    }
    CHECK(h.Step==S::Carry && h.Active() && !h.Pursuit());
    CHECK(h.Watch>=3.5f && h.Watch<3.5f+dt+.001f);
    stay(fps*2,held); // Entering the radius in mid-air is not a landing.
    tick({.Landed=true});
    CHECK(h.Step==S::Safe && !h.Active());
    timed(S::Done,2.2f,{});
    h.Begin();
    stay(fps,held);
    CHECK(h.Step==S::Done && h.Asked==3);

    // An unaided escape wins even on the last frame of the gaze timer.
    h = chase;
    h.Watch = FWLGHunt::LookSeconds-dt*.5f;
    tick({.AtSled=true,.Watching=true});
    CHECK(h.Step==S::Safe && !h.Active() && !h.Pursuit());
    timed(S::Done,2.2f,{});
}

struct PaintProbe {
    int strokes = 0, titles = 0;
    double titleX = 0, titleY = 0, titleH = 0, start = 0, end = 0;
    double ink[2] = {};
    std::string labels;
    double cardX=0,cardY=0,cardWidth=0,cardHeight=0;
    void Rect(double x,double y,double w,double h,unsigned color) {
        if (color==0x07121ee5) { cardX=x; cardY=y; cardWidth=w; cardHeight=h; }
        if (color==WLGHuntPanel::FTaskCorner::Back) {
            CHECK((color&255)>195 && (color&255)<255 && cardWidth==0);
            cardX=x; cardY=y; cardWidth=w; cardHeight=h;
        }
    }
    double PrefixEnd(const char* txt,double x,double h) {
        if (std::string(txt)=="Охота на уток") return int(h*6.8+.5);
        CHECK(titles==1 && x==titleX && h==titleH);
        // Simulate scaled, rounded glyph advances instead of a fixed word slot.
        if (std::string(txt)=="Охота ") return start=x+int(h*2.7+.5);
        CHECK(std::string(txt)=="Охота на");
        return end=x+int(h*3.65+.5);
    }
    void Rule(double a,double b,double c,double d,double weight,unsigned color) {
        if (color==0xff4a39ff) {
            CHECK(start>0 && end>start && weight>0.);
            CHECK(strokes<2 && c>=start && c<=end);
            CHECK(strokes==0 ? a==start && c>a : a==end && c<a);
            ink[strokes]=(a<c ? c-a : a-c)/(end-start);
            ++strokes;
        }
    }
    void Label(const char* txt,double x,double y,double h,double width,unsigned color,bool center,bool=false) {
        if (std::string(txt)=="Охота на уток") {
            CHECK(!center && color==WLGHuntPanel::Cream && width>h*6);
            ++titles;
            titleX=x; titleY=y; titleH=h;
        }
        labels+=txt;
        labels+='|';
    }
    bool has(const char* part) const { return labels.find(part)!=std::string::npos; }
};
static void panel() {
    FWLGHunt h;
    for (WLGHuntPanel::FLayout layout : {WLGHuntPanel::FLayout(800,600),{1280,720},{1920,1080},{2560,1080}})
    for (S step : {S::Gift,S::Question,S::Yes,S::Invite,S::Lead,S::Bait,S::Practice,
                  S::Search,S::Listen,S::Follow,S::Encounter,S::Reversal,S::Chase,S::Carry,S::Safe,S::Done}) {
        h.Step=step;
        h.Age=step==S::Reversal ? .94f : 1.20f;
        PaintProbe p;
        WLGHuntPanel::Paint(p,layout,h);
        if (step==S::Reversal) {
            CHECK(std::abs(p.cardX+p.cardWidth*.5-layout.W*.5)<.01);
            CHECK(std::abs(p.cardY+p.cardHeight*.5-layout.H*.5)<.01);
            CHECK(p.titleH>36.*layout.K);
        }
        else if (step!=S::Done && step!=S::Question && step!=S::Yes && step!=S::Invite) {
            CHECK(p.cardX==18*layout.K && p.cardY==45*layout.K);
            CHECK(p.cardWidth==341*layout.K && p.cardHeight<=77*layout.K);
        }
        if (h.Lesson()) {
            CHECK(p.titles==0 && !p.labels.empty());
            CHECK(p.has("ЛКМ ]")== (step==S::Bait));
            CHECK(p.has("Крякнуть")== (step==S::Practice));
            CHECK(p.has("Тарков")== (step==S::Invite));
            continue;
        }
        if(step==S::Done) { CHECK(p.labels.empty()); continue; }
        CHECK(p.titles==1 && p.has("Охота на уток|"));
        CHECK(!p.has("НА|"));
        if (step!=S::Reversal) {
            CHECK(p.titleX==p.cardX+13*layout.K && p.titleY==p.cardY+16*layout.K);
            CHECK(p.titleH==18*layout.K);
        }
        CHECK(p.has("Крякнуть в манок|")==(step==S::Search));
        CHECK(p.has("Прислушайся…|")==(step==S::Listen));
        CHECK(p.has("Иди на голос утки|")==(step==S::Follow));
        const bool calm=h.Calling() || step==S::Encounter;
        CHECK(p.has("найти и поймать сачком утку|")==calm);
        CHECK(p.has("БЕГИ|")==(h.Pursuit() || step==S::Carry));
        CHECK(p.has("ты не правильно играешь. Денис!!!")==(step==S::Carry));
        CHECK(p.has("ЗАДАНИЕ ВЫПОЛНЕНО")==(step==S::Safe));
        CHECK(p.strokes==(calm ? 0 : 2));
        if (p.strokes) CHECK(p.ink[0]==1. && p.ink[1]==1.);
        if (step==S::Reversal) {
            // No movement of the words, even while the two pen strokes grow.
            for (float t : {.21f,.345f,.635f}) {
                PaintProbe frame;
                h.Age=t;
                WLGHuntPanel::Paint(frame,layout,h);
                CHECK(frame.titles==1 && frame.titleX==p.titleX && frame.titleY==p.titleY);
                CHECK(frame.start==p.start && frame.end==p.end && frame.titleH==p.titleH);
                CHECK(frame.strokes==(t<.49f ? 1 : 2));
                if (t>.22f) {
                    double fraction=frame.ink[frame.strokes-1];
                    CHECK(fraction>.49 && fraction<.51);
                }
            }
            double x=p.cardX,y=p.cardY;
            for(float t : {1.24f,1.46f,1.75f,FWLGHunt::RevealSeconds}) {
                PaintProbe frame;
                h.Age=t;
                WLGHuntPanel::Paint(frame,layout,h);
                CHECK(frame.strokes==2 && frame.cardX<x && frame.cardY<y);
                x=frame.cardX; y=frame.cardY;
            }
            CHECK(std::abs(x-18.*layout.K)<.01 && std::abs(y-45.*layout.K)<.01);
        }
    }
    for (WLGHuntPanel::FLayout l : {WLGHuntPanel::FLayout(800,600),{1024,768},{1280,720},{1920,1080}}) {
        h.Step=S::Choose;
        CHECK(l.TalkY(h)==l.Y && l.Y+l.TalkHeight(h)*l.K<l.H);
        for(int i=0;i<2;++i) {
            double y=l.Y+l.RowTop(i)*l.K;
            for(double x:{l.X+21.*l.K,l.W*.5,l.X+755.*l.K}) {
                CHECK(l.Pick(x,y+l.K)==i && l.Pick(x,y+45.*l.K)==i);
                CHECK(l.Pick(x,y-l.K)==-1 && l.Pick(x,y+47.*l.K)==-1);
            }
            CHECK(l.Pick(l.X+19.*l.K,y+23.*l.K)==-1);
            CHECK(l.Pick(l.X+757.*l.K,y+23.*l.K)==-1);
        }
        WLGHuntPanel::FTaskCorner enter(l.W,l.H),settled(l.W,l.H);
        enter.Notify(0.); settled.Notify(1.);
        CHECK(enter.X<0. && settled.X==18.*l.K && settled.Y==45.*l.K);
    }
    h.Calls=1; h.Held=false; h.Age=.61f;
    for(S step:{S::Practice,S::Listen,S::Follow,S::Encounter,S::Chase}) {
        h.Step=step;
        CHECK(WLGHuntPanel::CallPulse(h)==0.);
    }
    h.Step=S::Search;
    CHECK(WLGHuntPanel::CallPulse(h)>.99);
    h.Held=true; CHECK(WLGHuntPanel::CallPulse(h)==0.);
    h.Held=false; h.Calls=FWLGHunt::CallCount; CHECK(WLGHuntPanel::CallPulse(h)==0.);
    h.Calls=2; h.Age=1.22f; CHECK(WLGHuntPanel::CallPulse(h)<.01);
}
int main(int argc, char** argv) {
    CHECK(argc==2);
    panel();
    int fps=std::atoi(argv[1]);
    CHECK(fps>0);
    FWLGHunt stalled;
    stalled.Begin();
    stalled.Tick(12.f,{.Cut=true});
    CHECK(stalled.Step==S::Approach && stalled.Age==.15f);
    stalled.Begin();
    CHECK(stalled.Age==.15f);
    for (bool cut : {false,true})
        for (int first : {0,1})
            for (bool mouse : {false,true})
                run(fps,cut,first,mouse);
}
"""


class HuntTest(unittest.TestCase):
    def test_dialogue_ambush_escape_and_rescue(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/"hunt.cpp"
            exe = Path(tmp)/("hunt.exe" if os.name == "nt" else "hunt")
            source.write_text(PROGRAM, encoding="utf-8")
            compile_cpp(source, exe)
            for fps in (15, 30, 60, 144):
                with self.subTest(fps=fps):
                    result = subprocess.run([exe, str(fps)], cwd=tmp, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stdout+result.stderr)


if __name__ == "__main__":
    unittest.main()

"""CPU replay of the actual Winter Spark rules, sprites and input edges."""
from pathlib import Path
import math
import os
import re
import runpy
import subprocess
import tempfile
import unittest
import zlib

HERE=Path(__file__).resolve().parent
RETRO=(HERE/"WLGRetro.h").read_text(encoding="utf-8")
COMPUTER=(HERE/"WLGComputer.h").read_text(encoding="utf-8")
LOGIC=RETRO[RETRO.index("namespace WLGRetro"):RETRO.index("class FWLGRetro")]
INPUT=COMPUTER[COMPUTER.index("        const auto Down=[PC]"):COMPUTER.index("        Prompt=false;",COMPUTER.index("        const auto Down=[PC]"))]

PROGRAM=r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>
""" + LOGIC + r"""
using namespace WLGRetro;
using FKey=int;
namespace EKeys { enum { E,SpaceBar,R }; }
struct Pad
{
    bool Held[3]{};
    bool IsInputKeyDown(FKey K) { return Held[K]; }
    bool WasInputKeyJustPressed(FKey) { return false; }
    bool UseHeld=false,JumpHeld=false,RestartHeld=false;
    int Edges()
    {
        auto* PC=this;
""" + INPUT + r"""
        return EnterOrExit+2*Hop+4*Restart;
    }
};

// Deterministic bot plans. For each jump, walk for the first number of
// physics ticks, then hold right for the second count and coast to landing.
// Route A avoids all lights. Route B collects every one without losing a heart.
struct Move { int Walk,Hold; };
static constexpr Move Plan[6][2][16]={
    {{{42,80},{68,25},{0,80},{59,0}},
     {{16,80},{10,34},{30,80},{0,80},{8,80},{0,80}}},
    {{{32,80},{8,80},{14,80},{26,80},{38,80},{5,0}},
     {{20,80},{8,80},{4,80},{0,80},{6,80},{8,80}}},
    {{{28,80},{0,17},{0,80},{68,80},{2,25},{0,80},{6,80}},
     {{2,25},{0,80},{0,17},{0,25},{2,80},{4,10},{40,80},{0,80},{0,25},{4,80}}},
    {{{42,80},{22,80},{26,17},{70,34},{0,80},{9,0}},
     {{18,25},{0,25},{2,10},{0,17},{0,80},{8,80},{20,34},{6,34},{4,80},{10,0}}},
    {{{26,80},{0,80},{6,80},{6,80},{44,80},{0,80},{0,34},{2,17},{2,80},{26,0}},
     {{22,34},{0,17},{0,80},{0,80},{6,10},{0,80},{2,34},{2,17},{0,80},{4,25},{2,80},{0,80}}},
    {{{10,80},{0,80},{12,80},{8,80},{0,25},{0,80},{12,10},{40,80}},
     {{0,25},{0,10},{0,17},{4,80},{2,80},{10,10},{0,25},{4,10},{0,25},{0,80},{2,34},{0,34},{2,80}}}
};
static void Replay(int Bonus,int Substeps)
{
    FGame G;
    for (int Level=0;Level<6;++Level)
    {
        assert(G.Stage==Level && G.Lives==3 && !G.Won && G.Count==0);
        int Ducks=0;
        auto Tick=[&](bool Right,bool Jump)
        {
            for (int I=0;I<Substeps;++I)
                G.Tick(.025f/Substeps,false,Right,Jump && I==0,false);
            assert(G.Lives==3);
            Ducks+=bool(G.Events & (1<<int(ESound::Duck)));
            G.Events=0;
            G.Paint([](int,int,int SX,int SY,int DX,int DY,bool=false)
            {
                assert(SX>=0 && SY>=0 && SX+DX<=Side && SY+DY<=Side);
            },Bonus!=0);
        };
        for (auto M:Plan[Level][Bonus])
        {
            if (G.Crossing || G.Won) break;
            for (int I=0;I<M.Walk;++I) Tick(true,false);
            if (!M.Hold) break;
            for (int I=0;I<115;++I)
            {
                Tick(I<M.Hold,I==0);
                if (G.Grounded || G.Crossing || G.Won) break;
            }
        }
        assert(G.Stage==Level && G.Count==5*Bonus && G.Grounded && (G.Won || G.Crossing));
        if (Level==3 || Level==5) assert(Ducks>0);
        if (Level==5) assert(G.Won);
        else for (int I=0;I<38;++I) Tick(false,false);
    }
    G.Tick(.025f,false,false,false,true);
    assert(G.Stage==5 && !G.Won && !G.Count);
}

int main()
{
    for (int Fps:{1,3}) for (int Collect:{0,1}) Replay(Collect,Fps);
    Pad P;
    P.Held[EKeys::E]=true; assert(P.Edges()==1);
    for (int I=0;I<20;++I) assert(P.Edges()==0);
    P.Held[EKeys::E]=false; assert(!P.Edges());
    P.Held[EKeys::R]=true; assert(P.Edges()==4); assert(!P.Edges());
    P.Held[EKeys::SpaceBar]=true; assert(P.Edges()==2); assert(!P.Edges());
    P.Held[EKeys::E]=true; assert(P.Edges()==1); assert(!P.Edges());
    for (int I=0;I<FGame::Levels;++I)
    {
        FGame S; S.Load(I);
        for(int J=0;J<3;++J){S.Y=300.;S.Step(0,false);}
        assert(S.Lives==0 && (S.Events&(1<<int(ESound::Fall))));
        S.Tick(.01f,false,false,false,true);
        assert(S.Stage==I && S.Lives==3 && S.X==28 && S.Events==(1<<int(ESound::Restart)));
    }
    FGame S;
    S.X=399; S.Y=187.; S.Step(0,false);
    assert(S.Lives==2 && S.X==28);
    std::vector<std::uint8_t> Sheet(Side*Side*4+32,77);
    FArt{Sheet.data()+16}.Build();
    for (int I=0;I<16;++I) assert(Sheet[I]==77 && Sheet[Sheet.size()-1-I]==77);
    for (bool English:{false,true})
    {
        FAttract Demo;
        constexpr int N=FAttract::Width*FAttract::Height*4;
        std::vector<std::uint8_t> Film(N+32,77);
        for (int Cycle=0;Cycle<2;++Cycle)
        {
            for (int J=0;J<100;++J)
            {
                assert(!Demo.Advance(.025));
                assert(Demo.Advance(.025));
                Demo.Render(Sheet.data()+16,Film.data()+16,English);
                for (int I=0;I<16;++I) assert(Film[I]==77 && Film[Film.size()-1-I]==77);
                for (int I=19;I<N+16;I+=4) assert(Film[I]==255);
                assert(Demo.Run.Lives==3 && !Demo.Run.Crossing);
                if (J==22) assert(Demo.Run.Flat[0]>0 && Demo.Run.VY<0.);
                if (J==90) assert(Demo.Run.Count==2);
            }
            assert(Demo.Run.Frame==FAttract::First && !Demo.Run.Count);
        }
    }
    for (int I=0;I<int(ESound::Count);++I)
    {
        const auto Fx=ESound(I);
        std::vector<std::int16_t> Audio(FChip::Length(Fx));
        FChip::Render(Fx,Audio.data());
        assert(Audio.front()==0 && Audio.back()==0);
        double Energy=0.;
        for(auto Value:Audio)
        {
            assert(std::abs(int(Value))<16000);
            Energy+=double(Value)*Value;
        }
        assert(std::sqrt(Energy/Audio.size())>450.);
    }
    puts("PASS 24 complete runs, jump buffer, E/R edges, duck lifts, atlas, 7 chip effects");
}
"""

class Retro(unittest.TestCase):
    def test_art_and_input(self):
        blob=RETRO.split("Packed[]={",1)[1].split("};",1)[0]
        self.assertEqual(len(zlib.decompress(bytes(map(int,re.findall(r"\d+",blob))))),512*512*4)
        self.assertIn("WLGSoundMix::Track(C,WLGSoundMix::Effects,Gain)",RETRO)
        self.assertIn("ХОДЬБА",LOGIC)
        self.assertNotIn("WLGSoundMix::Music",RETRO)
        self.assertIn("Game.Tick(Pawn->GetWorld()",COMPUTER)
        self.assertNotIn("EKeys::Enter",INPUT)
        self.assertGreater(COMPUTER.index("Game.Tick("),COMPUTER.index("if (Playing)",COMPUTER.index("const auto Down=[PC]")))
        self.assertIn("|| EnterOrExit)",COMPUTER)

    def test_routes(self):
        runner=HERE/"test_hunt.py"
        if not runner.exists():
            runner=next(p/"Gameplay/Winter/test_hunt.py" for p in HERE.parents if (p/"Gameplay/Winter/test_hunt.py").is_file())
        compile_cpp=runpy.run_path(str(runner))["compile_cpp"]
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/"retro.cpp"
            exe=Path(tmp)/("retro.exe" if os.name=="nt" else "retro")
            src.write_bytes(PROGRAM.encode("utf-8"))
            compile_cpp(src,exe)
            self.assertIn(b"PASS 24",subprocess.check_output([exe],cwd=tmp))

if __name__=="__main__":
    unittest.main()

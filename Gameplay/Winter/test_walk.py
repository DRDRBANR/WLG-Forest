"""Exercise the same distance, landing and recovery model as the Win64 controller."""
from pathlib import Path
import runpy
import shutil
import unittest

HERE = Path(__file__).resolve().parent


class WalkTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_motion_and_recovery(self):
        compile_and_run = runpy.run_path(str(HERE/"test_hands.py"))["run_cpp"]
        compile_and_run('#include "' + (HERE/'WLGGait.h').as_posix() + '"\n' + r"""
#include <cassert>
#include <initializer_list>
int main() {
    for (const int Hz : {15, 30, 60, 120, 144, 240}) {
        const double D=1./Hz;
        FWLGGait G;
        assert(G.Stride(155)==64 && G.Stride(300)==87 && G.Stride(380)==109);
        for (int i=0;i<Hz*2;++i) {
            assert(G.Advance(D,0.,0.,true,true)==0.);
            assert(G.Up==0. && G.Side==0. && G.Fore==0.);
        }
        double Peak=0.;
        for (int i=0;i<Hz*4;++i) {
            assert(G.Advance(D,D*155.,0.,true,true)==0.);
            Peak=std::fmax(Peak,G.Up);
        }
        assert(Peak>1.3 && Peak<=1.65);
        assert(std::abs(G.Step-std::fmod(.5+4.*155./64.,2.))<1.e-6);
        for (int i=0;i<Hz*3;++i)
            assert(G.Advance(D,D*380.,0.,true,true)==0.);
        const auto Step=G.Step;
        for (int i=0;i<Hz;++i) {
            assert(G.Advance(D,D*380.,340.-680.*i/Hz,false,true)==0.);
            assert(G.Step==Step);
        }
        double Last=1.1;
        int Breaths=0;
        for (int i=0;i<Hz*8;++i) {
            const double Gain=G.Advance(D,0.,0.,true,true);
            if (i==0) assert(G.Up<0. && G.Up>-6.);
            if (Gain>0.) {assert(Gain<Last); Last=Gain; ++Breaths;}
        }
        assert(Breaths>=3 && Breaths<=5);
        assert(std::abs(G.Up)<.001 && std::abs(G.Side)<.001 && !G.Winded);
        for (int i=0;i<Hz*3;++i) G.Advance(D,D*380.,0.,true,true);
        assert(G.Advance(D,0.,0.,true,false)==0. && G.Effort==0.);
        for (int i=0;i<Hz*3;++i) assert(!G.Advance(D,0.,0.,true,true));
        for (int i=0;i<Hz/3;++i) G.Advance(D,D*380.,0.,true,true);
        for (int i=0;i<Hz*3;++i) assert(!G.Advance(D,0.,0.,true,true));
    }
}
""")

    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_park_past_ranger_without_pushing_player(self):
        compile_and_run = runpy.run_path(str(HERE/"test_hands.py"))["run_cpp"]
        compile_and_run('#include "' + (HERE/'WLGForestLimits.h').as_posix() + '"\n' + r"""
#include <cassert>
#include <cmath>
#include <initializer_list>
int main() {
    // At the ranger the road continues through the conversation spot.
    // Wait with the brakes on until Denis walks towards the poster.
    for (const int Hz : {10, 15, 30, 60, 120, 240}) {
        for (const double Sign : {-1.,1.}) {
            double Gap=Sign*1448.;
            const double Drive=Sign*600./Hz;
            for (int i=0; i<Hz*24; ++i) {
                Gap-=FWLGForestLimits::Brake(Drive,Gap,35.*35.);
                assert(Sign*Gap>=215.-1.e-6);
            }
            assert(std::abs(Gap*Sign-215.)<1.e-4);
            assert(FWLGForestLimits::Brake(Drive,Gap,195.*195.)==Drive);
            assert(FWLGForestLimits::Brake(-Drive,Gap,0.)==-Drive);
            assert(FWLGForestLimits::Brake(Drive,Sign*100.,0.)==0.);
        }
    }
}
""")

    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_barn_footsteps(self):
        view = (HERE / "WLGWalkView.h").read_text(encoding="utf-8")
        mill = (HERE / "WLGMill.h").read_text(encoding="utf-8")
        recordings = (HERE / "WLGRecordings.h").read_text(encoding="utf-8")
        self.assertIn('Hall->GetRootComponent()->ComponentTags.Add(TEXT("WLG_MillFloor"))', mill)
        step = view[view.index("if (Footsteps &&"):view.index("if (Exhale>0.")]
        choose = recordings[recordings.index("inline bool Foot("):].split("\n    }", 1)[0] + "}"
        runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"](r"""
#include <cassert>
#include <string>
#define TEXT(x) x
using int32 = int;
struct UWorld {};
struct Actor { UWorld* GetWorld(){return nullptr;} } player;
struct Surface {
    std::string tag;
    bool ComponentHasTag(const char* name) const {return tag==name;}
} hall{"WLG_MillFloor"}, snow{"Landscape"};
struct Hit {
    const Surface* support;
    const Surface* GetComponent() const {return support;}
};
struct Movement { struct { Hit HitResult; } CurrentFloor; } movement;
namespace WLGRecordings {
    std::string cue;
    bool Fx(UWorld*, const char* name, int, float gain) {assert(gain>.89f && gain<.90f); assert(cue.empty()); cue=name; return true;}
""" + choose + r"""
}
int main() {
    auto* M=&movement;
    auto* Pawn=&player;
    bool IceSurface=false;
    int IceTake=0;
    struct IceSteps {
        void IceStep(UWorld*,int,bool running){WLGRecordings::cue=running ? "IceRun" : "IceWalk";}
    } Steps;
    bool Footsteps=true;
    double D=1.;
    int Foot=0;
    struct { bool Air; double Step,Running; } Gait{false,1.,0.};
    auto check=[&](const Surface* floor, bool Outside, const char* expected) {
        M->CurrentFloor.HitResult.support=floor;
        WLGRecordings::cue.clear();
""" + step + r"""
        assert(WLGRecordings::cue==expected);
    };
    check(&snow,true,"SnowWalk");
    check(&hall,true,"WoodWalk"); // Sill and deck before the grille.
    Gait.Running=1.;
    check(&hall,true,"WoodRun");  // Same mesh behind the grille.
    check(&snow,true,"SnowRun");
    IceSurface=true;
    check(&snow,true,"IceRun");
    Gait.Running=0.;
    check(&snow,true,"IceWalk");
    assert(IceTake==2);
    IceSurface=false;
    Gait.Running=1.;
    check(nullptr,false,"WoodRun"); // Existing interior rule.
    Gait.Running=0.;
    check(nullptr,true,"SnowWalk");
    Gait.Air=true;
    check(&hall,true,"");
    Gait.Air=false;
    Footsteps=false;
    check(&hall,true,"");
}
""")

    def test_temporal_installs_new_pace_and_headers(self):
        patch = runpy.run_path(str(HERE.parents[1]/'Setup/RTX/Temporal/temporal_patch.py'))
        controller = (HERE.parents[1]/'Setup/Playtest/Source/WLGForest/WLGForest.cpp').read_bytes()
        for ending in (b'\n', b'\r\n'):
            source = controller.replace(b'\r\n', b'\n').replace(b'\n', ending)
            result = patch['story_floor'](source)
            self.assertIn(b'WalkSpeed = 155.0f', result)
            self.assertIn(b'BriskSpeed = 380.0f', result)
            self.assertEqual(patch['story_floor'](source,old_speed=True),
                             patch['story_floor'](source,old_reset=True).replace(
                                 b'BriskSpeed = 380.0f', b'BriskSpeed = 300.0f'))
            self.assertNotIn(b'WasInputKeyJustPressed(EKeys::R)',result)
            self.assertIn(b'At.Z < -300.0 && !bStoryRoom',result)
        self.assertTrue({'WLGWalkView.h','WLGContact.h','WLGGait.h'} <= set(patch['WINTER_HEADERS']))

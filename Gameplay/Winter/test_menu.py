"""Regression checks for the WLG story menu, captions and live sound mix."""
from pathlib import Path
import re
import runpy
import shutil
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


class MenuTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_pixel_space_after_window_or_dpi_change(self):
        # Use the actual window transform, menu placement and mouse hit code.
        winter = (HERE / "WLGWinter.h").read_text(encoding="utf-8")
        menu = (HERE / "WLGMenu.h").read_text(encoding="utf-8")
        layout = menu[menu.index("    static constexpr int Pages"):menu.index("    void Show(")]
        draw = winter[winter.index("        FCanvas* Surface=Canvas->Canvas;"):winter.index("        const FIntPoint Size(Canvas->SizeX")]
        restore = "        DrawPixels(Canvas);\n"+winter[winter.index("        if (DPI!=1.f) Surface->PopTransform();"):winter.index("    bool Dialogue()")]
        inverse = menu[menu.index("        X=(X-Layout.X)"):menu.index("        if (Point && LastMouse.X")]
        run_cpp = runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"]
        run_cpp(r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <vector>
namespace FMath {constexpr auto Min(double a,double b){return std::min(a,b);}
constexpr auto Max(double a,double b){return std::max(a,b);}}
struct FVector2D {double X,Y;};
struct FVector {double X,Y,Z;};
using FScaleMatrix=FVector;
struct FCanvas {
    double D, Scale=1.;
    double GetDPIScale() const {return D;}
    void PushRelativeTransform(FVector v){assert(Scale==1. && v.X==v.Y);Scale=v.X;}
    void PopTransform(){assert(Scale!=1.); Scale=1.;}
};
struct UCanvas {FCanvas* Canvas; int SizeX,SizeY;};
struct Menu {
    enum class EModal {None, Video, Exit};
    EModal Modal=EModal::None;
    int Tab=0;
""" + layout + r"""
    void DrawPixels(UCanvas* C) {
        const double Scale=C->Canvas->D*C->Canvas->Scale;
        FLayout Layout(C->SizeX,C->SizeY);
        auto Test=[&](double u,double v,int expected){
            auto p=Layout.At(u,v);
            double X=std::round(p.X*Scale),Y=std::round(p.Y*Scale);
            assert(X>=0 && X<C->SizeX && Y>=0 && Y<C->SizeY);
            bool Point=true;
""" + inverse + r"""
            assert(Button==expected);
        };
        for(int i=0;i<2;++i) {
            auto pos=Layout.At(560.,EndY(i)+31.);
            const double X=(std::round(pos.X*Scale)-Layout.X)/Layout.K;
            const double Y=(std::round(pos.Y*Scale)-Layout.Y)/Layout.K;
            assert(EndHit(X,Y)==i && EndHit(X-180.,Y)==-1 && EndHit(X,Y+39.)==-1);
        }
        Modal=EModal::None;
        Test(157,489,Resume); Test(157,548,Quit); Test(969,542,Save);
        for(int i=0;i<5;i++) Test(157,161+48*i,i);
        for(int i=0;i<6;i++) Test(938,140+58*i,Row+i);
        Modal=EModal::Video;
        Test(436,367,No); Test(683,367,Yes);
    }
    void Draw(UCanvas* Canvas) {
""" + draw + restore + r"""
};
int main(){
    Menu M;
    for (double DPI:{1.,1.25,1.5,1.75,2.,1.}) {
        FCanvas F{DPI};
        for(int Width:{2560,1920,1280,960,3440,2560}) {
            UCanvas C{&F,Width,Width==3440 ? 1440 : Width*9/16};
            M.Draw(&C);
            assert(F.Scale==1.);
        }
    }
}
""")

    def test_menu_opens_on_master_and_credits_the_team(self):
        menu = (HERE / "WLGMenu.h").read_text(encoding="utf-8")
        opening = menu[menu.index("    void Show("):menu.index("    void BeginOptions(")]
        title = menu[menu.index("else if (Pick==1)"):menu.index("else if (Pick==2)")]
        for entry in (opening, title):
            self.assertIn("BeginOptions();", entry)
        options = menu[menu.index("    void BeginOptions("):menu.index("    void Revert(")]
        self.assertIn("Tab=WLGOptions::Master/6;", options)
        self.assertIn("Focus=WLGOptions::Master%6;", options)
        self.assertIn("Settings.BeginEdit();", options)
        self.assertIn('TEXT("О проекте и авторы")', menu)
        credits = menu[menu.rindex("if (Cover==ECover::About)"):menu.rindex("if (Ending)")]
        for name in ("DRDR_BANR", "ChatGPT", "Codex", "Blender", "Logic Pro", "Unreal Engine"):
            self.assertIn(name, credits)

    def test_native_host_can_construct_before_engine_registration(self):
        # NativeForest owns Winter from PostConfigInit. A view by value
        # constructs FPostProcessSettings and queries /Script/Engine early.
        shot = (HERE / "WLGStormShot.h").read_text(encoding="utf-8")
        self.assertNotRegex(shot, r"(?m)^    FMinimalViewInfo\s+\w+\s*[;{=]")
        self.assertRegex(shot, r"FMinimalViewInfo\s+(\w+);\s*Pawn->CalcCamera\(0.f,\1\)")

    def test_story_input_migration(self):
        patch = runpy.run_path(str(ROOT / "Setup/RTX/Temporal/temporal_patch.py"))
        required = {"WLGMenu.h", "WLGSettings.h", "WLGWords.h", "WLGSoundMix.h"}
        self.assertTrue(required <= set(patch["WINTER_HEADERS"]))
        raw = (ROOT / "Setup/Playtest/Source/WLGForest/WLGForest.cpp").read_bytes()
        for ending in (b"\n", b"\r\n"):
            source = raw.replace(b"\r\n", b"\n").replace(b"\n", ending)
            current = patch["story_floor"](source)
            old = patch["story_floor"](source, old_input=True)
            self.assertIn(b'if (WasInputKeyJustPressed(EKeys::Escape))', old)
            self.assertNotIn(b'if (WasInputKeyJustPressed(EKeys::Escape))', current)
            self.assertIn(b'EKeys::Escape) && !GetWorld()->GetMapName().EndsWith(TEXT("L_Story"))', current)
            for token in (b'const double Scale = ', b'DX * Scale', b'DY * Scale', b'wlg.Look.Invert'):
                self.assertIn(token, current)
                self.assertNotIn(token, old)

    def test_text_inventory(self):
        words = (HERE / "WLGWords.h").read_text(encoding="utf-8")
        dynamic = {"%d м", "[ E ]   Постучать    %d / 3", "%d мес."}
        for path in HERE.glob("WLG*.h"):
            if path.name in {"WLGWords.h", "WLGMenu.h", "WLGSettings.h"}:
                continue
            strings = re.findall(r'"([^"\n]*[а-яА-ЯёЁ][^"\n]*)"', path.read_text(encoding="utf-8"))
            missing = {s for s in strings if s not in dynamic and f'TEXT("{s}")' not in words}
            self.assertFalse(missing, f"{path.name}: {missing}")

    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_live_gain_restore_and_new_clips(self):
        run_cpp = runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"]
        code = (HERE / "WLGSoundMix.h").read_text(encoding="utf-8")
        run_cpp(r"""
#include <algorithm>
#include <cassert>
#include <vector>
struct UAudioComponent {
    float Value=0;
    void SetVolumeMultiplier(float Gain){Value=Gain;}
};
template <class T> struct TWeakObjectPtr {
    T* P;
    TWeakObjectPtr(T* A):P(A){}
    bool IsValid() const {return P!=nullptr;}
    T* Get() const {return P;}
};
template <class T> struct TArray:std::vector<T> {
    void Add(T V) {this->push_back(V);}
    template<class P> void RemoveAllSwap(P Pred) {
        this->erase(std::remove_if(this->begin(),this->end(),Pred),this->end());
    }
};
""" + code[code.index("namespace WLGSoundMix"):] + r"""
int main() {
    using namespace WLGSoundMix;
    UAudioComponent Song, Actor, Steps;
    Track(&Song,Music,.18f);
    Track(&Actor,Voice);
    Set(.25f,0.f,.5f);
    Track(&Steps,Effects,.5f);
    assert(Song.Value==.09f && Actor.Value==0 && Steps.Value==.125f);
    Set(.25f,0.f,.5f);
    assert(Song.Value==.09f && Steps.Value==.125f);
    Live[1].Source=nullptr;
    Set(1.f,1.f,1.f);
    Track(&Actor,Voice,.8f);
    assert(Live.size()==3 && Song.Value==.18f && Actor.Value==.8f && Steps.Value==.5f);
}
""")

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
        settings = (HERE / "WLGSettings.h").read_text(encoding="utf-8")
        ids = settings[settings.index("    enum EId"):settings.index("    struct FRow")]
        layout = menu[menu.index("    static constexpr int Pages"):menu.index("    void Show(")]
        click = menu[menu.index("        else if (Id>=Row)"):menu.index("public:", menu.index("    void Action("))]
        wheel = menu[menu.index("        const int Wheel="):menu.index("        const int Step=int(Pulse(EKeys::Right)")]
        draw = winter[winter.index("        FCanvas* Surface=Canvas->Canvas;"):winter.index("        const FIntPoint Size(Canvas->SizeX")]
        restore = "        DrawPixels(Canvas);\n"+winter[winter.index("        if (DPI!=1.f) Surface->PopTransform();"):winter.index("    bool Dialogue()")]
        inverse = menu[menu.index("        X=(X-Layout.X)"):menu.index("        if (Point && LastMouse.X")]
        run_cpp = runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"]
        run_cpp(r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <vector>
namespace FMath {double Abs(double v){return std::abs(v);}
constexpr auto Min(double a,double b){return std::min(a,b);}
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
#define UE_ARRAY_COUNT(a) (sizeof(a)/sizeof((a)[0]))
namespace WLGOptions {
""" + ids + r"""
}
struct Menu {
    struct Flags {
        int Missing=-1,Blocked=-1;
        bool Locked(int I) const {return I==Blocked;}
        bool Available(int I) const {return I!=Missing;}
    } Settings;
    enum class EModal {None, Video, Exit};
    EModal Modal=EModal::None;
    int Tab=0;
""" + layout + r"""
    int Focus=0,Hover=-1,Drag=-1,Changed=-1,Delta=0;
    bool Slider(int I) const {return I==WLGOptions::Gamma;}
    void Adjust(int I,int Step){if(!Settings.Locked(I)){Changed=I;Delta=Step;}}
    void Click(int Id,double X){
        if(Id<0)return;
""" + click + r"""
    void Scroll(int Button,int Direction){
        enum class EKeys {MouseScrollUp,MouseScrollDown};
        struct Controller {
            int Direction;
            bool WasInputKeyJustPressed(EKeys K)const{
                return Direction==(K==EKeys::MouseScrollUp ? 1 : -1);
            }
        } Device{Direction};
        auto* PC=&Device;
""" + wheel + r"""
    }
    void CheckInput(){
        using namespace WLGOptions;
        Tab=2;
        Click(Hit(410,256),410);assert(Focus==2&&Changed==-1);
        Click(Hit(882,256),882);assert(Changed==-1);
        Click(Hit(707,256),707);assert(Changed==Shadow&&Delta==-1);
        Click(Hit(1057,256),1057);assert(Changed==Shadow&&Delta==1);
        int under=Hit(410,198);
        Focus=2;Hover=-1;Changed=-1;
        Scroll(under,-1);assert(Changed==Texture&&Focus==1&&Delta==-1);
        Changed=-1;
        for(int blank:{-1,Hit(410,314),Save,Quit,1}) Scroll(blank,1);
        assert(Changed==-1);
        Tab=1;
        Click(Hit(410,140),410);assert(Changed==-1&&Focus==0);
        Click(Hit(410,430),410);assert(Focus==5&&Drag==-1&&Changed==-1);
        Click(Hit(1027,430),1027);assert(Drag==-1&&Changed==-1);
        Click(Hit(708,430),708);assert(Drag==Gamma);
        Drag=-1; Settings.Blocked=Resolution;
        Click(Hit(707,198),707);Scroll(Hit(707,198),1);
        assert(Changed==-1&&Drag==-1);
        Tab=0;Settings.Blocked=-1;
    }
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
        Modal=EModal::None;
        Test(157,489,Resume); Test(157,548,Quit); Test(969,542,Save);
        for(int i=0;i<5;i++) Test(157,161+48*i,i);
        Test(990,60,-1); Test(896,60,-1);
        for(Tab=0;Tab<Pages;++Tab) {
            assert(NumRows()==WLGOptions::First[Tab+1]-WLGOptions::First[Tab]);
            for(int i=0;i<6;++i) {
                Test(938,140+58*i,i<NumRows()?Row+i:-1);
                assert(Option(i)==(i<NumRows()?WLGOptions::First[Tab]+i:-1));
            }
        }
        Tab=3;
        Settings.Missing=WLGOptions::AA;
        assert(NumRows()==2 && Option(0)==WLGOptions::Post && Option(1)==WLGOptions::Effects);
        Test(938,140,Row); Test(938,256,-1);
        Settings.Missing=-1;
        Tab=0;
        Modal=EModal::Video;
        Test(436,367,No); Test(683,367,Yes);
    }
    void Draw(UCanvas* Canvas) {
""" + draw + restore + r"""
};
int main(){
    Menu M; M.CheckInput();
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
        self.assertIn("Tab=Pages-1;", options)
        self.assertIn("Focus=0;", options)
        self.assertIn("WLGOptions::First[Pages-1]==WLGOptions::Master", options)
        self.assertIn("Settings.BeginEdit();", options)
        self.assertIn('TEXT("О проекте и авторы")', menu)
        credits = menu[menu.rindex("if (Cover==ECover::About)"):menu.index("// Options inherit")]
        for name in ("DRDR_BANR", "ChatGPT", "Codex", "Blender", "Logic Pro", "Unreal Engine"):
            self.assertIn(name, credits)

    def test_finale_returns_to_title(self):
        menu = (HERE / "WLGMenu.h").read_text(encoding="utf-8")
        end = menu[menu.index("    void AfterCredits("):menu.index("    void Bind(")]
        self.assertIn("if (ReturningToTitle) return;", end)
        self.assertIn("UGameplayStatics::OpenLevel(W,FName(*Level),true);", end)
        self.assertNotIn("WLGReplay", end)
        self.assertNotIn("Спасибо, что были с нами!", menu)
        self.assertNotIn("EndHit(", menu)
        self.assertIn("Cover=ECover::Title;", menu[menu.index("    void Bind("):menu.index("    void Reset()")])

    def test_dx11_controls_and_language(self):
        menu = (HERE / "WLGMenu.h").read_text(encoding="utf-8")
        settings = (HERE / "WLGSettings.h").read_text(encoding="utf-8")
        ini = (ROOT / "Setup/Windows/Contest/Config/DefaultEngine.ini").read_text(encoding="utf-8-sig")
        for line in ("DefaultGraphicsRHI=DefaultGraphicsRHI_DX11", "r.AntiAliasingMethod=2",
                     "r.DynamicGlobalIlluminationMethod=0", "r.ReflectionMethod=0",
                     "r.DefaultFeature.MotionBlur=False"):
            self.assertIn(line, ini)
        self.assertNotRegex(menu, r'\bCycle\b|EKeys::L\b|TEXT\("L"\)|Tab\*6')
        self.assertEqual(menu.count("LanguageName()"), 2)  # definition and the Game row
        self.assertIn("if (I==Language) return LanguageName();", menu)
        rows = settings.split("FRow Rows[]={", 1)[1].split("};", 1)[0]
        names = [re.findall(r'TEXT\("([^"]+)"\)', row) for row in rows.splitlines() if "{TEXT(" in row]
        self.assertEqual([r[0] for r in names[:2]], ["Language", "FOV"])
        self.assertEqual([r[0] for r in names[6:8]], ["Mode", "Resolution"])
        self.assertEqual({r[0]:r[3] for r in names[8:-4]}, {
            "Render":"r.ScreenPercentage", "VSync":"r.VSync", "FPS":"t.MaxFPS",
            "Gamma":"r.TonemapperGamma", "Distance":"sg.ViewDistanceQuality",
            "Textures":"sg.TextureQuality", "Shadows":"sg.ShadowQuality",
            "TAA":"r.TemporalAA.Quality", "Post":"sg.PostProcessQuality", "Effects":"sg.EffectsQuality"})
        self.assertIn("Actual.VideoDiffers(Edit)", settings)
        self.assertIn("Push(Saved,true);", settings.split("void Load(")[1].split("bool Save()")[0])
        save = settings.split("bool Save()")[1].split("void Defaults(")[0]
        self.assertLess(save.index("Push(Edit,false,Before)"), save.index("Files.Move("))
        self.assertIn("ReplaceCurrentPriorityAndTag(*Before[I])", save)

    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_dx11_apply_and_launch_readback(self):
        settings = (HERE / "WLGSettings.h").read_text(encoding="utf-8")
        options = settings[settings.index("namespace WLGOptions"):settings.index("class FWLGSettings")]
        menu = (HERE / "WLGMenu.h").read_text(encoding="utf-8")
        labels = menu[menu.index("        if (I==Limit && V.FreeCap"):menu.index("        if (I==Gamma)")]
        save = settings[settings.index("    bool Save()"):]
        fields = save[save.index("        for(int I=0;I<Count;++I)"):save.index("        if (SaveVideo)")]
        push = settings[settings.index("    void Refresh("):settings.index("    void Use(")]
        launch = settings[settings.index("    void FinishLaunch("):settings.index("    const TArray<FIntPoint>& Sizes()")]
        run_cpp = runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"]
        run_cpp(r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <map>
#include <string>
#include <cstdio>
#define UE_ARRAY_COUNT(a) (sizeof(a)/sizeof((a)[0]))
#define TEXT(x) x
#define UE_LOG(...)
using TCHAR=char; using FString=std::string; using int32=int;
struct FIntPoint {
    int X,Y;
    static const FIntPoint ZeroValue;
    bool operator==(const FIntPoint&)const=default;
};
const FIntPoint FIntPoint::ZeroValue{};
namespace FMath {
    double Abs(double v){return std::abs(v);}
    int RoundToInt(double v){return int(std::round(v));}
    int Clamp(int x,int a,int b){return std::clamp(x,a,b);}
    double Clamp(double x,double a,double b){return std::clamp(x,a,b);}
}
enum {ECVF_CreatedFromIni,ECVF_ReadOnly,ECVF_SetByConsole};
struct IConsoleVariable {
    double raw=0;
    bool reject=false;
    bool TestFlags(int)const{return false;}
    int GetInt()const{return int(raw);}
    float GetFloat()const{return float(raw);}
    FString GetString()const{return std::to_string(raw);}
    void Set(double x,int){if(!reject)raw=x;}
    void ReplaceCurrentPriorityAndTag(double x){raw=x;}
};
struct IConsoleManager {
    std::map<FString,IConsoleVariable> vars;
    static IConsoleManager& Get(){static IConsoleManager c;return c;}
    IConsoleVariable* FindConsoleVariable(const char* key){
        return vars.count(key)?&vars.at(key):nullptr;
    }
    void CallAllConsoleVariableSinks(){}
};
struct Engine {
    Engine* GetGameUserSettings(){return this;}
    bool IsDynamicResolutionEnabled(){return false;}
} *GEngine=nullptr;
int GFrameCounter=0;
""" + options + r"""
using namespace WLGOptions;
struct Probe {
    bool Present[Count]{},Applied[Count]{},Stored[Count]{},PIE=false,VideoStored=false;
    int LaunchFrame=0;
    FValues Saved,Edit;
    bool ReadVideo(FValues&){return false;}
    bool FitsWindow(FIntPoint){return true;}
    struct {void AddUnique(FIntPoint){}} Window;
""" + push + launch + r"""
    FString Label(int I)const{
        const auto& V=Edit;
        int N=V[I];
        auto T=[](const char*,const char* en){return FString(en);};
        auto Print=[](const char* f,auto v){char b[64];std::snprintf(b,sizeof(b),f,v);return FString(b);};
""" + labels.replace("FString::Printf", "Print") + r"""
        return {};
    }
    int Preference[Count]{};
    auto Fields()const{
        struct FString {
            int value;
            int operator*()const{return value;}
            static FString FromInt(int v){return {v};}
        };
        struct Ini {
            std::map<std::string,int> values;
            void SetString(int,const char* key,int v){values[key]=v;}
        } File;
        int Section=0;
        bool SaveVideo=false;
""" + fields + r"""
        return File.values;
    }
};
int main(){
    Probe p;
    auto& vars=IConsoleManager::Get().vars;
    vars["r.AntiAliasingMethod"].raw=2;
    for(int i=0;i<Count;++i) {
        p.Saved[i]=Rows[i].Default;
        if(Rows[i].Variable) vars[Rows[i].Variable].raw=Target(i,p.Saved[i]);
    }
    p.BeginEdit();
    for(int i=Percent;i<Master;++i) {
        assert(p.Available(i));
        for(int n=Rows[i].Lo;n<=Rows[i].Hi;n+=Rows[i].Step) {
            p.Edit[i]=n;
            assert(p.Push(p.Edit,false));
            assert(std::abs(Variable(i)->GetFloat()-Target(i,n))<.001);
            assert(ReadValue(i,Variable(i)->GetFloat(),-1)==n);
            p.Saved=p.Edit;
            p.Stored[i]=true;
            Variable(i)->raw=-8;
            assert(p.Push(p.Saved,true));
            assert(ReadValue(i,Variable(i)->GetFloat(),-1)==n);
        }
    }
    assert(Target(Gamma,Rows[Gamma].Lo)==0 && Target(Limit,8)==0);
    p.Saved[Limit]=5; p.LaunchFrame=3;
    Variable(Limit)->raw=60;
    p.BeginEdit();
    assert(p.Edit[Limit]==5);
    p.Edit[Percent]=55;
    GFrameCounter=3;p.FinishLaunch();
    assert(Variable(Limit)->GetInt()==144 && p.Edit[Percent]==55);
    // A console override survives edits to unrelated options. Both the
    // wheel and the keyboard find the next stop on the same grid as a drag.
    Variable(Limit)->raw=50;
    Variable(Percent)->raw=66.67;
    p.BeginEdit();
    assert(p.Edit.FreeCap==50 && std::abs(p.Edit.FreeScale-66.67)<.001);
    assert(p.Label(Limit)=="50 FPS" && p.Label(Percent)=="66.67%");
    assert(!p.Edit.Differs(p.Saved));
    assert(Caps[Adjusted(p.Edit,Limit,-1,-1)]==30 && Caps[Adjusted(p.Edit,Limit,1,-1)]==60);
    assert(Adjusted(p.Edit,Percent,-1,-1)==65 && Adjusted(p.Edit,Percent,1,-1)==70);
    assert(Adjusted(p.Edit,Percent,0,(70.-25.)/75.)==70);
    p.Preference[Limit]=5; p.Preference[Percent]=85;
    p.Edit[Master]=35;
    auto fields=p.Fields();
    assert(fields.at("Master")==35 && fields.at("FPS")==5 && fields.at("Render")==85);
    p.Stored[Limit]=p.Stored[Percent]=false;
    assert(!p.Fields().count("FPS") && !p.Fields().count("Render"));
    assert(p.Push(p.Edit,false));
    assert(Variable(Limit)->raw==50 && Variable(Percent)->raw==66.67);
    for(double external:{-1.,0.,24.,67.,69.8,100.2,135.}) {
        Variable(Percent)->raw=external;
        p.BeginEdit();
        assert(p.Edit.FreeScale==(external<=0.?0.:double(float(external))));
        if(external<=0.) assert(p.Label(Percent)=="Auto");
        for(int step:{-1,1}){
            int n=Adjusted(p.Edit,Percent,step,-1);
            assert(n>=25&&n<=100&&n%5==0);
            if(external==69.8) assert(n==(step<0?65:70));
        }
        p.Edit.Choose(Percent,100);
        assert(p.Edit.Differs(p.Saved)&&p.Push(p.Edit,false));
        assert(Variable(Percent)->raw==100);
    }
    p.BeginEdit();
    p.Edit.Choose(Limit,1); // explicit 60 even though the old fallback index was 1
    assert(p.Edit.Differs(p.Saved)&&p.Push(p.Edit,false)&&Variable(Limit)->raw==60);
    assert(p.Fields().at("FPS")==1 && p.Label(Limit)=="60 FPS");
    p.BeginEdit();
    p.Edit.Choose(Percent,55);
    Variable(Percent)->reject=true;
    assert(!p.Push(p.Edit,false));
    vars["r.AntiAliasingMethod"].raw=4;
    vars["r.DynamicRes.OperationMode"].raw=2;
    vars.erase("sg.ShadowQuality");
    p.BeginEdit();
    assert(!p.Available(AA)&&!p.Available(Percent)&&!p.Available(Shadow));
}
""")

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
            if path.name == "WLGRetro.h":
                # The cabinet draws its own pixel alphabet and bilingual captions.
                code = path.read_text(encoding="utf-8")
                alphabet = re.search(r'Letters\[\]=L"([^"]+)"', code).group(1)
                strings.remove(alphabet)
                pairs = re.findall(r'English\s*\?\s*L"([A-Z !]+)"\s*:\s*L"([^"]+)"', code)
                self.assertCountEqual([ru for en, ru in pairs], strings)
                for en, ru in pairs:
                    self.assertTrue(set(en + ru).issubset(alphabet))
                continue
            missing = {s for s in strings if s not in dynamic and f'TEXT("{s}")' not in words}
            self.assertFalse(missing, f"{path.name}: {missing}")

    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_live_gain_restore_and_new_clips(self):
        run_cpp = runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"]
        code = (HERE / "WLGSoundMix.h").read_text(encoding="utf-8")
        tv = (HERE / "WLGTelevision.h").read_text(encoding="utf-8")
        movie_gain = re.search(r"static constexpr float MovieGain\s*=\s*[^;]+;", tv)[0]
        self.assertIn("WLGSoundMix::Track(Audio->GetAudioComponent(),WLGSoundMix::Effects,MovieGain);", tv)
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
""" + code[code.index("namespace WLGSoundMix"):] + movie_gain + r"""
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
    UAudioComponent Clips[5];
    for (auto& Clip : Clips) {
        Track(&Clip, Effects, MovieGain);
        assert(Clip.Value>.22799f && Clip.Value<.22801f);
    }
    Set(.5f,1.f,1.f);
    Set(.5f,1.f,1.f);
    for (auto& Clip : Clips) assert(Clip.Value>.11399f && Clip.Value<.11401f);
    assert(Song.Value==.18f && Actor.Value==.8f && Steps.Value==.25f);
}
""")

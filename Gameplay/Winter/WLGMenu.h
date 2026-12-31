#pragma once
#include "WLGSettings.h"
#include "WLGIceRim.h"
#include "WLGTitleScene.h"
#include "WLGJuiceAudio.h"
#include "WLGRecordings.h"
#include "ImageUtils.h"
#include "HAL/PlatformProcess.h"
#include "Misc/ConfigCacheIni.h"
#include "Engine/Texture2D.h"
#include "UObject/StrongObjectPtr.h"
#include "Kismet/GameplayStatics.h"
#include "WLGStream.h"

// The same local coordinates are used for drawing, focus and mouse hits.
// The simulation is paused. Poll controls at the beginning of the world tick,
// which still runs during pause, using real time for display-mode recovery.
class FWLGMenu
{
    enum class EModal { None, Video, Exit };
    FWLGSettings Settings;
    FWLGJuiceAudio TitleSound;
    TWeakObjectPtr<APlayerController> Viewer;
    EModal Modal=EModal::None;
    int Tab=0,Focus=0,Drag=-1,Hover=-1;
    double End=0.,SavedUntil=0.,Repeat=0.;
    bool ReturningToTitle=false;
    enum class ECover { None, Title, Depart, Options, About };
    ECover Cover=ECover::None;
    static constexpr const TCHAR* GameTitle=TEXT("За дровами с огоньком");
    TStrongObjectPtr<UTexture2D> Card,Leaf,Logo,GitHubMark;
    double Departure=0.,Reveal=0.;
    int Choice=0,BeforeLink=-1;
    FString Version;
    static constexpr int TitleItems=5;
    static const TCHAR* Link(int Index)
    {
        if (Index==4) return TEXT("https://github.com/DRDRBANR/WLG-Forest");
        return nullptr;
    }
    struct FTitleLayout
    {
        double X,Y,Step,K,Right,Bottom;
        FTitleLayout(double W,double H)
        {
            K=FMath::Min(W/1280.,H/720.);
            Right=W-32.*K; Bottom=H-32.*K;
            X=(W-1280.*K)*.5+133.*K; Y=(H-720.*K)*.5+385.*K; Step=57.*K;
        }
        int Hit(double U,double V) const
        {
            if (K<=0.) return -1;
            if (U>=Right-124.*K && U<=Right && FMath::Abs(V-(Bottom-13.*K))<21.*K) return 4;
            if (U<X-42.*K || U>X+383.*K) return -1;
            for (int I=0;I<4;++I)
                if (FMath::Abs(V-Y-Step*I)<Step*.46) return I;
            return -1;
        }
    };
    void ReadCard()
    {
        FString Root=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir());
        FPaths::NormalizeDirectoryName(Root);
        for (int I=0;I<6;++I)
        {
            const FString Path=Root/TEXT("Design/Exports/LS_Apartment/Art/Title.png");
            if (FPaths::FileExists(Path))
            {
                const FString RoomPath=FPaths::GetPath(Path)/TEXT("TitleRoom.png");
                const FString LeafPath=FPaths::GetPath(Path)/TEXT("TitleLeaf.png");
                if (FPaths::FileExists(RoomPath) && FPaths::FileExists(LeafPath))
                {
                    Card.Reset(FImageUtils::ImportFileAsTexture2D(RoomPath));
                    Leaf.Reset(FImageUtils::ImportFileAsTexture2D(LeafPath));
                }
                if (!Card.IsValid() || !Leaf.IsValid())
                {
                    Leaf.Reset();
                    Card.Reset(FImageUtils::ImportFileAsTexture2D(Path));
                }
                const FString LogoPath=FPaths::GetPath(Path)/TEXT("Logo.png");
                if (FPaths::FileExists(LogoPath)) Logo.Reset(FImageUtils::ImportFileAsTexture2D(LogoPath));
                const FString Badge=FPaths::GetPath(Path)/TEXT("GitHub.png");
                if (FPaths::FileExists(Badge)) GitHubMark.Reset(FImageUtils::ImportFileAsTexture2D(Badge));
                break;
            }
            Root=FPaths::GetPath(Root);
        }
    }
    bool Open=false,HadCursor=false,OwnPause=false,Accept=false,ReturnAfterSave=false,Error=false;
    TArray<FKey> Held;
    FVector2D LastMouse{-1.,-1.};
    static constexpr int Pages=5;
    static constexpr int Resume=10,Quit=11,ResetPage=12,Save=13,No=15,Yes=16,Row=20;
    static constexpr double Left=708.,Right=953.;
    struct FLayout
    {
        double K,X,Y;
        explicit FLayout(double W,double H)
        {
            K=FMath::Max(.01,FMath::Min(W/1230.,H/700.));
            X=(W-1120.*K)*.5; Y=(H-610.*K)*.5;
        }
        FVector2D At(double U,double V) const {return {X+U*K,Y+V*K};}
    };
    static_assert(UE_ARRAY_COUNT(WLGOptions::First)==Pages+1);
    int Option(int Index) const
    {
        for (int I=WLGOptions::First[Tab];I<WLGOptions::First[Tab+1];++I)
            if (Settings.Available(I) && Index--==0) return I;
        return -1;
    }
    int NumRows() const
    {
        int N=0;
        for (int I=WLGOptions::First[Tab];I<WLGOptions::First[Tab+1];++I)
            if (Settings.Available(I)) ++N;
        return N;
    }
    int Hit(double X,double Y) const
    {
        if (Modal!=EModal::None)
        {
            if (Y<341. || Y>393.) return -1;
            return X>=323 && X<549 ? No : X>=569 && X<=797 ? Yes : -1;
        }
        if (X>=23. && X<=291.)
        {
            if (Y>=137. && Y<377.) return int((Y-137.)/48.);
            if (Y>=464. && Y<=514.) return Resume;
            if (Y>=523. && Y<=573.) return Quit;
        }
        if (X>=341. && X<=1084.)
        {
            if (Y>=111. && Y<111.+NumRows()*58.) return Row+int((Y-111.)/58.);
            if (Y>=513 && Y<=571) return X>=852 ? Save : X<591 ? ResetPage : -1;
        }
        return -1;
    }
    void Show(APlayerController* PC)
    {
        if (PC->IsPaused()) return;
        OwnPause=PC->SetPause(true);
        if (!OwnPause) return;
        Open=true;
        HadCursor=PC->ShouldShowMouseCursor();
        PC->SetShowMouseCursor(true);
        PC->SetInputMode(FInputModeGameAndUI().SetHideCursorDuringCapture(false).SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock));
        PC->FlushPressedKeys();
        BeginOptions();
        UE_LOG(LogTemp,Display,TEXT("WLG_MENU open"));
    }
    void BeginOptions()
    {
        Settings.BeginEdit();
        // Both the title and pause menu start on master volume.
        Tab=Pages-1;
        Focus=0;
        static_assert(WLGOptions::First[Pages-1]==WLGOptions::Master);
        Hover=Drag=-1;
        LastMouse={-1.,-1.};
        SavedUntil=Repeat=0.;
        Error=ReturnAfterSave=false;
        Modal=EModal::None;
    }
    void Revert()
    {
        if (Modal==EModal::Video)
        {
            Settings.Video(Settings.Saved);
            Settings.Edit.Pixels=Settings.Saved.Pixels;
            Settings.Edit[WLGOptions::Mode]=Settings.Saved[WLGOptions::Mode];
            UE_LOG(LogTemp,Display,TEXT("WLG_MENU reverted display"));
        }
        ReturnAfterSave=false;
        Modal=EModal::None;
        Hover=Drag=-1;
    }
    void Close()
    {
        Revert();
        Settings.Edit=Settings.Saved;
        if (Cover==ECover::Options)
        {
            Settings.Audio(Settings.Saved);
            Cover=ECover::Title;
            Choice=1;
            return;
        }
        Open=false;
        Settings.Audio(Settings.Saved);
        if (auto* PC=Viewer.Get())
        {
            PC->SetShowMouseCursor(HadCursor);
            if (!HadCursor) PC->SetInputMode(FInputModeGameOnly());
            else PC->SetInputMode(FInputModeGameAndUI().SetHideCursorDuringCapture(false));
            PC->FlushPressedKeys();
            if (OwnPause) PC->SetPause(false);
        }
        OwnPause=false;
        UE_LOG(LogTemp,Display,TEXT("WLG_MENU closed"));
    }
    void Commit()
    {
        Error=!Settings.Save();
        if (Error) {Revert();return;}
        Modal=EModal::None;
        SavedUntil=FPlatformTime::Seconds()+1.6;
        Hover=Drag=-1;
        if (ReturnAfterSave) Close();
    }
    void Apply(bool ResumeAfter)
    {
        ReturnAfterSave=ResumeAfter;
        if (!Settings.Edit.Differs(Settings.Saved)) {if (ResumeAfter) Close();return;}
        if (Settings.Edit.VideoDiffers(Settings.Saved))
        {
            Settings.Video(Settings.Edit);
            Modal=EModal::Video;
            End=FPlatformTime::Seconds()+15.;
            Accept=false;Hover=Drag=-1;
            UE_LOG(LogTemp,Display,TEXT("WLG_MENU preview %dx%d"),Settings.Edit.Pixels.X,Settings.Edit.Pixels.Y);
        }
        else Commit();
    }
    void Adjust(int Id,int Step,double Fraction=-1.)
    {
        using namespace WLGOptions;
        if (Settings.Locked(Id)) return;
        auto& V=Settings.Edit;
        Error=false; SavedUntil=0.;
        if (Id==Resolution)
        {
            const auto& List=Settings.Sizes();
            const int N=List.Num();
            V.Pixels=List[(FMath::Max(0,List.IndexOfByKey(V.Pixels))+Step+N)%N];
        }
        else V.Choose(Id,Adjusted(V,Id,Step,Fraction));
        if (Id==Mode) Settings.Fit();
        if (Id>=Master) Settings.Audio(V);
    }
    void Action(int Id,double X)
    {
        using namespace WLGOptions;
        if (Modal!=EModal::None)
        {
            if (Id==No) Revert();
            if (Id!=Yes) return;
            if (Modal==EModal::Video) {Commit();return;}
            auto* PC=Viewer.Get();
            Close();
            UE_LOG(LogTemp,Display,TEXT("WLG_MENU quit confirmed"));
            if (PC) UKismetSystemLibrary::QuitGame(PC,PC,EQuitPreference::Quit,false);
            return;
        }
        if (Id<0) return;
        if (Id<Pages) {Tab=Id;Focus=0;Drag=-1;return;}
        if (Id==Resume) Apply(true);
        else if (Id==Quit) {Modal=EModal::Exit;Accept=false;Drag=Hover=-1;}
        else if (Id==Save) Apply(false);
        else if (Id==ResetPage)
        {
            for(int I=0;I<NumRows();++I) Settings.Defaults(Option(I));
            Settings.Audio(Settings.Edit);
            SavedUntil=0.;
        }
        else if (Id>=Row)
        {
            Focus=Id-Row;
            const int I=Option(Focus);
            if (I<0 || Settings.Locked(I)) return;
            // The description and the value are focus targets only.
            if (Slider(I))
            {
                if (X>=Left-10. && X<=Right+10.) Drag=I;
            }
            else if (FMath::Abs(X-707.)<=24.) Adjust(I,-1);
            else if (FMath::Abs(X-1057.)<=24.) Adjust(I,1);
        }
    }
public:
    bool InspectingItem=false;
    bool Visible()const {return Open || Title();}
    bool Title() const { return Cover!=ECover::None; }
    void AfterCredits(APlayerController* PC)
    {
        if (ReturningToTitle) return;
        // The finale still owns the camera and input. Recreate the story
        // world through the normal title path, with a fresh inventory.
        UWorld* W=PC->GetWorld();
        if (!W || W->bIsTearingDown) return;
        ReturningToTitle=true;
        PC->FlushPressedKeys();
        const FString Level=UGameplayStatics::GetCurrentLevelName(W,true);
        UE_LOG(LogTemp,Display,TEXT("WLG_MENU credits return to title"));
        UGameplayStatics::OpenLevel(W,FName(*Level),true);
    }
    void Bind(APlayerController* PC)
    {
        Viewer=PC;
        Settings.Load(PC);
        if (!PC->GetWorld()->URL.HasOption(TEXT("WLGReplay")))
        {
            Version=TEXT("1.0.2");
            FString ConfigVersion;
            if (GConfig && GConfig->GetString(TEXT("/Script/EngineSettings.GeneralProjectSettings"),
                TEXT("ProjectVersion"),ConfigVersion,GGameIni) && !ConfigVersion.IsEmpty() && FPlatformProperties::RequiresCookedData())
                Version=ConfigVersion;
            ReadCard();
            Show(PC);
            Cover=ECover::Title;
            Choice=0;
            BeforeLink=-1;
            UE_LOG(LogTemp,Display,TEXT("WLG_MENU title art=%d logo=%d hinge=%d"),int32(Card.IsValid()),int32(Logo.IsValid()),int32(Leaf.IsValid()));
        }
    }
    void Reset()
    {
        Card.Reset();
        Leaf.Reset();
        Logo.Reset();
        GitHubMark.Reset();
        TitleSound.Reset();
        Departure=Reveal=0.;
        Cover=ECover::None;
        if (Open && Viewer.IsValid() && Viewer->GetWorld() && !Viewer->GetWorld()->bIsTearingDown) Close();
        Settings.Release();
        Held.Reset();
        Viewer.Reset();
        InspectingItem=ReturningToTitle=Open=OwnPause=false;
        Modal=EModal::None;
    }
    void Tick(UWorld* W,ELevelTick Type,float FrameSeconds)
    {
        auto* PC=Viewer.Get();
        if (!PC || PC->GetWorld()!=W || Type==LEVELTICK_ViewportsOnly || W->bIsTearingDown) return;
        if (ReturningToTitle) return;
        Settings.FinishLaunch();
        if (Reveal>0. && !Visible() && Type==LEVELTICK_All)
            Reveal=FMath::Max(0.,Reveal-FMath::Clamp(double(FrameSeconds),0.,.05));
        // A held key can emit IE_Pressed on successive ticks after a focus
        // change. Consume one edge until release, even across a pause/resume.
        Held.RemoveAllSwap([PC](const FKey& K){return !PC->IsInputKeyDown(K) && !PC->WasInputKeyJustPressed(K);});
        auto Key=[this,PC](const FKey& K)
        {
            if (!PC->WasInputKeyJustPressed(K) || Held.Contains(K)) return false;
            Held.Add(K);
            return true;
        };
        if (Title())
        {
            if (!Open) { Show(PC); if (!Open) return; }
            WLGRecordings::Tick(false);
            if (Cover==ECover::Depart)
            {
                if (FPlatformTime::Seconds()-Departure>=FWLGTitleScene::Duration)
                {
                    Cover=ECover::None;
                    Card.Reset();
                    Leaf.Reset();
                    Logo.Reset();
                    GitHubMark.Reset();
                    Reveal=.94;
                    Close();
                }
                return;
            }
            if (Cover==ECover::About)
            {
                if (Key(EKeys::Escape) || Key(EKeys::Enter) || Key(EKeys::LeftMouseButton))
                    Cover=ECover::Title;
                return;
            }
            if (Cover==ECover::Title)
            {
                int32 Wd=0,Ht=0;
                PC->GetViewportSize(Wd,Ht);
                double X=0.,Y=0.;
                const int Over=PC->GetMousePosition(X,Y) ? FTitleLayout(Wd,Ht).Hit(X,Y) : -1;
                const FVector2D Mouse(X,Y);
                if (!LastMouse.Equals(Mouse,.5))
                {
                    if (Over==4 && Choice!=4) BeforeLink=Choice;
                    if (Over>=0) Choice=Over;
                    else if (Choice==4 && BeforeLink>=0) Choice=BeforeLink;
                    if (Over!=4) BeforeLink=-1;
                }
                LastMouse=Mouse;
                if (Key(EKeys::Up) || Key(EKeys::W)) Choice=(Choice+TitleItems-1)%TitleItems;
                if (Key(EKeys::Down) || Key(EKeys::S) || Key(EKeys::Tab)) Choice=(Choice+1)%TitleItems;
                if (Choice!=4) BeforeLink=-1;
                const int Pick=Key(EKeys::LeftMouseButton) ? Over : Key(EKeys::Enter) ? Choice : -1;
                if (Pick<0) return;
                UE_LOG(LogTemp,Display,TEXT("WLG_MENU title pick=%d"),Pick);
                if (Pick==0)
                {
                    Departure=FPlatformTime::Seconds();
                    Cover=ECover::Depart;
                    TitleSound.TitleDoor(W);
                    PC->SetShowMouseCursor(false);
                }
                else if (Pick==1)
                {
                    Cover=ECover::Options;
                    BeginOptions();
                }
                else if (Pick==2) Cover=ECover::About;
                else if (Pick==3) UKismetSystemLibrary::QuitGame(PC,PC,EQuitPreference::Quit,false);
                else if (const TCHAR* URL=Link(Pick))
                {
                    FString Failure;
                    FPlatformProcess::LaunchURL(URL,nullptr,&Failure);
                    if (!Failure.IsEmpty()) UE_LOG(LogTemp,Warning,TEXT("WLG_MENU link failed %s"),*Failure);
                }
                return;
            }
        }
        const bool Toggle=(Key(EKeys::Escape) && !InspectingItem) || Key(EKeys::P);
        if (!Open) {if (Toggle) Show(PC);return;}
        const double Now=FPlatformTime::Seconds();
        if (Toggle || (Modal==EModal::Video && Now>=End))
        {
            if (Modal!=EModal::None) Revert();
            else Close();
            return;
        }
        int32 Width=0,Height=0;
        PC->GetViewportSize(Width,Height);
        const FLayout Layout(Width,Height);
        double X=0.,Y=0.;
        const bool Point=PC->GetMousePosition(X,Y);
        const FVector2D Mouse(X,Y);
        X=(X-Layout.X)/Layout.K; Y=(Y-Layout.Y)/Layout.K;
        const int Button=Point ? Hit(X,Y) : -1;
        if (Point && LastMouse.X<0.) LastMouse=Mouse;
        if (!Point) {Hover=-1;LastMouse={-1.,-1.};}
        else if (!LastMouse.Equals(Mouse,.5))
        {
            Hover=Button;
            LastMouse=Mouse;
            if (Hover>=Row && Drag<0) Focus=Hover-Row;
            if (Hover==Yes || Hover==No) Accept=Hover==Yes;
        }
        if (Modal!=EModal::None)
        {
            if (Key(EKeys::Left) || Key(EKeys::Right) || Key(EKeys::Tab)) {Accept=!Accept;Hover=-1;}
            if (Key(EKeys::Enter)) Action(Accept ? Yes : No,X);
            else if (Key(EKeys::LeftMouseButton)) Action(Button,X);
            return;
        }
        if (Key(EKeys::LeftMouseButton)) Action(Button,X);
        if (Drag>=0 && Point) Adjust(Drag,0,FMath::Clamp((X-Left)/(Right-Left),0.,1.));
        if (!PC->IsInputKeyDown(EKeys::LeftMouseButton)) Drag=-1;
        if (!Open || Modal!=EModal::None || Drag>=0) return;
        if (Key(EKeys::Enter)) {Apply(false);return;}
        if (Key(EKeys::Q)) {Action(Quit,X);return;}
        if (Key(EKeys::Tab)) {Action((Tab+(PC->IsInputKeyDown(EKeys::LeftShift)?Pages-1:1))%Pages,X);Hover=-1;}
        auto Pulse=[&](const FKey& K)
        {
            if (Key(K)) {Repeat=Now+.36;return true;}
            if (PC->IsInputKeyDown(K) && Now>=Repeat) {Repeat=Now+.095;return true;}
            return false;
        };
        if (NumRows()==0) return;
        Focus=FMath::Clamp(Focus,0,NumRows()-1);
        const int Direction=int(Pulse(EKeys::Down))-int(Pulse(EKeys::Up));
        if (Direction) {Focus=(Focus+Direction+NumRows())%NumRows();Hover=-1;}
        // A wheel event belongs to the pointer even if the keyboard moved focus.
        const int Wheel=int(PC->WasInputKeyJustPressed(EKeys::MouseScrollUp))
            -int(PC->WasInputKeyJustPressed(EKeys::MouseScrollDown));
        if (Wheel)
        {
            if (Button>=Row && Button<Row+NumRows())
            {
                Hover=Button;
                Focus=Button-Row;
                Adjust(Option(Focus),Wheel);
            }
            return;
        }
        const int Step=int(Pulse(EKeys::Right))-int(Pulse(EKeys::Left));
        if (Step) {Adjust(Option(Focus),Step);Hover=-1;}
    }
private:
    FString T(const TCHAR* Ru,const TCHAR* En) const
    {
        const int L=Settings.Edit[WLGOptions::Language];
        return L==1 ? FString(En) : L==2 ? WLGWords::Cipher(Ru) : FString(Ru);
    }
    FString LanguageName()const
    {
        constexpr const TCHAR* Names[]={TEXT("Русский"),TEXT("English"),TEXT("Нейросеть")};
        return Names[Settings.Edit[WLGOptions::Language]];
    }
    FString Format(int I) const
    {
        using namespace WLGOptions;
        const auto& V=Settings.Edit;
        const int N=V[I];
        if (I==Language) return LanguageName();
        if (I==Resolution) return FString::Printf(TEXT("%d × %d"),V.Pixels.X,V.Pixels.Y);
        if (I==Mode)
            return Settings.PIE ? T(TEXT("Окно Play"),TEXT("Play viewport")) :
                N==0 ? T(TEXT("Полный экран"),TEXT("Fullscreen")) :
                N==1 ? T(TEXT("Без рамки"),TEXT("Borderless")) : T(TEXT("В окне"),TEXT("Windowed"));
        if (I==Limit && V.FreeCap>0.)
            return V.FreeCap==FMath::RoundToInt(V.FreeCap) ? FString::Printf(TEXT("%.0f FPS"),V.FreeCap) :
                FString::Printf(TEXT("%.2f FPS"),V.FreeCap);
        if (I==Percent && V.FreeScale>=0.)
            return V.FreeScale==0. ? T(TEXT("Авто"),TEXT("Auto")) : FString::Printf(TEXT("%.2f%%"),V.FreeScale);
        if (I==Limit) return Caps[N] ? FString::Printf(TEXT("%d FPS"),Caps[N]) : T(TEXT("Без лимита"),TEXT("Unlimited"));
        if (I==Gamma) return N==Rows[Gamma].Lo ? T(TEXT("Авто"),TEXT("Auto")) :
            FString::Printf(TEXT("%.1f"),N*.1);
        if (I==Angle) return FString::Printf(TEXT("%d°"),N);
        if (Slider(I)) return FString::Printf(TEXT("%d%%"),N);
        if (Rows[I].Hi==1) return N ? T(TEXT("Вкл."),TEXT("On")) : T(TEXT("Выкл."),TEXT("Off"));
        constexpr const TCHAR* Ru[]={TEXT("Низкое"),TEXT("Среднее"),TEXT("Высокое"),TEXT("Эпическое"),TEXT("Кино")};
        constexpr const TCHAR* En[]={TEXT("Low"),TEXT("Medium"),TEXT("High"),TEXT("Epic"),TEXT("Cinematic")};
        return T(Ru[N],En[N]);
    }

    struct FPainter
    {
        UCanvas* C;
        FLayout L;
        static FLinearColor Color(uint32 V)
        {
            return FLinearColor::FromSRGBColor(FColor(uint8(V>>24),uint8(V>>16),uint8(V>>8),uint8(V)));
        }
        void Box(double X,double Y,double W,double H,uint32 Ink)const
        {
            C->K2_DrawTexture(nullptr,L.At(X,Y),FVector2D(W*L.K,H*L.K),{0,0},{1,1},Color(Ink),BLEND_Translucent);
        }
        void Line(double X,double Y,double U,double V,double Thick,uint32 Ink)const
        {
            C->K2_DrawLine(L.At(X,Y),L.At(U,V),float(FMath::Max(1.,L.K*Thick)),Color(Ink));
        }
        void Label(const FString& S,double X,double Y,double H,double Width,uint32 Ink,bool Center=false)const
        {
            WLGStream::RawText(C,S,L.At(X,Y),H*L.K,Width*L.K,Color(Ink),Center);
        }
        void Chevron(double X,double Y,double D,uint32 Ink)const
        {
            Line(X-3*D,Y-6,X+3*D,Y,2,Ink);
            Line(X+3*D,Y,X-3*D,Y+6,2,Ink);
        }
        // A warm glint with curved, tapering points and two smaller flecks.
        // Work in screen pixels here so the title and pause layouts can share it.
        void SparkleAt(FVector2D Origin,double Radius,double Time)const
        {
            using V=FVector2D;
            TArray<FCanvasUVTri> Tris;
            Tris.Reserve(84);
            auto Face=[&](V A,V B,V D,FLinearColor Core,FLinearColor Edge)
            {
                auto& F=Tris.AddDefaulted_GetRef();
                F.V0_Pos=A; F.V1_Pos=B; F.V2_Pos=D;
                F.V0_Color=Core; F.V1_Color=F.V2_Color=Edge;
            };
            const double Pulse=FMath::Sin(2.8*Time);
            const double R=Radius*(1.+.085*Pulse);
            const FLinearColor Warm=Color(0xffac4994),Clear=Color(0xff922900);
            V Prev(1.,0.);
            for (int I=1;I<=20;++I)
            {
                const double Angle=I*(UE_PI/10.);
                const V Next(FMath::Cos(Angle),FMath::Sin(Angle));
                Face(Origin,Origin+Prev*(R*1.72),Origin+Next*(R*1.72),Warm,Clear);
                Prev=Next;
            }
            auto Glint=[&](V Mid,double Size,double Tilt,int Steps)
            {
                const V Up(Tilt*Size,-Size),Side(Size*.78,Tilt*Size*.78);
                const V Tips[]={Up,Side,-Up,-Side,Up};
                const FLinearColor Core=Color(0xfffff2ff),Tip=Color(0xffcd74ff);
                for (int I=0;I<4;++I)
                {
                    V From=Mid+Tips[I];
                    for (int J=1;J<=Steps;++J)
                    {
                        const double T=double(J)/Steps;
                        const V To=Mid+Tips[I]*((1.-T)*(1.-T))+Tips[I+1]*(T*T);
                        Face(Mid,From,To,Core,Tip);
                        From=To;
                    }
                }
            };
            Glint(Origin,R,.14,8);
            Glint(Origin+V(-.82,-.68)*Radius,Radius*(.28-.06*Pulse),-.2,4);
            Glint(Origin+V(.74,.58)*Radius,Radius*(.19+.055*Pulse),.08,4);
            FWLGIceRim::Paint(C,MoveTemp(Tris));
        }
        void Sparkle(double X,double Y,double Radius,double Time)const
        {
            SparkleAt(L.At(X,Y),Radius*L.K,Time);
        }
    };
public:
    void DrawArrival(UCanvas* C) const
    {
        if (Reveal<=0. || Visible()) return;
        const float Glow=float(FMath::SmoothStep(0.,.90,Reveal));
        C->K2_DrawTexture(nullptr,{0,0},{double(C->SizeX),double(C->SizeY)},{0,0},{1,1},
                          {1.f,1.f,1.f,Glow},BLEND_Translucent);
    }
    void Draw(UCanvas* C) const
    {
        using namespace WLGOptions;
        const FPainter P{C,FLayout(C->SizeX,C->SizeY)};
        constexpr uint32 White=0xf5f2eaff,Gold=0xffd18aff;
        constexpr const TCHAR* Ru[]={TEXT("Игра"),TEXT("Экран"),TEXT("Графика"),TEXT("Эффекты"),TEXT("Звук")};
        constexpr const TCHAR* En[]={TEXT("Game"),TEXT("Display"),TEXT("Graphics"),TEXT("Effects"),TEXT("Audio")};
        const double Now=FPlatformTime::Seconds();
        auto Shade=[&](uint32 Ink){C->K2_DrawTexture(nullptr,{0,0},{double(C->SizeX),double(C->SizeY)},{0,0},{1,1},P.Color(Ink),BLEND_Translucent);};
        if (Title())
        {
            const double W=C->SizeX,H=C->SizeY;
            const FTitleLayout L(W,H);
            const bool Flying=Cover==ECover::Depart;
            const double TravelTime=Flying ? FMath::Clamp((Now-Departure)/FWLGTitleScene::Duration,0.,1.) : 0.;
            Shade(0x0b192bff);
            if (auto* Art=Card.Get()) FWLGTitleScene::Draw(C,Art,Leaf.Get(),Now,TravelTime);
            if (Flying)
            {
                const float Glow=float(FMath::SmoothStep(.78,.985,TravelTime));
                C->K2_DrawTexture(nullptr,{0,0},{W,H},{0,0},{1,1},{1.f,1.f,1.f,Glow},BLEND_Translucent);
                return;
            }
            if (Cover==ECover::Title)
            {
                const double K=L.K;
                if (auto* Mark=Logo.Get())
                {
                    const double LogoW=620.*K;
                    const double LogoH=LogoW*Mark->GetSizeY()/Mark->GetSizeX();
                    C->K2_DrawTexture(Mark,{(W-1280.*K)*.5+42.*K,(H-720.*K)*.5+41.*K},
                                      {LogoW,LogoH},{0.,0.},{1.,1.},FLinearColor::White,BLEND_Translucent);
                }
                else WLGStream::RawText(C,GameTitle,{L.X,H*.31},54*K,541.*K,P.Color(White),false);
                const FString Labels[]={T(TEXT("Начать игру"),TEXT("Start game")),T(TEXT("Настройки"),TEXT("Settings")),
                    T(TEXT("О проекте и авторы"),TEXT("About & credits")),T(TEXT("Выйти"),TEXT("Exit"))};
                for (int I=0;I<4;++I)
                {
                    const bool Active=Choice==I;
                    const double Y=L.Y+I*L.Step;
                    if (Active) P.SparkleAt({L.X-26.*K,Y},15.*K,Now);
                    WLGStream::RawText(C,Labels[I],{L.X,Y},(Active ? 34. : 29.)*K,382.*K,
                                       P.Color(Active ? 0xffcf91ff : 0xfff0daff),false);
                }
                // A narrow ink edge keeps the lettering readable over snow.
                auto Imprint=[&](const FString& S,double X,double Y,double Font,double Width,uint32 Ink)
                {
                    for (int I=0;I<4;++I)
                    {
                        const FVector2D Offset((I&1) ? 1. : -1.,(I&2) ? 1. : -1.);
                        WLGStream::RawText(C,S,FVector2D(X,Y)+Offset*K,Font*K,Width*K,P.Color(0x102038ee));
                    }
                    WLGStream::RawText(C,S,{X,Y},Font*K,Width*K,P.Color(Ink));
                };
                Imprint(FString(TEXT("v"))+Version,L.Right-230.*K,L.Bottom-26.*K,17.,157.,White);
                Imprint(TEXT("DRDR_BANR"),L.Right-230.*K,L.Bottom-3.*K,20.,157.,White);
                const double LinkY=L.Bottom-13.*K;
                const uint32 LinkInk=Choice==4 ? Gold : White;
                if (auto* Cat=GitHubMark.Get())
                {
                    const FVector2D At(L.Right-118.*K,LinkY-13.*K),Extent(26.*K,26.*K);
                    C->K2_DrawTexture(Cat,At+FVector2D(K,K),Extent,{0.,0.},{1.,1.},P.Color(0x102038ee),BLEND_Translucent);
                    C->K2_DrawTexture(Cat,At,Extent,{0.,0.},{1.,1.},P.Color(LinkInk),BLEND_Translucent);
                }
                Imprint(TEXT("GitHub"),L.Right-45.*K,LinkY,23.,83.,LinkInk);
                if (Choice==4)
                {
                    P.SparkleAt({L.Right-135.*K,LinkY},9.*K,Now);
                    P.SparkleAt({L.Right+5.*K,LinkY-11.*K},4.5*K,Now+.85);
                    C->K2_DrawLine({L.Right-118.*K,LinkY+18.*K},{L.Right-4.*K,LinkY+18.*K},float(1.5*K),P.Color(Gold));
                }
                return;
            }
            if (Cover==ECover::About)
            {
                // The snow gets bright near the bottom. Tint only the text side
                // of the painting and let the light from the door come through.
                TArray<FCanvasUVTri> Veil;
                const double Edge=P.L.At(768.,0.).X;
                const FLinearColor Night=P.Color(0x051127ef),Clear=P.Color(0x05112700);
                const double Fold=P.L.At(475.,0.).X;
                auto Band=[&](double A,double B,FLinearColor LeftInk,FLinearColor RightInk)
                {
                    auto& Upper=Veil.AddDefaulted_GetRef();
                    Upper.V0_Pos={A,0.}; Upper.V1_Pos={B,0.}; Upper.V2_Pos={A,H};
                    Upper.V0_Color=Upper.V2_Color=LeftInk; Upper.V1_Color=RightInk;
                    auto& Lower=Veil.AddDefaulted_GetRef();
                    Lower.V0_Pos={A,H}; Lower.V1_Pos={B,0.}; Lower.V2_Pos={B,H};
                    Lower.V0_Color=LeftInk; Lower.V1_Color=Lower.V2_Color=RightInk;
                };
                Band(0.,Fold,Night,Night);
                Band(Fold,Edge,Night,Clear);
                FWLGIceRim::Paint(C,MoveTemp(Veil));
                if (auto* Mark=Logo.Get())
                {
                    const double LogoW=292.*P.L.K;
                    const double LogoH=LogoW*Mark->GetSizeY()/Mark->GetSizeX();
                    C->K2_DrawTexture(Mark,P.L.At(50.,4.),{LogoW,LogoH},{0.,0.},{1.,1.},
                                      FLinearColor::White,BLEND_Translucent);
                }
                else P.Label(GameTitle,57,79,43,534,Gold);
                P.Label(T(TEXT("Новогодняя игра для WELOVEGAMES"),TEXT("A New Year’s game for WELOVEGAMES")),57,165,27,539,White);
                P.Label(T(TEXT("Денис пошёл за дровами. Чат увязался следом."),TEXT("Denis went for firewood. Chat tagged along.")),57,198,23,542,White);
                P.Label(TEXT("DRDR_BANR"),57,254,29,475,Gold);
                P.Label(T(TEXT("Автор игры"),TEXT("Game creator")),57,283,22,510,White);
                P.Label(TEXT("ChatGPT"),57,330,27,475,Gold);
                P.Label(T(TEXT("Заставка, логотип и помощь с текстами"),TEXT("Title art, logo and writing assistance")),57,358,22,530,White);
                P.Label(TEXT("Codex"),57,404,27,475,Gold);
                P.Label(T(TEXT("Программирование, сборка и тестирование"),TEXT("Programming, builds and testing")),57,432,22,530,White);
                P.Label(TEXT("Unreal Engine 5.9   ·   Blender   ·   Logic Pro"),57,485,21,535,0xd1dfedff);
                P.Label(TEXT("Visual Studio   ·   Python   ·   Git LFS"),57,512,21,530,0xd1dfedff);
                P.Sparkle(66.,572.,11.,Now);
                P.Label(T(TEXT("Вернуться в меню"),TEXT("Back to menu")),89,572,26,437,Gold);
                return;
            }
        }
        // Options inherit the title painting. Pause inherits the current game view.
        // All coordinates below share FLayout with Hit(), including on ultrawide.
        Shade(Title() ? 0x061124df : 0x050e1ce8);
        constexpr uint32 Cream=0xfff0daff, Honey=0xffcd86ff, Frost=0xd2e1edff,
                         Quiet=0xb3c3d3ff, Ash=0x9caec0ff, Rose=0xffb3a5ff;
        const double Breath=.5+.5*FMath::Sin(2.4*Now);
        // Centred controls use RawText's built-in shadow.
        // Left-aligned type needs a small offset on snow and bright windows.
        auto Print=[&](const FString& S,double X,double Y,double H,double W,uint32 Ink)
        {
            P.Label(S,X+1.,Y+1.5,H,W,0x030916eb);
            P.Label(S,X,Y,H,W,Ink);
        };

        // Don't let the previous labels show through a confirmation prompt.
        if (Modal!=EModal::None)
        {
            const bool Video=Modal==EModal::Video;
            Shade(0x07132563);
            P.Sparkle(560.,166.,10.+2.*Breath,Now);
            P.Label(Video ? T(TEXT("Сохранить режим экрана?"),TEXT("Keep display settings?")) :
                T(TEXT("Выйти из игры?"),TEXT("Quit game?")),560,228,39,846,Cream,true);
            P.Label(Video ? T(TEXT("Вернуть прежний режим через "),TEXT("Reverting in "))+
                FString::FromInt(FMath::Max(0,FMath::CeilToInt(End-Now)))+T(TEXT(" с"),TEXT(" s")) :
                T(TEXT("Несохранённый прогресс будет потерян."),TEXT("Unsaved progress will be lost.")),
                560,285,23,888,Frost,true);
            P.Label(Video ? T(TEXT("Вернуть"),TEXT("Revert")) : T(TEXT("Отмена"),TEXT("Cancel")),
                436,367,Accept ? 24 : 27,208,Accept ? Frost : Honey,true);
            P.Label(Video ? T(TEXT("Сохранить"),TEXT("Keep")) : T(TEXT("Выйти"),TEXT("Quit")),
                683,367,Accept ? 27 : 24,211,Accept ? (Video ? Honey : Rose) : Frost,true);
            const double PickX=Accept ? 683. : 436.;
            P.Line(PickX-25.,387.,PickX+25.,387.,2.,Accept && !Video ? Rose : Honey);
            P.Label(T(TEXT("← →   Выбор       Enter   Подтвердить       Esc   Отмена"),
                      TEXT("← →   Select       Enter   Confirm       Esc   Cancel")),
                    560,457,18,825,Quiet,true);
            return;
        }

        const bool Dirty=Settings.Edit.Differs(Settings.Saved);
        Print(Title() ? T(TEXT("Настройки"),TEXT("Settings")) : T(TEXT("Пауза"),TEXT("Paused")),
              39,60,Title() ? 39 : 44,253,Cream);
        Print(T(Ru[Tab],En[Tab]),356,60,39,485,Honey);
        for (int I=0;I<Pages;++I)
        {
            const double Y=161.+48.*I;
            const bool Selected=Tab==I;
            if (Selected) P.Sparkle(39.,Y,8.+1.4*Breath,Now);
            Print(T(Ru[I],En[I]),61,Y,Selected ? 28 : 24,224,
                  Selected || Hover==I ? Honey : Frost);
            if (!Selected && Hover==I) P.Chevron(39.,Y,1.,Honey);
        }
        if (!NumRows())
            Print(T(TEXT("Нет доступных параметров"),TEXT("No settings available")),361,140,23,700,Quiet);
        for (int J=0;J<NumRows();++J)
        {
            const int I=Option(J);
            const auto& R=Rows[I];
            const double Y=140.+58.*J;
            const bool Locked=Settings.Locked(I);
            const bool Active=Drag>=0 ? Drag==I : Focus==J;
            const uint32 Ink=Locked ? Ash : Active ? Honey : Cream;
            if (Active)
            {
                if (!Locked) P.Sparkle(346.,Y,4.7+.8*Breath,Now+.9);
                else P.Chevron(346.,Y,1.,Ash);
            }
            Print(T(R.Ru,R.En),361,Y,Active ? 24.5 : 23.,309,Ink);
            if (Slider(I))
            {
                const double Ratio=FMath::Clamp(double(Settings.Edit[I]-R.Lo)/(R.Hi-R.Lo),0.,1.);
                const double Thumb=Left+(Right-Left)*Ratio;
                const uint32 Fill=Locked ? Ash : Active ? Honey : 0xffe4baff;
                // Keep the entire stroke, including the end stops, on the
                // same 708..953 scale that the mouse and drag handler use.
                P.Line(Left,Y+1.,Right,Y+1.,4.,0x0b162aff);
                P.Line(Left,Y,Right,Y,2.,0x8497aaff);
                if (Thumb>Left) P.Line(Left,Y,Thumb,Y,Active ? 3.5 : 2.5,Fill);
                const double Radius=Drag==I ? 8. : Active ? 7. : 5.;
                // A cut-glass diamond. Its centre doesn't move when focused.
                P.Line(Thumb,Y-Radius,Thumb+Radius*.72,Y,2.,Fill);
                P.Line(Thumb+Radius*.72,Y,Thumb,Y+Radius,2.,Fill);
                P.Line(Thumb,Y+Radius,Thumb-Radius*.72,Y,2.,Fill);
                P.Line(Thumb-Radius*.72,Y,Thumb,Y-Radius,2.,Fill);
                P.Line(Thumb,Y-Radius*.58,Thumb,Y+Radius*.58,Radius*.84,Active ? Cream : Fill);
                if (Active && !Locked) P.Sparkle(Thumb,Y,5.+Breath,Now+1.8);
                P.Label(Format(I),1027,Y,Active ? 25 : 23,99,Ink,true);
            }
            else
            {
                if (!Locked)
                {
                    P.Chevron(707,Y,-1.,Active ? Honey : Quiet);
                    P.Chevron(1057,Y,1.,Active ? Honey : Quiet);
                }
                P.Label(Format(I),882,Y,Active ? 25 : 23,311,Ink,true);
            }
        }
        if (Tab==1 && (Settings.PIE || Settings.Edit[Mode]==1))
            Print(Settings.PIE ? T(TEXT("Размер окна Play задаётся в редакторе"),TEXT("The editor controls the Play viewport")) :
                T(TEXT("Без рамки используется разрешение рабочего стола"),TEXT("Borderless uses the desktop resolution")),
                361,473,18.5,709,Quiet);
        if (Tab==4)
            Print(T(TEXT("Общая громкость влияет на все звуки игры."),TEXT("Master volume affects all game audio.")),
                  361,393,20,708,Frost);

        const uint32 BackInk=Hover==Resume ? Honey : Cream;
        if (Title())
            Print(Dirty ? T(TEXT("Сохранить и назад"),TEXT("Save and return")) : T(TEXT("В меню"),TEXT("Back")),
                  42,489,23,242,BackInk);
        else if (Dirty)
            Print(T(TEXT("Сохранить и играть"),TEXT("Save and resume")),42,489,23,242,BackInk);
        else
        {
            Print(T(TEXT("Продолжить"),TEXT("Resume")),42,489,24,181,BackInk);
            P.Label(Settings.PIE ? TEXT("P") : TEXT("Esc"),256,489,18,58,Quiet,true);
        }
        Print(T(TEXT("Выйти из игры"),TEXT("Quit game")),42,548,23,192,Hover==Quit ? Rose : Frost);
        P.Label(TEXT("Q"),256,548,18,43,Hover==Quit ? Rose : Quiet,true);
        P.Label(T(TEXT("Сбросить раздел"),TEXT("Reset section")),466,542,21,230,
                Hover==ResetPage ? Honey : Frost,true);
        P.Label(T(TEXT("Применить"),TEXT("Apply")),936,542,23,151,
                Hover==Save ? Cream : Dirty ? Honey : Frost,true);
        P.Label(TEXT("Enter"),1047,542,17,60,Hover==Save || Dirty ? Honey : Quiet,true);
        if (Dirty || Hover==Save) P.Sparkle(859.,542.,4.+Breath,Now+2.6);
        if (Hover==Save) P.Line(912.,562.,960.,562.,1.8,Honey);
        if (Error || Now<SavedUntil)
            P.Label(Error ? T(TEXT("Не удалось применить"),TEXT("Could not apply")) : T(TEXT("Сохранено"),TEXT("Saved")),
                    721,542,20,243,Error ? Rose : Honey,true);
        else if (Dirty)
            P.Label(FString(Settings.PIE ? TEXT("P   ") : TEXT("Esc   "))+T(TEXT("Отменить"),TEXT("Discard")),
                    721,542,19,243,Quiet,true);
        Print(T(TEXT("Tab   Разделы       ↑ ↓   Выбор       ← →   Изменить"),TEXT("Tab   Sections       ↑ ↓   Select       ← →   Adjust")),
              361,588,17.5,717,Quiet);
    }
};

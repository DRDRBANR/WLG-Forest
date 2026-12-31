#pragma once
#include "WLGSettings.h"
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
    TWeakObjectPtr<APlayerController> Viewer;
    EModal Modal=EModal::None;
    int Tab=0,Focus=0,Drag=-1,Hover=-1;
    double End=0.,SavedUntil=0.,Repeat=0.;
    bool Ending=false, Leaving=false;
    enum class ECover { None, Title, Options, About };
    ECover Cover=ECover::None;
    static constexpr const TCHAR* GameTitle=TEXT("За дровами с огоньком");
    TStrongObjectPtr<UTexture2D> Card,Logo;
    int Choice=0;
    FString Version;
    static constexpr int TitleItems=6;
    static const TCHAR* Link(int Index)
    {
        if (Index==4) return TEXT("https://t.me/DRDR_BANR");
        if (Index==5) return TEXT("https://github.com/DRDRBANR/WLG-Forest");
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
            if (FMath::Abs(V-Bottom)<18.*K)
            {
                if (U>=Right-275.*K && U<Right-133.*K) return 4;
                if (U>=Right-126.*K && U<=Right) return 5;
            }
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
                Card.Reset(FImageUtils::ImportFileAsTexture2D(Path));
                const FString LogoPath=FPaths::GetPath(Path)/TEXT("Logo.png");
                if (FPaths::FileExists(LogoPath)) Logo.Reset(FImageUtils::ImportFileAsTexture2D(LogoPath));
                break;
            }
            Root=FPaths::GetPath(Root);
        }
    }
    bool Open=false,HadCursor=false,OwnPause=false,Accept=false,ReturnAfterSave=false,Error=false;
    TArray<FKey> Held;
    FVector2D LastMouse{-1.,-1.};
    static constexpr int Pages=5;
    static constexpr int Resume=10,Quit=11,ResetPage=12,Save=13,Cycle=14,No=15,Yes=16,Row=20;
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
    static constexpr double EndX=386., EndWidth=348., EndHeight=62.;
    static constexpr double EndY(int I) { return 322.+78.*I; }
    static int EndHit(double X,double Y)
    {
        if (X>=EndX && X<=EndX+EndWidth)
            for(int I=0;I<2;++I)
                if (Y>=EndY(I) && Y<=EndY(I)+EndHeight) return I;
        return -1;
    }
    int NumRows() const {return Tab==4 ? 4 : 6;}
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
            if (Y>=36 && Y<=85 && X>871) return Cycle;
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
        Focus=Tab=0;
        Hover=Drag=-1;
        LastMouse={-1.,-1.};
        Settings.BeginEdit();
        SavedUntil=Repeat=0.;
        Error=ReturnAfterSave=false;
        Modal=EModal::None;
        UE_LOG(LogTemp,Display,TEXT("WLG_MENU open"));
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
        const FRow& R=Rows[Id];
        if (Id==Resolution)
        {
            const auto& List=Settings.Sizes();
            const int N=List.Num();
            V.Pixels=List[(FMath::Max(0,List.IndexOfByKey(V.Pixels))+Step+N)%N];
        }
        else if (Slider(Id))
        {
            const int Pos=FMath::RoundToInt(Fraction*(R.Hi-R.Lo)/R.Step);
            V[Id]=Value(Id,Fraction>=0. ? R.Lo+Pos*R.Step : V[Id]+Step*R.Step);
        }
        else V[Id]=(V[Id]+Step+R.Hi+1)%(R.Hi+1);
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
        else if (Id==Cycle) {Tab=Focus=0;Adjust(Language,1);}
        else if (Id==Save) Apply(false);
        else if (Id==ResetPage)
        {
            for(int I=0;I<NumRows();++I) Settings.Defaults(Tab*6+I);
            Settings.Audio(Settings.Edit);
            SavedUntil=0.;
        }
        else if (Id>=Row)
        {
            Focus=Id-Row;
            const int I=Tab*6+Focus;
            if (Settings.Locked(I)) return;
            if (Slider(I) && X>=Left-10. && X<=Right+10.) Drag=I;
            else if (!Slider(I) || X>=645.) Adjust(I,X>=645. && X<774. ? -1 : 1);
        }
    }
public:
    bool Visible()const {return Open || Title();}
    bool Title() const { return Cover!=ECover::None; }
    void AfterCredits(APlayerController* PC)
    {
        if (Ending) return;
        Show(PC);
        // Keep the room covered even if the world cannot be paused.
        if (!Open)
        {
            HadCursor=PC->ShouldShowMouseCursor();
            PC->SetShowMouseCursor(true);
            PC->SetInputMode(FInputModeGameAndUI().SetHideCursorDuringCapture(false));
            Open=true;
        }
        Ending=true;
        Focus=0;
        Hover=-1;
        UE_LOG(LogTemp,Display,TEXT("WLG_MENU credits"));
    }
    void Bind(APlayerController* PC)
    {
        Viewer=PC;
        Settings.Load(PC);
        if (!PC->GetWorld()->URL.HasOption(TEXT("WLGReplay")))
        {
            Version=TEXT("1.0.2-pre.1");
            FString ConfigVersion;
            if (GConfig && GConfig->GetString(TEXT("/Script/EngineSettings.GeneralProjectSettings"),
                TEXT("ProjectVersion"),ConfigVersion,GGameIni) && !ConfigVersion.IsEmpty() && FPlatformProperties::RequiresCookedData())
                Version=ConfigVersion;
            ReadCard();
            Show(PC);
            Cover=ECover::Title;
            Choice=0;
            UE_LOG(LogTemp,Display,TEXT("WLG_MENU title art=%d logo=%d"),int32(Card.IsValid()),int32(Logo.IsValid()));
        }
    }
    void Reset()
    {
        Card.Reset();
        Logo.Reset();
        Cover=ECover::None;
        if (Open && Viewer.IsValid() && Viewer->GetWorld() && !Viewer->GetWorld()->bIsTearingDown) Close();
        Settings.Release();
        Held.Reset();
        Viewer.Reset();
        Ending=Leaving=Open=OwnPause=false;
        Modal=EModal::None;
    }
    void Tick(UWorld* W,ELevelTick Type,float)
    {
        auto* PC=Viewer.Get();
        if (!PC || PC->GetWorld()!=W || Type==LEVELTICK_ViewportsOnly || W->bIsTearingDown) return;
        Settings.FinishLaunch();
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
                if (Over>=0 && !LastMouse.Equals(Mouse,.5)) Choice=Over;
                LastMouse=Mouse;
                if (Key(EKeys::Up) || Key(EKeys::W)) Choice=(Choice+TitleItems-1)%TitleItems;
                if (Key(EKeys::Down) || Key(EKeys::S) || Key(EKeys::Tab)) Choice=(Choice+1)%TitleItems;
                const int Pick=Key(EKeys::LeftMouseButton) ? Over : Key(EKeys::Enter) ? Choice : -1;
                if (Pick<0) return;
                UE_LOG(LogTemp,Display,TEXT("WLG_MENU title pick=%d"),Pick);
                if (Pick==0) { Cover=ECover::None; Card.Reset(); Logo.Reset(); Close(); }
                else if (Pick==1)
                {
                    Cover=ECover::Options;
                    Settings.BeginEdit();
                    Drag=Hover=-1;
                    Focus=Tab=0;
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
        if (Ending)
        {
            if (Leaving) return;
            int32 Width=0,Height=0;
            PC->GetViewportSize(Width,Height);
            const FLayout L(Width,Height);
            double X=0.,Y=0.;
            const bool Point=PC->GetMousePosition(X,Y);
            const FVector2D Mouse(X,Y);
            X=(X-L.X)/L.K; Y=(Y-L.Y)/L.K;
            const int HitButton=Point ? EndHit(X,Y) : -1;
            if (HitButton>=0 && !LastMouse.Equals(Mouse,.5)) Focus=HitButton;
            LastMouse=Mouse;
            if (Key(EKeys::Tab) || Key(EKeys::Up) || Key(EKeys::Down)) Focus=1-Focus;
            const int Pick=Key(EKeys::LeftMouseButton) ? HitButton : Key(EKeys::Enter) ? Focus : -1;
            if (Pick<0) return;
            Leaving=true;
            UE_LOG(LogTemp,Display,TEXT("WLG_MENU credits action=%s"),Pick ? TEXT("exit") : TEXT("restart"));
            if (Pick) UKismetSystemLibrary::QuitGame(PC,PC,EQuitPreference::Quit,false);
            else
            {
                if (OwnPause) PC->SetPause(false);
                PC->SetShowMouseCursor(false);
                PC->SetInputMode(FInputModeGameOnly());
                PC->FlushPressedKeys();
                const FString Level=UGameplayStatics::GetCurrentLevelName(W,true);
                UGameplayStatics::OpenLevel(W,FName(*Level),true,TEXT("WLGReplay"));
            }
            return;
        }
        const bool Toggle=Key(EKeys::Escape) || Key(EKeys::P);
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
        if (!Point || !LastMouse.Equals(Mouse,.5))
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
        if (Key(EKeys::L)) {Action(Cycle,X);return;}
        if (Key(EKeys::Q)) {Action(Quit,X);return;}
        if (Key(EKeys::Tab)) {Action((Tab+(PC->IsInputKeyDown(EKeys::LeftShift)?Pages-1:1))%Pages,X);Hover=-1;}
        auto Pulse=[&](const FKey& K)
        {
            if (Key(K)) {Repeat=Now+.36;return true;}
            if (PC->IsInputKeyDown(K) && Now>=Repeat) {Repeat=Now+.095;return true;}
            return false;
        };
        const int Direction=int(Pulse(EKeys::Down))-int(Pulse(EKeys::Up));
        if (Direction) {Focus=(Focus+Direction+NumRows())%NumRows();Hover=-1;}
        const int Step=int(Pulse(EKeys::Right) || PC->WasInputKeyJustPressed(EKeys::MouseScrollUp))
            -int(Pulse(EKeys::Left) || PC->WasInputKeyJustPressed(EKeys::MouseScrollDown));
        if (Step) {Adjust(Tab*6+Focus,Step);Hover=-1;}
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
        if (I==Limit) return Caps[N] ? FString::Printf(TEXT("%d FPS"),Caps[N]) : T(TEXT("Без лимита"),TEXT("Unlimited"));
        if (I==Gamma) return FString::Printf(TEXT("%.1f"),N*.1);
        if (I==Angle) return FString::Printf(TEXT("%d°"),N);
        if (Slider(I)) return FString::Printf(TEXT("%d%%"),N);
        if (I==Motion && N==0) return T(TEXT("Выкл."),TEXT("Off"));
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
        void Flake(double X,double Y,double Size,uint32 Ink)const
        {
            for(int I=0;I<6;++I)
            {
                const double A=I*UE_PI/3.,U=Size*FMath::Sin(A),V=Size*FMath::Cos(A);
                Line(X,Y,X+U,Y+V,1.8,Ink);
                for(double D:{-.24,.24})
                    Line(X+U*.52,Y+V*.52,X+U*.76+D*V,Y+V*.76-D*U,1.6,Ink);
            }
        }
        void Icon(int I,double X,double Y,uint32 Ink)const
        {
            auto L1=[&](double A,double B,double U,double V){Line(X+A,Y+B,X+U,Y+V,1.8,Ink);};
            if (I==0)
            {
                for(int J=0;J<3;++J)
                {
                    const double U=J==1 ? 5 : -4, V=J*7-7;
                    L1(-10,V,10,V); Box(X+U-2,Y+V-2.6,4,5.2,Ink);
                }
            }
            if (I==1)
            {
                L1(-11,-8,11,-8); L1(-11,6,11,6); L1(-11,-8,-11,6); L1(11,-8,11,6);
                L1(0,6,0,10); L1(-6,10,6,10);
            }
            if (I==2)
            {
                L1(-12,8,-2,-9);L1(-2,-9,8,8);L1(2,-2,6,-6);L1(6,-6,13,8);L1(-12,8,13,8);
                L1(-6,-2,-2,0);L1(-2,0,2,-2);
            }
            if (I==3) Flake(X,Y,11,Ink);
            if (I==4)
            {
                for (int J=-2;J<=2;++J)
                {
                    const double H=J==0 ? 11 : J==-1 ? 5 : J==1 ? 7 : 3;
                    L1(4*J,-H,4*J,H);
                }
            }
        }
        void Treeline()const
        {
            for (int I=0;I<42;++I)
            {
                const double X=11+(I*79)%289,Y=388+(I*13)%64;
                const double R=I%9==0 ? 2. : 1.;
                Box(X,Y,R,R,I%3 ? 0xbadddf85 : 0xf6ce88c0);
            }
            for(int Layer=0;Layer<2;++Layer)
                for(int I=0;I<17;++I)
                {
                    double X=12.+I*17.9,Base=460.,H=12+((I*47+Layer*31)%43)+8.*FMath::Cos(I*.4)-Layer*10;
                    const uint32 Ink=Layer ? 0x0b1c28ff : 0x274551ff;
                    Line(X,Base-H,X,Base,2,Ink);
                    for(int J=1;J<=9;++J)
                    {
                        const double Y=Base-H+J*H/10.;
                        for(double D:{-1.,1.}) Line(X,Y-3,X+D*J*H*.022,Y+H*.09,2.,Ink);
                    }
                }
        }
    };
public:
    void Draw(UCanvas* C) const
    {
        using namespace WLGOptions;
        const FPainter P{C,FLayout(C->SizeX,C->SizeY)};
        constexpr uint32 White=0xf5f2eaff,Gold=0xffd18aff,Ice=0x9fe0ddff,Muted=0xabc4cbff,Dim=0x74939eff,
            Stroke=0x9bd5e534,Dark=0x10212aff,Light=0x254652ff,Red=0xffb3a5ff;
        constexpr const TCHAR* Ru[]={TEXT("Игра"),TEXT("Экран"),TEXT("Графика"),TEXT("Эффекты"),TEXT("Звук")};
        constexpr const TCHAR* En[]={TEXT("Game"),TEXT("Display"),TEXT("Graphics"),TEXT("Effects"),TEXT("Audio")};
        const double Now=FPlatformTime::Seconds();
        auto Shade=[&](uint32 Ink){C->K2_DrawTexture(nullptr,{0,0},{double(C->SizeX),double(C->SizeY)},{0,0},{1,1},P.Color(Ink),BLEND_Translucent);};
        if (Title())
        {
            const double W=C->SizeX,H=C->SizeY;
            const FTitleLayout L(W,H);
            Shade(0x0b192bff);
            if (auto* Art=Card.Get())
            {
                // Keep the entire lettering in view even on a 4:3 monitor.
                const double Ratio=double(Art->GetSizeX())/Art->GetSizeY();
                const double AH=FMath::Min(H,W/Ratio);
                const double AW=AH*Ratio;
                C->K2_DrawTexture(Art,{(W-AW)*.5,(H-AH)*.5},{AW,AH},{0.,0.},{1.,1.},FLinearColor::White,BLEND_Opaque);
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
                    T(TEXT("Авторы и о проекте"),TEXT("About & credits")),T(TEXT("Выйти"),TEXT("Exit"))};
                for (int I=0;I<4;++I)
                {
                    const bool Active=Choice==I;
                    const double Y=L.Y+I*L.Step;
                    if (Active)
                    {
                        const double R=(9.+1.2*FMath::Sin(3.*Now))*K;
                        const FVector2D A(L.X-24.*K,Y);
                        for (int D=0;D<4;++D)
                        {
                            const double Angle=D*UE_PI*.5;
                            const FVector2D Dir(FMath::Cos(Angle),FMath::Sin(Angle));
                            C->K2_DrawLine(A,A+R*Dir,float(3.*K),P.Color(0xffcb82ff));
                        }
                    }
                    WLGStream::RawText(C,Labels[I],{L.X,Y},(Active ? 34. : 29.)*K,382.*K,
                                       P.Color(Active ? 0xffcf91ff : 0xfff0daff),false);
                }
                // Place the signature and two live links on the snow. The
                // offset ink follows the glyphs even over the bright doorway.
                auto Imprint=[&](const FString& S,double X,double Y,double Font,double Width,uint32 Ink)
                {
                    for (int I=0;I<4;++I)
                    {
                        const FVector2D Offset((I&1) ? 1. : -1.,(I&2) ? 1. : -1.);
                        WLGStream::RawText(C,S,FVector2D(X,Y)+Offset*K,Font*K,Width*K,P.Color(0x102038ee));
                    }
                    WLGStream::RawText(C,S,{X,Y},Font*K,Width*K,P.Color(Ink));
                };
                Imprint(FString(TEXT("DRDR_BANR   ·   v"))+Version,L.Right-137.*K,L.Bottom-33.*K,20.,274.,White);
                for (int I=4;I<TitleItems;++I)
                {
                    const double X=L.Right-(I==4 ? 204. : 63.)*K;
                    const bool Active=Choice==I;
                    Imprint(I==4 ? TEXT("Telegram ↗") : TEXT("GitHub ↗"),X,L.Bottom,23.,I==4 ? 136. : 119.,Active ? Gold : White);
                    if (Active)
                        C->K2_DrawLine({X-47.*K,L.Bottom+15.*K},{X+47.*K,L.Bottom+15.*K},float(2.*K),P.Color(Gold));
                }
                return;
            }
            if (Cover==ECover::About)
            {
                Shade(0x061025e9);
                P.Label(GameTitle,560,116,52,846,White,true);
                P.Label(T(TEXT("Новогодняя игра-открытка для WELOVEGAMES"),TEXT("A New Year’s game for WELOVEGAMES")),560,192,25,885,Gold,true);
                P.Label(T(TEXT("Денис отлучился за дровами. Чат пошёл с ним."),TEXT("Denis went for firewood. Chat came along.")),560,243,24,905,White,true);
                P.Label(T(TEXT("Автор игры  ·  DRDR_BANR"),TEXT("Game by DRDR_BANR")),560,345,29,730,White,true);
                P.Label(TEXT("Unreal Engine 5.9     Blender     Logic Pro"),560,396,21,750,Muted,true);
                P.Label(T(TEXT("Вернуться в меню"),TEXT("Back to menu")),560,513,25,555,Gold,true);
                return;
            }
        }
        if (Ending)
        {
            Shade(0x07141fff);
            for (int I=0;I<68;++I)
            {
                const double X=22.+(I*379)%1076,Y=16.+(I*173)%578;
                if (X>290. && X<830. && Y>70. && Y<533.) continue;
                const double D=1.6+1.1*FMath::Sin(Now*1.35+I);
                P.Box(X,Y,D,D,I%4 ? 0xb9e8f388 : 0xfad08bd0);
            }
            P.Line(403,116,513,116,1.,Stroke);
            P.Line(607,116,717,116,1.,Stroke);
            P.Flake(560,116,26,Gold);
            P.Label(GameTitle,560,206,58,810,White,true);
            P.Label(T(TEXT("Спасибо, что были с нами!"),TEXT("Thank you for joining us!")),560,262,25,550,Ice,true);
            for (int I=0;I<2;++I)
            {
                const double Y=EndY(I);
                const bool Active=Focus==I;
                P.Box(EndX,Y,EndWidth,EndHeight,Active ? Gold : 0x173040ff);
                P.Label(I ? T(TEXT("Выйти"),TEXT("Quit")) : T(TEXT("Продолжить"),TEXT("Continue")),
                    560,Y+31,26,318,Active ? Dark : White,true);
            }
            P.Label(T(TEXT("«Продолжить» начнёт историю заново"),TEXT("Continue starts the story again")),560,503,18,615,Muted,true);
            return;
        }
        Shade(0x030b1a66);
        P.Box(0,8,1120,610,0x040a1240);
        P.Box(0,0,1120,610,0x0a1a26f2);
        P.Box(0,0,312,610,0x15313df4);
        P.Box(312,0,1,610,Stroke);
        P.Flake(52,42,19,Gold);
        P.Label(TEXT("W L G"),86,42,23,200,Gold);
        P.Label(Title() ? T(TEXT("Настройки"),TEXT("Settings")) : T(TEXT("Пауза"),TEXT("Paused")),38,91,Title() ? 37 : 47,251,White);
        for (int I=0;I<Pages;++I)
        {
            const double Y=161+48*I;
            const bool Select=I==Tab;
            if (Select || Hover==I) P.Box(22,Y-22,269,44,Select ? 0x325563ff : 0x284955ff);
            P.Icon(I,52,Y,Select ? Gold : Muted);
            P.Label(T(Ru[I],En[I]),82,Y,23,164,Select ? White : Muted);
            if (Select) P.Chevron(269,Y,1,Gold);
        }
        P.Treeline();
        P.Box(0,460,312,150,0x0b1c28ff);
        P.Box(23,471,268,44,Hover==Resume ? 0x325563ff : 0x193743ff);
        const bool Dirty=Settings.Edit.Differs(Settings.Saved);
        if (Title()) P.Label(Dirty ? T(TEXT("Сохранить и назад"),TEXT("Save and return")) : T(TEXT("В меню"),TEXT("Back")),42,493,22,232,White);
        else if (Dirty) P.Label(T(TEXT("Сохранить и играть"),TEXT("Save and resume")),42,493,22,232,White);
        else
        {
            P.Label(T(TEXT("Продолжить"),TEXT("Resume")),42,493,23,180,White);
            P.Label(Settings.PIE ? TEXT("P") : TEXT("Esc"),251,493,17,58,Ice,true);
        }
        if (Hover==Quit) P.Box(23,523,268,50,0x6837339f);
        P.Label(T(TEXT("Выйти из игры"),TEXT("Quit game")),42,548,22,195,Red);
        P.Label(TEXT("Q"),251,548,17,55,Red,true);
        P.Label(T(Ru[Tab],En[Tab]),355,60,37,455,White);
        P.Box(876,39,204,41,Hover==Cycle ? Light : 0x19323eff);
        P.Label(TEXT("L"),893,59,17,37,Gold);
        P.Label(LanguageName(),935,59,19,138,Ice);
        P.Box(355,102,725,1,Stroke);
        for (int J=0;J<NumRows();++J)
        {
            const int I=Tab*6+J;
            const double Y=140+58*J;
            const bool Active=J==Focus,Locked=Settings.Locked(I);
            const uint32 Ink=Locked ? Dim : Active ? Gold : White;
            const auto& R=Rows[I];
            if (Active) {P.Box(340,Y-26,750,52,0x1e3946e0);P.Box(340,Y-26,3,52,Ice);}
            P.Label(T(R.Ru,R.En),356,Y,21.5,310,Locked ? Dim : White);
            const auto& V=Settings.Edit;
            if (Slider(I))
            {
                const double T1=double(V[I]-R.Lo)/(R.Hi-R.Lo);
                P.Box(Left,Y-2,Right-Left,4,0x41616dff);
                P.Box(Left,Y-2,(Right-Left)*T1,4,Locked ? Dim : Ice);
                P.Box(Left+(Right-Left)*T1-3,Y-9,6,18,Ink);
                P.Label(Format(I),1027,Y,21,91,Ink,true);
            }
            else
            {
                if (!Locked) {P.Chevron(707,Y,-1,Active ? Gold : Muted);P.Chevron(1057,Y,1,Active ? Gold : Muted);}
                P.Label(Format(I),882,Y,21,311,Ink,true);
            }
        }
        if (Tab==1 && (Settings.PIE || Settings.Edit[Mode]==1))
            P.Label(Settings.PIE ? T(TEXT("Размер окна Play задаётся в редакторе"),TEXT("The editor controls the Play viewport")) :
                T(TEXT("Без рамки используется разрешение рабочего стола"),TEXT("Borderless uses the desktop resolution")),356,472,17,700,Muted);
        if (Tab==4)
        {
            P.Box(356,377,718,1,Stroke);
            P.Label(T(TEXT("Общая громкость влияет на все звуки игры."),TEXT("Master volume affects all game audio.")),356,410,19,712,Muted);
        }
        P.Box(355,499,725,1,Stroke);
        P.Box(347,518,218,49,Hover==ResetPage ? Light : 0x18323dff);
        P.Label(T(TEXT("Сбросить раздел"),TEXT("Reset section")),456,542,19.5,198,White,true);
        P.Box(852,518,228,49,Hover==Save ? 0xffe6bbff : Dirty ? Gold : 0x2d4d57ff);
        P.Label(T(TEXT("Применить"),TEXT("Apply")),939,542,21,150,Dirty || Hover==Save ? Dark : White,true);
        P.Label(TEXT("Enter"),1042,542,16,56,Dirty || Hover==Save ? Dark : Ice,true);
        if (Error || Now<SavedUntil)
            P.Label(Error ? T(TEXT("Ошибка записи"),TEXT("Save failed")) : T(TEXT("Сохранено"),TEXT("Saved")),
                702,542,19,253,Error ? Red : Ice,true);
        else if (Dirty)
            P.Label(FString(Settings.PIE ? TEXT("P   ") : TEXT("Esc   "))+T(TEXT("Отменить"),TEXT("Discard")),702,542,18,253,Muted,true);
        P.Label(T(TEXT("Tab   Разделы       ↑ ↓   Выбор       ← →   Изменить"),TEXT("Tab   Sections       ↑ ↓   Select       ← →   Adjust")),
            355,588,16,720,Muted);
        if (Modal==EModal::None) return;
        const bool Video=Modal==EModal::Video;
        Shade(0x030c17c5);
        P.Box(284,186,552,239,0x112b37ff);
        P.Label(Video ? T(TEXT("Сохранить режим экрана?"),TEXT("Keep display settings?")) :
            T(TEXT("Выйти из игры?"),TEXT("Quit game?")),560,237,31,499,White,true);
        P.Label(Video ? T(TEXT("Вернуть прежний режим через "),TEXT("Reverting in "))+FString::FromInt(FMath::Max(0,FMath::CeilToInt(End-Now)))+T(TEXT(" с"),TEXT(" s")) :
            T(TEXT("Несохранённый прогресс будет потерян."),TEXT("Unsaved progress will be lost.")),560,289,20,501,Muted,true);
        P.Box(323,341,226,52,!Accept ? Ice : Light);
        P.Box(569,341,228,52,Accept ? (Video ? Gold : Red) : Light);
        P.Label(Video ? T(TEXT("Вернуть"),TEXT("Revert")) : T(TEXT("Отмена"),TEXT("Cancel")),436,367,22,198,!Accept ? Dark : White,true);
        P.Label(Video ? T(TEXT("Сохранить"),TEXT("Keep")) : T(TEXT("Выйти"),TEXT("Quit")),683,367,22,198,Accept ? Dark : White,true);
    }
};

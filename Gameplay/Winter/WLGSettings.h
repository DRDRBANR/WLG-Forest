#pragma once
#include "WLGWords.h"
#include "WLGSoundMix.h"
#include "AudioDevice.h"
#include "Camera/CameraComponent.h"
#include "Engine/GameViewportClient.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/FileHelper.h"
#include "HAL/FileManager.h"

static TAutoConsoleVariable<float> CWLGMouseSpeed(TEXT("wlg.Look.Speed"),1.f,TEXT("Mouse sensitivity multiplier"));
static TAutoConsoleVariable<int32> CWLGFlipY(TEXT("wlg.Look.Invert"),0,TEXT("Invert mouse Y"));

namespace WLGOptions
{
    enum EId { Language, Angle, Mouse, Invert, Bob, Captions,
        Mode, Resolution, Percent, Sync, Limit, Gamma,
        Detail, Texture, Shadow,
        AA, Post, Effects,
        Master, Sound, Voices, Music, Count };
    // Boundaries are shared by drawing, hit testing, keys and section reset.
    inline constexpr int First[]={Language,Mode,Detail,AA,Master,Count};
    struct FRow
    {
        const TCHAR *Key,*Ru,*En;
        int Lo,Hi,Step,Default;
        const TCHAR* Variable=nullptr;
        double Factor=1.;
    };
    inline constexpr FRow Rows[]={
        {TEXT("Language"),TEXT("Язык"),TEXT("Language"),0,2,1,0},
        {TEXT("FOV"),TEXT("Угол обзора"),TEXT("Field of view"),65,110,5,85},
        {TEXT("Mouse"),TEXT("Чувствительность мыши"),TEXT("Mouse sensitivity"),10,250,5,100,TEXT("wlg.Look.Speed"),.01},
        {TEXT("Invert"),TEXT("Инверсия мыши по Y"),TEXT("Invert mouse Y"),0,1,1,0,TEXT("wlg.Look.Invert")},
        {TEXT("Bob"),TEXT("Покачивание камеры"),TEXT("Camera bob"),0,100,5,100,TEXT("wlg.Walk.Bob"),.01},
        {TEXT("Captions"),TEXT("Размер субтитров"),TEXT("Subtitle size"),75,150,5,100},
        {TEXT("Mode"),TEXT("Режим экрана"),TEXT("Display mode"),0,2,1,1},
        {TEXT("Resolution"),TEXT("Разрешение"),TEXT("Resolution"),0,0,1,0},
        {TEXT("Render"),TEXT("Масштаб рендера"),TEXT("Render scale"),25,100,5,100,TEXT("r.ScreenPercentage")},
        {TEXT("VSync"),TEXT("Вертикальная синхронизация"),TEXT("Vertical sync"),0,1,1,0,TEXT("r.VSync")},
        {TEXT("FPS"),TEXT("Лимит кадров"),TEXT("Frame rate limit"),0,8,1,1,TEXT("t.MaxFPS")},
        {TEXT("Gamma"),TEXT("Гамма"),TEXT("Gamma"),15,28,1,15,TEXT("r.TonemapperGamma"),.1},
        {TEXT("Distance"),TEXT("Дальность прорисовки"),TEXT("View distance"),0,4,1,3,TEXT("sg.ViewDistanceQuality")},
        {TEXT("Textures"),TEXT("Текстуры"),TEXT("Textures"),0,4,1,3,TEXT("sg.TextureQuality")},
        {TEXT("Shadows"),TEXT("Тени"),TEXT("Shadows"),0,4,1,3,TEXT("sg.ShadowQuality")},
        // The DX11 story uses TAA, mesh instances and a mesh ground.
        // No foliage-density opt-in, Landscape, strand hair, GI or reflections.
        {TEXT("TAA"),TEXT("Сглаживание TAA"),TEXT("TAA quality"),0,2,1,2,TEXT("r.TemporalAA.Quality")},
        {TEXT("Post"),TEXT("Постобработка"),TEXT("Post processing"),0,4,1,3,TEXT("sg.PostProcessQuality")},
        {TEXT("Effects"),TEXT("Спецэффекты"),TEXT("Visual effects"),0,4,1,3,TEXT("sg.EffectsQuality")},
        {TEXT("Master"),TEXT("Общая громкость"),TEXT("Master volume"),0,100,5,100},
        {TEXT("Sound"),TEXT("Звуки окружения"),TEXT("Sound effects"),0,100,5,100},
        {TEXT("Voices"),TEXT("Голоса"),TEXT("Voices"),0,100,5,100},
        {TEXT("Music"),TEXT("Музыка"),TEXT("Music"),0,100,5,100}
    };
    static_assert(UE_ARRAY_COUNT(Rows)==Count);
    inline constexpr int Caps[]={30,60,75,90,120,144,165,240,0};
    struct FValues
    {
        int V[Count]{};
        // These are live observations, never indices to write to WLGMenu.ini.
        // Negative means a menu preset, zero scale is chosen by the engine.
        double FreeScale=-1.,FreeCap=-1.;
        double External(int I) const {return I==Percent ? FreeScale : I==Limit ? FreeCap : -1.;}
        void Choose(int I,int N,double Live=-1.)
        {
            V[I]=N;
            if (I==Percent) FreeScale=Live;
            if (I==Limit) FreeCap=Live;
        }
        bool Changed(int I,const FValues& B) const
        {
            return V[I]!=B[I] || External(I)!=B.External(I);
        }
        FIntPoint Pixels=FIntPoint::ZeroValue;
        int& operator[](int Id) {return V[Id];}
        int operator[](int Id) const {return V[Id];}
        bool VideoDiffers(const FValues& B) const {return V[Mode]!=B[Mode] || Pixels!=B.Pixels;}
        bool Differs(const FValues& B) const
        {
            for(int I=0;I<Count;++I) if(Changed(I,B)) return true;
            return Pixels!=B.Pixels;
        }
    };
    // UE uses zero for its default transfer curve, not a fixed gamma of 2.2.
    inline double Target(int I,int N)
    {
        if (I==Limit) return Caps[N];
        if (I==Gamma && N==Rows[Gamma].Lo) return 0.;
        return N*Rows[I].Factor;
    }
    inline int ReadValue(int I,double Raw,int Fallback)
    {
        if (I==Limit)
        {
            if (Raw<=0.) return Rows[Limit].Hi;
            for (int J=0;J<Rows[Limit].Hi;++J)
                if (FMath::Abs(Raw-Caps[J])<.001) return J;
            return -1;
        }
        if (I==Gamma && Raw<=0.) return Rows[Gamma].Lo;
        if (I==Percent)
        {
            const auto& R=Rows[I];
            if (Raw<R.Lo || Raw>R.Hi) return -1;
            const int Grid=R.Lo+R.Step*FMath::RoundToInt((Raw-R.Lo)/R.Step);
            return FMath::Abs(Raw-Grid)<.001 ? Grid : -1;
        }
        const int N=FMath::RoundToInt(Raw/Rows[I].Factor);
        return N>=Rows[I].Lo && N<=Rows[I].Hi ? N : Fallback;
    }
    inline bool Slider(int I) {return Rows[I].Hi-Rows[I].Lo>9;}
    inline int Value(int I,int N) {return FMath::Clamp(N,Rows[I].Lo,Rows[I].Hi);}
    inline void Observe(FValues& Out,int I,double Raw)
    {
        const int N=ReadValue(I,Raw,Out[I]);
        if (N>=0) {Out.Choose(I,N); return;}
        // Keep a valid slider position even for a fractional or supersampled scale.
        const int Anchor=I==Percent && Raw>0. ?
            FMath::RoundToInt(FMath::Clamp(Raw,double(Rows[I].Lo),double(Rows[I].Hi))) : Rows[I].Default;
        Out.Choose(I,Anchor,Raw>0. ? Raw : 0.);
    }
    inline int Adjusted(const FValues& V,int I,int Step,double Fraction)
    {
        const auto& R=Rows[I];
        if (I==Limit && V.FreeCap>0.)
        {
            int J=0;
            while (J<R.Hi && Caps[J]<V.FreeCap) ++J;
            return Step>0 ? J : (J>0 ? J-1 : 0);
        }
        if (!Slider(I)) return (V[I]+Step+R.Hi+1)%(R.Hi+1);
        if (Fraction>=0.)
            return Value(I,R.Lo+R.Step*FMath::RoundToInt(Fraction*(R.Hi-R.Lo)/R.Step));
        const double At=I==Percent && V.FreeScale>0. ? V.FreeScale : double(V[I]);
        if (At<R.Lo) return R.Lo;
        if (At>R.Hi) return R.Hi;
        // Move to the first stop in the requested direction, not e.g. 67 + 5.
        int N=R.Lo+R.Step*FMath::RoundToInt((At-R.Lo)/R.Step);
        if ((Step>0 && N<=At) || (Step<0 && N>=At)) N+=Step*R.Step;
        return Value(I,N);
    }
    inline IConsoleVariable* Variable(int I)
    {
        if (!Rows[I].Variable) return nullptr;
        auto& Console=IConsoleManager::Get();
        auto* V=Console.FindConsoleVariable(Rows[I].Variable);
        if (!V || V->TestFlags(ECVF_ReadOnly) || V->TestFlags(ECVF_CreatedFromIni)) return nullptr;
        if (I==AA)
        {
            const auto* Method=Console.FindConsoleVariable(TEXT("r.AntiAliasingMethod"));
            if (!Method || Method->GetInt()!=2) return nullptr;
        }
        if (I==Percent)
        {
            const auto* Dynamic=Console.FindConsoleVariable(TEXT("r.DynamicRes.OperationMode"));
            if (Dynamic && (Dynamic->GetInt()==2 || (Dynamic->GetInt()==1 &&
                GEngine && GEngine->GetGameUserSettings() && GEngine->GetGameUserSettings()->IsDynamicResolutionEnabled())))
                return nullptr;
        }
        return V;
    }
}

class FWLGSettings
{
    using FValues=WLGOptions::FValues;
    TWeakObjectPtr<APlayerController> Player;
    FIntPoint Desktop{1920,1080};
    TArray<FIntPoint> Full,Window;
    FString Path;
    FString Original[WLGOptions::Count];
    bool Applied[WLGOptions::Count]{};
    bool Stored[WLGOptions::Count]{};
    int Preference[WLGOptions::Count]{}; // confirmed INI choices, independent of live overrides
    bool VideoStored=false;
    uint64 LaunchFrame=0;
    bool Present[WLGOptions::Count]{};
    FValues Initial;
    static constexpr const TCHAR* Section=TEXT("WLG");
    bool FitsWindow(FIntPoint Size) const
    {
        return Size.X>=640 && Size.Y>=480 && Size.X<Desktop.X && Size.Y<Desktop.Y;
    }
    void Enumerate()
    {
        using namespace WLGOptions;
        if (auto* Settings=GEngine->GetGameUserSettings())
        {
            const FIntPoint Size=Settings->GetDesktopResolution();
            if (Size.X>0 && Size.Y>0) Desktop=Size;
        }
        UKismetSystemLibrary::GetSupportedFullscreenResolutions(Full);
        UKismetSystemLibrary::GetConvenientWindowedResolutions(Window);
        Full.AddUnique(Desktop);
        for (auto Size:Full) if (Size.X<=Desktop.X && Size.Y<=Desktop.Y) Window.AddUnique(Size);
        for (FIntPoint Size : {FIntPoint(960,540),FIntPoint(1280,720),FIntPoint(1366,768),FIntPoint(1600,900),FIntPoint(1920,1080),FIntPoint(2560,1440)})
            if (Size.X<=Desktop.X && Size.Y<=Desktop.Y) Window.AddUnique(Size);
        // A desktop-sized decorated window can place the title bar off-screen.
        Window.RemoveAll([this](FIntPoint A){return !FitsWindow(A);});
        if (Initial[Mode]==2 && FitsWindow(Initial.Pixels)) Window.AddUnique(Initial.Pixels);
        for (auto* List:{&Full,&Window})
        {
            List->RemoveAll([](FIntPoint A){return A.X<640 || A.Y<480;});
            List->Sort([](FIntPoint A,FIntPoint B){return A.X==B.X ? A.Y<B.Y : A.X<B.X;});
            if (List->IsEmpty()) List->Add(Desktop);
        }
    }
    bool ReadVideo(FValues& Out) const
    {
        if (!Player.IsValid() || !Player->GetWorld()) return false;
        auto* VC=Player->GetWorld()->GetGameViewport();
        if (!VC || !VC->Viewport) return false;
        FIntPoint Size;
        Player->GetViewportSize(Size.X,Size.Y);
        if (Size.X<=0 || Size.Y<=0) return false; // minimised
        Out[WLGOptions::Mode]=int(VC->Viewport->GetWindowMode());
        Out.Pixels=Size;
        return true;
    }
    // Read back the live CVars. Never trust a cached menu index after an
    // external resize, an engine scalability change or a deferred command.
    void Refresh(FValues& Out)
    {
        using namespace WLGOptions;
        for (int I=0;I<Count;++I)
        {
            auto* V=Variable(I);
            Present[I]=!Rows[I].Variable || V!=nullptr;
            if (V) Observe(Out,I,V->GetFloat());
        }
        if (!PIE && ReadVideo(Out) && Out[Mode]==2 && FitsWindow(Out.Pixels)) Window.AddUnique(Out.Pixels);
    }
    // Apply just the selected differences, then check the result after the
    // console sinks. This also handles a late launcher override, once.
    bool Push(const FValues& Next,bool Loading,FString* Before=nullptr)
    {
        using namespace WLGOptions;
        bool OK=true, Changed=false;
        for (int I=0;I<Count;++I)
        {
            if (!Rows[I].Variable || Next.External(I)>=0. ||
                (Loading ? !Stored[I] : !Next.Changed(I,Saved))) continue;
            auto* V=Variable(I);
            if (!V) {OK=false; continue;}
            const double Wanted=Target(I,Next[I]);
            if (FMath::Abs(V->GetFloat()-Wanted)<.001) continue;
            if (Before) Before[I]=V->GetString();
            auto Set=[this,V](auto NewValue)
            {
                if (PIE) V->ReplaceCurrentPriorityAndTag(NewValue);
                else V->Set(NewValue,ECVF_SetByConsole);
            };
            if (Rows[I].Factor!=1. || I==Percent || I==Limit) Set(float(Wanted));
            else Set(int32(Wanted));
            Applied[I]=true;
            Changed=true;
        }
        if (Changed) IConsoleManager::Get().CallAllConsoleVariableSinks();
        for (int I=0;I<Count;++I)
        {
            if (!Rows[I].Variable || Next.External(I)>=0. ||
                (Loading ? !Stored[I] : !Next.Changed(I,Saved))) continue;
            auto* V=Variable(I);
            const double Wanted=Target(I,Next[I]);
            if (!V || FMath::Abs(V->GetFloat()-Wanted)>.001)
            {
                UE_LOG(LogTemp,Warning,TEXT("WLG_MENU rejected %s target=%.3f"),Rows[I].Variable,Wanted);
                OK=false;
            }
            else UE_LOG(LogTemp,Display,TEXT("WLG_MENU %s %s=%.3f"),
                        Loading ? TEXT("load") : TEXT("apply"),Rows[I].Variable,double(V->GetFloat()));
        }
        return OK;
    }
    void Use(const FValues& Next)
    {
        using namespace WLGOptions;
        WLGWords::Language=Next[Language];
        WLGWords::CaptionScale=Next[Captions]*.01;
        if (Player.IsValid() && Player->GetPawn())
            if (auto* Eye=Player->GetPawn()->FindComponentByClass<UCameraComponent>()) Eye->SetFieldOfView(float(Next[Angle]));
        Audio(Next);
    }
public:
    bool PIE=false;
    FValues Saved,Edit;
    void FinishLaunch()
    {
        using namespace WLGOptions;
        if (!LaunchFrame || GFrameCounter<LaunchFrame) return;
        LaunchFrame=0;
        Push(Saved,true);
        const FValues Previous=Saved;
        Refresh(Saved);
        if (VideoStored && Saved.VideoDiffers(Previous))
        {
            UE_LOG(LogTemp,Warning,TEXT("WLG_MENU display fallback mode=%d size=%dx%d"),
                   Saved[Mode],Saved.Pixels.X,Saved.Pixels.Y);
        }
        else if (VideoStored)
        {
            UE_LOG(LogTemp,Display,TEXT("WLG_MENU display restored mode=%d size=%dx%d"),
                   Saved[Mode],Saved.Pixels.X,Saved.Pixels.Y);
        }
        // Keep any edits made during the first few frames.
        if (!Edit.VideoDiffers(Previous)) {Edit[Mode]=Saved[Mode]; Edit.Pixels=Saved.Pixels;}
        for (int I=0;I<Count;++I)
            if (Rows[I].Variable && !Edit.Changed(I,Previous))
                Edit.Choose(I,Saved[I],Saved.External(I));
    }
    void BeginEdit()
    {
        // Preserve the requested cap and render scale until deferred commands finish.
        if (!LaunchFrame) Refresh(Saved);
        Edit=Saved;
    }
    bool Available(int I) const {return Present[I];}
    const TArray<FIntPoint>& Sizes() const {return Edit[WLGOptions::Mode]==2 ? Window : Full;}
    bool Locked(int I) const
    {
        using namespace WLGOptions;
        return (PIE && (I==Mode || I==Resolution)) || (I==Resolution && Edit[Mode]==1) ||
            !Available(I);
    }
    void Fit()
    {
        using namespace WLGOptions;
        if (Edit[Mode]==1) Edit.Pixels=Desktop;
        else if (!Sizes().Contains(Edit.Pixels))
            Edit.Pixels=Edit[Mode]==2 ? Window.Last() : Desktop;
    }
    void Audio(const FValues& Next)
    {
        using namespace WLGOptions;
        if (Player.IsValid())
            if (auto* Device=Player->GetWorld()->GetAudioDeviceRaw())
                Device->SetTransientPrimaryVolume(Next[Master]*.01f);
        WLGSoundMix::Set(Next[Sound]*.01f,Next[Voices]*.01f,Next[Music]*.01f);
    }
    void Video(const FValues& Next)
    {
        using namespace WLGOptions;
        if (!PIE) UGameUserSettings::RequestResolutionChange(Next.Pixels.X,Next.Pixels.Y,
            EWindowMode::Type(Next[Mode]),false);
    }
    void Load(APlayerController* PC)
    {
        using namespace WLGOptions;
        Player=PC;
        PIE=PC->GetWorld()->WorldType==EWorldType::PIE;
        Path=FPaths::ProjectSavedDir()/TEXT("Config")/(PIE ? TEXT("WLGMenu-PIE.ini") : TEXT("WLGMenu.ini"));
        FConfigFile File;
        if (FPaths::FileExists(Path)) File.Read(Path);
        for(int I=0;I<Count;++I)
        {
            const auto& R=Rows[I];
            Initial.Choose(I,R.Default);
            auto* V=Variable(I);
            Present[I]=!R.Variable || V!=nullptr;
            if (V)
            {
                Original[I]=V->GetString();
                Observe(Initial,I,V->GetFloat());
            }
            int N=0;
            Stored[I]=Present[I] && File.GetInt(Section,R.Key,N) && N>=R.Lo && N<=R.Hi;
            if (I==AA && Present[I] && !Stored[I] && File.GetInt(Section,TEXT("AA"),N) && N>=0 && N<=4)
            {
                // UE 5.9 BaseScalability maps the old five presets to 0/1/1/2/2.
                N=(N+1)/2;
                Stored[I]=true;
            }
            Preference[I]=Stored[I] ? N : R.Default;
            if (Stored[I]) Edit.Choose(I,N);
            else Edit.Choose(I,Initial[I],Initial.External(I));
        }
        PC->GetViewportSize(Initial.Pixels.X,Initial.Pixels.Y);
        if (auto* VC=PC->GetWorld()->GetGameViewport(); VC && VC->Viewport)
            Initial[Mode]=int(VC->Viewport->GetWindowMode());
        Enumerate();
        if (Initial.Pixels.X<1 || Initial[Mode]==1) Initial.Pixels=Desktop;
        Edit.Pixels=Initial.Pixels;
        int X=0,Y=0;
        if (!PIE && Stored[Mode] && File.GetInt(Section,TEXT("Width"),X) && File.GetInt(Section,TEXT("Height"),Y)
            && (Edit[Mode]==1 || Sizes().Contains(FIntPoint(X,Y))))
        {
            VideoStored=true;
            Edit.Pixels={X,Y}; Fit();
            if (Edit.VideoDiffers(Initial)) Video(Edit);
        }
        else Edit[Mode]=Initial[Mode];
        Saved=Edit;
        Push(Saved,true);
        Use(Saved);
        if (!PIE) LaunchFrame=GFrameCounter+3;
        else {Refresh(Saved); Edit=Saved;}
        UE_LOG(LogTemp,Display,TEXT("WLG_MENU loaded language=%d volume=%d size=%dx%d pie=%d"),Saved[Language],Saved[Master],Saved.Pixels.X,Saved.Pixels.Y,int(PIE));
    }
    bool Save()
    {
        using namespace WLGOptions;
        FConfigFile File;
        const bool SaveVideo=!PIE && (VideoStored || Edit.VideoDiffers(Saved));
        if (!PIE && Edit.VideoDiffers(Saved))
        {
            FValues Actual=Edit;
            if (!ReadVideo(Actual) || Actual.VideoDiffers(Edit))
            {
                UE_LOG(LogTemp,Warning,TEXT("WLG_MENU display preview did not match request"));
                return false; // menu reverts to the previous confirmed mode
            }
            UE_LOG(LogTemp,Display,TEXT("WLG_MENU display verified mode=%d size=%dx%d"),
                   Actual[Mode],Actual.Pixels.X,Actual.Pixels.Y);
        }
        for(int I=0;I<Count;++I)
        {
            const bool Changed=Edit.Changed(I,Saved);
            if (Present[I] && I!=Resolution && (I==Mode ? SaveVideo : (Stored[I] || Changed)))
                File.SetString(Section,Rows[I].Key,*FString::FromInt(I==Mode || Changed ? Edit[I] : Preference[I]));
        }
        if (SaveVideo)
        {
            File.SetString(Section,TEXT("Width"),*FString::FromInt(Edit.Pixels.X));
            File.SetString(Section,TEXT("Height"),*FString::FromInt(Edit.Pixels.Y));
        }
        File.SetString(Section,TEXT("Version"),TEXT("1"));
        // The editor can start a game with -multiprocess. FConfigFile::Write
        // silently skips saves there. Write only our private game preferences.
        FString Data;
        File.WriteToString(Data);
        auto& Files=IFileManager::Get();
        if (Data.IsEmpty() || !Files.MakeDirectory(*FPaths::GetPath(Path),true)) return false;
        const FString Temp=Path+TEXT(".tmp-")+FString::FromInt(FPlatformProcess::GetCurrentProcessId());
        if (!FFileHelper::SaveStringToFile(Data,*Temp,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
        {
            Files.Delete(*Temp);
            return false;
        }
        FString Before[Count];
        if (!Push(Edit,false,Before) || !Files.Move(*Path,*Temp,true,false,false,true))
        {
            for (int I=0;I<Count;++I)
                if (!Before[I].IsEmpty())
                    if (auto* V=Variable(I)) V->ReplaceCurrentPriorityAndTag(*Before[I]);
            IConsoleManager::Get().CallAllConsoleVariableSinks();
            Files.Delete(*Temp);
            return false;
        }
        VideoStored=SaveVideo;
        for (int I=0;I<Count;++I) if (Edit.Changed(I,Saved))
        {
            Stored[I]=true;
            Preference[I]=Edit[I];
        }
        Use(Edit);
        Saved=Edit;
        UE_LOG(LogTemp,Display,TEXT("WLG_MENU saved language=%d volume=%d bob=%d size=%dx%d"),Saved[Language],Saved[Master],Saved[Bob],Saved.Pixels.X,Saved.Pixels.Y);
        return true;
    }
    void Defaults(int I)
    {
        using namespace WLGOptions;
        if (Locked(I)) return;
        Edit.Choose(I,Rows[I].Default);
        if (I==Mode || I==Resolution)
        {
            Edit.Pixels=Desktop;
            Fit();
        }
    }
    void Release()
    {
        using namespace WLGOptions;
        if (PIE)
        {
            for(int I=0;I<Count;++I) if (Applied[I])
                if (auto* V=Variable(I)) V->ReplaceCurrentPriorityAndTag(*Original[I]);
            if (Player.IsValid() && Player->GetWorld())
                if (auto* Device=Player->GetWorld()->GetAudioDeviceRaw()) Device->SetTransientPrimaryVolume(1.f);
        }
        WLGSoundMix::Live.Reset();
        WLGSoundMix::Set(1,1,1);
        WLGWords::Language=WLGWords::Russian;
        WLGWords::CaptionScale=1.;
        *this=FWLGSettings{};
    }
};

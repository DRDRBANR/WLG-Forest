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
        Detail, Texture, Shadow, Forest, Terrain, Shading,
        Light, Reflection, AA, Post, Effects, Motion,
        Master, Sound, Voices, Music, Count };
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
        {TEXT("Gamma"),TEXT("Гамма"),TEXT("Gamma"),16,28,1,22,TEXT("r.TonemapperGamma"),.1},
        {TEXT("Distance"),TEXT("Дальность прорисовки"),TEXT("View distance"),0,4,1,3,TEXT("sg.ViewDistanceQuality")},
        {TEXT("Textures"),TEXT("Текстуры"),TEXT("Textures"),0,4,1,3,TEXT("sg.TextureQuality")},
        {TEXT("Shadows"),TEXT("Тени"),TEXT("Shadows"),0,4,1,3,TEXT("sg.ShadowQuality")},
        {TEXT("Foliage"),TEXT("Растительность"),TEXT("Foliage"),0,4,1,3,TEXT("sg.FoliageQuality")},
        {TEXT("Landscape"),TEXT("Ландшафт"),TEXT("Landscape"),0,4,1,3,TEXT("sg.LandscapeQuality")},
        {TEXT("Shading"),TEXT("Затенение"),TEXT("Shading"),0,4,1,3,TEXT("sg.ShadingQuality")},
        {TEXT("Lighting"),TEXT("Непрямое освещение"),TEXT("Global illumination"),0,4,1,3,TEXT("sg.GlobalIlluminationQuality")},
        {TEXT("Reflections"),TEXT("Отражения"),TEXT("Reflections"),0,4,1,3,TEXT("sg.ReflectionQuality")},
        {TEXT("AA"),TEXT("Сглаживание"),TEXT("Anti-aliasing quality"),0,4,1,3,TEXT("sg.AntiAliasingQuality")},
        {TEXT("Post"),TEXT("Постобработка"),TEXT("Post processing"),0,4,1,3,TEXT("sg.PostProcessQuality")},
        {TEXT("Effects"),TEXT("Спецэффекты"),TEXT("Visual effects"),0,4,1,3,TEXT("sg.EffectsQuality")},
        {TEXT("Blur"),TEXT("Размытие в движении"),TEXT("Motion blur"),0,4,1,0,TEXT("r.MotionBlurQuality")},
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
        FIntPoint Pixels=FIntPoint::ZeroValue;
        int& operator[](int Id) {return V[Id];}
        int operator[](int Id) const {return V[Id];}
        bool VideoDiffers(const FValues& B) const {return V[Mode]!=B[Mode] || Pixels!=B.Pixels;}
        bool Differs(const FValues& B) const
        {
            for(int I=0;I<Count;++I) if(V[I]!=B[I]) return true;
            return Pixels!=B.Pixels;
        }
    };
    inline bool Slider(int I) {return Rows[I].Hi-Rows[I].Lo>9;}
    inline int Value(int I,int N) {return FMath::Clamp(N,Rows[I].Lo,Rows[I].Hi);}
    inline IConsoleVariable* Variable(int I)
    {
        return Rows[I].Variable ? IConsoleManager::Get().FindConsoleVariable(Rows[I].Variable) : nullptr;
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
    bool VideoStored=false;
    uint64 CapFrame=0;
    FValues Initial;
    static constexpr const TCHAR* Section=TEXT("WLG");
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
        if (Initial[Mode]==2) Window.AddUnique(Initial.Pixels);
        for (auto* List:{&Full,&Window})
        {
            List->RemoveAll([](FIntPoint A){return A.X<640 || A.Y<480;});
            List->Sort([](FIntPoint A,FIntPoint B){return A.X==B.X ? A.Y<B.Y : A.X<B.X;});
            if (List->IsEmpty()) List->Add(Desktop);
        }
    }
    void SetVariable(int I,int N)
    {
        using namespace WLGOptions;
        if (auto* V=Variable(I))
        {
            auto Set=[this,V](auto NewValue)
            {
                if (PIE) V->ReplaceCurrentPriorityAndTag(NewValue);
                else V->Set(NewValue,ECVF_SetByConsole);
            };
            if (I==Limit) Set(Caps[N]);
            else if (Rows[I].Factor!=1.) Set(float(N*Rows[I].Factor));
            else Set(N);
            Applied[I]=true;
        }
    }
    void Use(const FValues& Next,bool Loading)
    {
        using namespace WLGOptions;
        for (int I=0;I<Count;++I)
        {
            if (Loading ? !Stored[I] : Next[I]==Saved[I]) continue;
            Stored[I]=true;
            SetVariable(I,Next[I]);
        }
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
        // The native launcher runs its deferred t.MaxFPS command after map
        // startup. Only reapply a cap the player actually chose, once.
        if (CapFrame && GFrameCounter>=CapFrame)
        {
            CapFrame=0;
            SetVariable(WLGOptions::Limit,Saved[WLGOptions::Limit]);
        }
    }
    void BeginEdit()
    {
        using namespace WLGOptions;
        // The launcher sets the cap after startup and lets the player
        // change the render scale with function keys during play.
        if (auto* C=Variable(Percent))
        {
            const int N=FMath::RoundToInt(C->GetFloat());
            if (N>=Rows[Percent].Lo && N<=Rows[Percent].Hi) Saved[Percent]=N;
        }
        if (auto* C=Variable(Limit))
            for (int I=0;I<int(UE_ARRAY_COUNT(Caps));++I)
                if (Caps[I]==FMath::RoundToInt(C->GetFloat())) Saved[Limit]=I;
        Edit=Saved;
    }
    const TArray<FIntPoint>& Sizes() const {return Edit[WLGOptions::Mode]==2 ? Window : Full;}
    bool Locked(int I) const
    {
        using namespace WLGOptions;
        return (PIE && (I==Mode || I==Resolution)) || (I==Resolution && Edit[Mode]==1) ||
            (Rows[I].Variable && !Variable(I));
    }
    void Fit()
    {
        using namespace WLGOptions;
        if (Edit[Mode]==1 || !Sizes().Contains(Edit.Pixels)) Edit.Pixels=Desktop;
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
            Initial[I]=R.Default;
            if (auto* V=Variable(I))
            {
                Original[I]=V->GetString();
                const int N=FMath::RoundToInt(V->GetFloat()/R.Factor);
                if (I==Limit)
                {
                    Initial[I]=8;
                    for (int J=0;J<9;++J) if (Caps[J]==N) Initial[I]=J;
                }
                else if (N>=R.Lo && N<=R.Hi) Initial[I]=N;
            }
            int N=0;
            Stored[I]=File.GetInt(Section,R.Key,N) && N>=R.Lo && N<=R.Hi;
            Edit[I]=Stored[I] ? N : Initial[I];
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
        Use(Saved,true);
        if (!PIE && Stored[Limit]) CapFrame=GFrameCounter+2;
        UE_LOG(LogTemp,Display,TEXT("WLG_MENU loaded language=%d volume=%d size=%dx%d pie=%d"),Saved[Language],Saved[Master],Saved.Pixels.X,Saved.Pixels.Y,int(PIE));
    }
    bool Save()
    {
        using namespace WLGOptions;
        FConfigFile File;
        const bool SaveVideo=!PIE && (VideoStored || Edit.VideoDiffers(Saved));
        for(int I=0;I<Count;++I)
            if (I!=Resolution && (I==Mode ? SaveVideo : (Stored[I] || Edit[I]!=Saved[I])))
                File.SetString(Section,Rows[I].Key,*FString::FromInt(Edit[I]));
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
        if (!FFileHelper::SaveStringToFile(Data,*Temp,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM) ||
            !Files.Move(*Path,*Temp,true,false,false,true))
        {
            Files.Delete(*Temp);
            return false;
        }
        VideoStored=SaveVideo;
        Use(Edit,false);
        Saved=Edit;
        UE_LOG(LogTemp,Display,TEXT("WLG_MENU saved language=%d volume=%d bob=%d size=%dx%d"),Saved[Language],Saved[Master],Saved[Bob],Saved.Pixels.X,Saved.Pixels.Y);
        return true;
    }
    void Defaults(int I)
    {
        using namespace WLGOptions;
        if (Locked(I)) return;
        Edit[I]=Rows[I].Default;
        if (I==Mode || I==Resolution) Edit.Pixels=Desktop;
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

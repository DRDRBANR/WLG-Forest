#pragma once

#include "WLGSoundMix.h"
#include "Engine/World.h"
#include "HAL/FileManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWaveProcedural.h"

// Private development builds can read the original Mac exports without a
// cook. Only the scene folders are searched, never the demo mixes.
namespace WLGRecordings
{
    struct FPlaying
    {
        TWeakObjectPtr<UAudioComponent> Source;
        TWeakObjectPtr<USoundWaveProcedural> Wave;
        FString Loop;
    };
    struct FBank
    {
        TMap<FString,FString> Paths;
        TMap<FString,int32> Variations;
        TArray<FPlaying> Playing;
        TWeakObjectPtr<UAudioComponent> Speech,Music;
        TArray<uint8> Repeat;
        bool Paused=false, Advance=false;
    };
    inline FBank& Bank() { static FBank B; return B; }

    inline void StopSpeech()
    {
        auto& Slot=Bank().Speech;
        if (auto* C=Slot.Get()) C->FadeOut(.04f,0.f);
        Slot.Reset();
    }

    inline void Reset()
    {
        for (auto& P:Bank().Playing) if (auto* C=P.Source.Get()) C->Stop();
        Bank()=FBank{};
    }

    inline void Index(UWorld* W)
    {
        if (!W || !W->AllowAudioPlayback()) return;
        FString Root=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir());
        FPaths::NormalizeDirectoryName(Root);
        for (int32 I=0;I<6;++I)
        {
            FString Folder=Root/TEXT("Design/Exports");
            if (FPaths::FileExists(Folder/TEXT("Voices/Voices.csv")))
            {
                for (auto Scene:{TEXT("Apartment"),TEXT("Radio"),TEXT("Jaeger"),TEXT("Jar"),TEXT("Chatters"),TEXT("Dryer"),
                                TEXT("StreamHouse"),TEXT("Raid"),TEXT("Sleds"),TEXT("Blizzard"),TEXT("Home")})
                {
                    const FString Dir=Folder/(FString(TEXT("LS_"))+Scene)/TEXT("Audio");
                    TArray<FString> Files;
                    IFileManager::Get().FindFiles(Files,*(Dir/TEXT("*.wav")),true,false);
                    for (const FString& File:Files)
                    {
                        FString Key=FPaths::GetBaseFilename(File);
                        if (Key.StartsWith(TEXT("VO_")))
                        {
                            int32 End=INDEX_NONE;
                            if (!Key.Mid(3).FindChar(TEXT('_'),End)) continue;
                            Key=Key.Left(3+End);
                        }
                        else if (!Key.StartsWith(TEXT("FX_")) && !Key.StartsWith(TEXT("MX_"))) continue;
                        Bank().Paths.Add(Key,Dir/File);
                    }
                }
                break;
            }
            Root=FPaths::GetPath(Root);
        }
        UE_LOG(LogTemp,Display,TEXT("WLG_RECORDINGS indexed=%d"),Bank().Paths.Num());
    }

    // Chunk lengths include neither the eight-byte header nor odd-byte
    // alignment. Refuse truncated PCM and Git LFS pointer files.
    inline bool Read(const FString& Path,TArray<uint8>& Data,int32& Channels)
    {
        TArray<uint8> In;
        if (!FFileHelper::LoadFileToArray(In,*Path) || In.Num()<44 ||
            FMemory::Memcmp(In.GetData(),"RIFF",4) || FMemory::Memcmp(In.GetData()+8,"WAVE",4)) return false;
        int32 Ch=0;
        for (int32 I=12;I<=In.Num()-8;)
        {
            const uint8* P=In.GetData()+I;
            uint32 Size=0;
            FMemory::Memcpy(&Size,P+4,4);
            if (Size>uint32(In.Num()-I-8)) return false;
            if (!FMemory::Memcmp(P,"fmt ",4))
            {
                if (Size<16 || P[8]!=1 || P[9] || (P[10]!=1 && P[10]!=2) || P[11] ||
                    P[12]!=0x80 || P[13]!=0xbb || P[14] || P[15] || P[22]!=16 || P[23]) return false;
                Ch=P[10];
            }
            if (!FMemory::Memcmp(P,"data",4) && Ch && Size && Size%(2*Ch)==0)
            {
                Channels=Ch;
                Data.Append(P+8,int32(Size));
                return true;
            }
            I+=8+int32(Size)+(Size&1);
        }
        return false;
    }

    inline UAudioComponent* Play(UWorld* W,const FString& Key,WLGSoundMix::EBus Bus,
                                 bool Loop=false,const FVector* At=nullptr,float ClipGain=1.f)
    {
        auto& B=Bank();
        const auto* File=B.Paths.Find(Key);
        if (!File || !W || W->bIsTearingDown || !W->AllowAudioPlayback()) return nullptr;
        TArray<uint8> PCM;
        int32 Channels=0;
        if (!Read(*File,PCM,Channels))
        {
            UE_LOG(LogTemp,Warning,TEXT("WLG_RECORDINGS invalid %s"),*Key);
            return nullptr;
        }
        auto* Wave=NewObject<USoundWaveProcedural>(GetTransientPackageAsObject(),NAME_None,RF_Transient);
        Wave->SetSampleRate(48000);
        Wave->NumChannels=Channels;
        Wave->bLooping=false;
        const float Duration=float(PCM.Num())/(96000.f*Channels);
        Wave->Duration=Loop ? INDEFINITELY_LOOPING_DURATION : Duration;
        Wave->QueueAudio(PCM.GetData(),PCM.Num());
        UAudioComponent* C=nullptr;
        const float Gain=ClipGain*WLGSoundMix::Levels[Bus];
        if (At)
        {
            auto* Range=NewObject<USoundAttenuation>(Wave,NAME_None,RF_Transient);
            Range->Attenuation.bSpatialize=true;
            Range->Attenuation.bAttenuate=true;
            Range->Attenuation.AttenuationShapeExtents=FVector(550.,0.,0.);
            Range->Attenuation.FalloffDistance=4200.f;
            C=UGameplayStatics::SpawnSoundAtLocation(W,Wave,*At,FRotator::ZeroRotator,Gain,1.f,0.f,Range);
        }
        else C=UGameplayStatics::SpawnSound2D(W,Wave,Gain,1.f,0.f,nullptr,false,true);
        if (!C) return nullptr;
        if (!Loop) C->StopDelayed(Duration+.06f);
        else B.Repeat=MoveTemp(PCM);
        WLGSoundMix::Track(C,Bus,ClipGain);
        B.Playing.Add(FPlaying{C,Wave,Loop ? Key : FString()});
        if (Bus==WLGSoundMix::Voice)
        {
            StopSpeech();
            B.Speech=C;
        }
        if (Loop && Bus==WLGSoundMix::Music) B.Music=C;
        UE_LOG(LogTemp,Display,TEXT("WLG_RECORDINGS play=%s duration=%.3f"),*Key,Duration);
        return C;
    }

    inline void Tick(bool Paused)
    {
        auto& B=Bank();
        B.Playing.RemoveAllSwap([](const FPlaying& P){return !P.Source.IsValid();});
        for (auto& P:B.Playing)
        {
            if (B.Paused!=Paused) P.Source->SetPaused(Paused);
            if (!Paused && !P.Loop.IsEmpty() && P.Wave.IsValid() && P.Wave->GetAvailableAudioByteCount()<192000)
                P.Wave->QueueAudio(B.Repeat.GetData(),B.Repeat.Num());
        }
        B.Paused=Paused;
    }
    inline void FadeMusic(float Seconds)
    {
        if (auto* C=Bank().Music.Get()) C->FadeOut(Seconds,0.f);
        for (auto& P:Bank().Playing) P.Loop.Empty();
        Bank().Repeat.Empty();
        Bank().Music.Reset();
    }
    inline bool Say(UWorld* W,int32 Id)
    {
        return Play(W,FString::Printf(TEXT("VO_%02d"),Id),WLGSoundMix::Voice)!=nullptr;
    }
    inline bool Fx(UWorld* W,const TCHAR* Cue,int32 Count=1,float Gain=1.f)
    {
        int32& Next=Bank().Variations.FindOrAdd(Cue);
        Next=Next%Count+1;
        return Play(W,FString::Printf(TEXT("FX_%s_%02d"),Cue,Next),WLGSoundMix::Effects,false,nullptr,Gain)!=nullptr;
    }
    inline bool Foot(UWorld* W,bool Snow,bool Run)
    {
        constexpr float StepGain=.891251f; // -1 dB on both surfaces
        if (Snow) return Run ? Fx(W,TEXT("SnowRun"),6,StepGain) : Fx(W,TEXT("SnowWalk"),8,StepGain);
        return Run ? Fx(W,TEXT("WoodRun"),5,StepGain) : Fx(W,TEXT("WoodWalk"),6,StepGain);
    }
}

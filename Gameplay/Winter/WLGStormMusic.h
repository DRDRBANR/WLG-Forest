#pragma once

#include "CoreMinimal.h"
#include "Components/AudioComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "Sound/SoundWave.h"

// The score follows the player, then the radio shot's own clock. Stops and
// detours in the playable whiteout must not restart it or exhaust its tail.
class FWLGStormMusic
{
    TSharedPtr<FStreamableHandle> Request;
    TWeakObjectPtr<UAudioComponent> Source;
    double Rise=0.;
    float Volume=0.f;

public:
    void Reset()
    {
        if (auto* C=Source.Get()) C->Stop();
        Source.Reset();
        Request.Reset();
        Rise=0.;
        Volume=0.f;
    }

    void Bind()
    {
        Reset();
        // Keep the imported wave alive without a synchronous load during the walk.
        if (FPackageName::DoesPackageExist(TEXT("/Game/WLG_Story/Audio/MX_Whiteout")))
            Request=UAssetManager::GetStreamableManager().RequestAsyncLoad(
                TArray<FSoftObjectPath>{FSoftObjectPath(TEXT("/Game/WLG_Story/Audio/MX_Whiteout.MX_Whiteout"))});
    }

    void Fade(double Progress)
    {
        if (Progress>=1.) { Reset(); return; }
        if (auto* C=Source.Get())
            C->SetVolumeMultiplier(Volume*float(1.-FMath::SmoothStep(0.,1.,Progress)));
    }

    void Walk(UWorld* World,float Dt,double Walking,bool Ending,double SnowVeil,bool Cuts)
    {
        if (!Request.IsValid() || Walking<=0.) return;
        // With camera cuts off the first radio hiss immediately follows
        // the final gust. A turn at the edge uses the same veil without Ending.
        if (Ending)
        {
            if (!Cuts) Fade(SnowVeil);
            return;
        }
        if (Rise>=4. || !Request->HasLoadCompleted()) return;
        if (!World || !World->AllowAudioPlayback() || World->bIsTearingDown) { Reset(); return; }
        Rise=FMath::Min(4.,Rise+FMath::Clamp(double(Dt),0.,.1));
        Volume=float(FMath::SmoothStep(0.,4.,Rise));
        if (Volume<.001f) return;
        if (auto* C=Source.Get()) C->SetVolumeMultiplier(Volume);
        else
        {
            auto* Wave=Cast<USoundWave>(Request->GetLoadedAsset());
            if (!Wave || !Wave->bLooping) { Reset(); return; }
            Source=UGameplayStatics::SpawnSound2D(World,Wave,Volume,1.f,0.f,nullptr,false,true);
            if (!Source.IsValid()) Reset();
        }
    }
};

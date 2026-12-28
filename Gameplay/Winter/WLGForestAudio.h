#pragma once

#include "CoreMinimal.h"
#include "WLGRaidBeat.h"
#include "WLGSoundMix.h"
#include "Components/AudioComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "Sound/SoundWave.h"

// One stereo bed per walk. Keep the playhead through a visit so stepping
// outside repeatedly never retriggers the same owl call.
class FWLGForestAudio
{
    // -22 dB relative to the original cooked loop. Keep the SoundWave at unity.
    static constexpr float ForestLevel=.07943282f;
    TSharedPtr<FStreamableHandle> Request;
    TWeakObjectPtr<UAudioComponent> Source;
    double Outside=0.;
    float Volume=0.f;

    // All the attenuation happens OUTSIDE the walls. The inner cabin door
    // and mill grille are interactive props, not the boundary of either room.
    static double Clearance(const FVector& P,double X,double Y,double Floor,double Roof)
    {
        return FMath::Max(FMath::Max(FMath::Abs(P.X)-X,FMath::Abs(P.Y)-Y),
                          FMath::Max(Floor-P.Z,P.Z-Roof));
    }

    static double Distance(const FVector& P,const FTransform& Cabin,const FTransform& Mill)
    {
        if (P.Z < -4500.) return 0.; // Separate loft below the map.
        return FMath::Min(Clearance(Cabin.InverseTransformPosition(P),420.,355.,-5.,420.),
                          Clearance(Mill.InverseTransformPosition(P),710.,454.,-10.,460.));
    }

    void Silence()
    {
        if (Volume>0.f && Source.IsValid()) Source->SetPaused(true);
        Volume=0.f;
    }

public:
    void Reset()
    {
        if (auto* C=Source.Get()) C->Stop();
        Source.Reset();
        Request.Reset();
        Outside=0.;
        Volume=0.f;
    }

    void Bind()
    {
        Reset();
        // Optional until the Windows editor imports the WAV. Stream it during
        // the prologue and retain the handle through garbage collection.
        if (FPackageName::DoesPackageExist(TEXT("/Game/WLG_Story/Audio/AMB_Forest_Loop")))
            Request=UAssetManager::GetStreamableManager().RequestAsyncLoad(
                TArray<FSoftObjectPath>{FSoftObjectPath(TEXT("/Game/WLG_Story/Audio/AMB_Forest_Loop.AMB_Forest_Loop"))});
    }

    void Pause()
    {
        Silence();
        Outside=0.;
    }

    void Tick(UWorld* W,float Dt,bool Outdoors,const FVector& Pawn,const FVector& Eye,
              const FTransform* Cabin,const FTransform* Mill,const FWLGRaidBeat& Beat)
    {
        if (!Request.IsValid()) return;
        // The flight gust precedes Whiteout. Do not restart at the landing
        // when the pawn is placed outside again, even if the exit is missing.
        if (Beat.Time>=FWLGRaidBeat::Takeoff || Beat.Done) { Reset(); return; }
        const float Effects=WLGSoundMix::Levels[WLGSoundMix::Effects];
        if (Effects<=0.f || !Outdoors || !Cabin || !Mill || !W || W->bIsTearingDown || !W->AllowAudioPlayback())
        {
            Pause();
            return;
        }
        const double D=FMath::Min(Distance(Pawn,*Cabin,*Mill),Distance(Eye,*Cabin,*Mill));
        if (D<=0.) { Pause(); return; }
        if (!Request->HasLoadCompleted()) return;
        Outside=FMath::Min(1.4,Outside+FMath::Min(.1,double(Dt)));
        const double Wall=FWLGRaidBeat::Ease(0.,180.,D);
        const double Return=FWLGRaidBeat::Ease(0.,1.4,Outside);
        const double Wind=FWLGRaidBeat::Ease(FWLGRaidBeat::Takeoff-1.2,FWLGRaidBeat::Takeoff,Beat.Time);
        const float Envelope=float(FMath::Min(Wall,Return)*(1.-Wind));
        // Gate the transition itself so a low mix setting cannot move the doorway.
        if (Envelope<.0001f) { Silence(); return; }
        const float Gain=ForestLevel*Effects*Envelope;
        if (auto* C=Source.Get())
        {
            if (Gain!=Volume) C->SetVolumeMultiplier(Gain);
            if (Volume==0.f) C->SetPaused(false);
        }
        else
        {
            auto* Wave=Cast<USoundWave>(Request->GetLoadedAsset());
            if (!Wave || !Wave->bLooping) { Reset(); return; }
            Source=UGameplayStatics::SpawnSound2D(W,Wave,Gain,1.f,0.f,nullptr,false,true);
            if (!Source.IsValid()) { Reset(); return; } // No audio device for this world.
        }
        Volume=Gain;
    }
};

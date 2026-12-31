#pragma once
#include "WLGRecordings.h"

#include "WLGBlizzard.h"
#include "WLGKeyHelpers.h"
#include "WLGFoley.h"
#include "WLGStream.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"

// Handles the playable walk, not the camera shots. The only marks in the
// snow are the player's footprints. No compass or task arrow in the storm.
struct FWLGStormWalk
{
    FWLGBlizzard Progress;
    FWLGKeyHelpers Helpers;
    TWeakObjectPtr<APlayerController> Held;
    TWeakObjectPtr<UCharacterMovementComponent> Boots;
    FWLGFoley Breath[2];
    TWeakObjectPtr<UAudioComponent> WindTrack, Reunion;
    bool Together=false;
    double GuideDistance=0.,LastRing=-100.;
    int GuideRing=0;
    static constexpr float Shelter=.065f;
    FVector Previous=FVector::ZeroVector, Clearing=FVector::ZeroVector;
    double Clock=0., SnowVeil=0., Step=0., NextWind=0.;
    float Speed=0.f;
    int32 Gust=0, Footfall=0;
    bool Ending=false, Turning=false;

    void Unlock()
    {
        if (auto* PC=Held.Get())
        {
            PC->SetIgnoreMoveInput(false);
            PC->SetIgnoreLookInput(false);
        }
        Held.Reset();
    }

    void Lock(APlayerController* PC)
    {
        if (Held.Get()==PC) return;
        Unlock();
        Held=PC;
        PC->SetIgnoreMoveInput(true);
        PC->SetIgnoreLookInput(true);
        if (auto* C=Cast<ACharacter>(PC->GetPawn()))
        {
            C->ConsumeMovementInputVector();
            C->GetCharacterMovement()->StopMovementImmediately();
        }
    }

    void RestoreSpeed()
    {
        if (auto* Move=Boots.Get()) Move->MaxWalkSpeed=Speed;
        Boots.Reset();
    }

    void Reset()
    {
        Unlock();
        RestoreSpeed();
        if (WindTrack.IsValid()) WindTrack->FadeOut(.25f,0.f);
        if (Reunion.IsValid()) WLGRecordings::FadeMusic(.4f);
        Helpers.Reset();
        for (auto& Sound:Breath) Sound.Reset();
        *this=FWLGStormWalk{};
    }

    void Begin(APawn* Pawn, FVector Stage)
    {
        Reset();
        Previous=Pawn->GetActorLocation();
        Clearing=Stage;
        if (auto* C=Cast<ACharacter>(Pawn))
        {
            Boots=C->GetCharacterMovement();
            Speed=Boots->MaxWalkSpeed;
        }
    }

    void Reunite(UWorld* World)
    {
        if (Together) return;
        Together=true;
        if (WindTrack.IsValid()) WindTrack->AdjustVolume(2.15f,Shelter);
        for (auto& Sound:Breath) Sound.FadeWind();
        WLGRecordings::FadeMusic(.65f);
        Reunion=WLGRecordings::Play(World,TEXT("MX_Reunion"),WLGSoundMix::Music,true,nullptr,.2187f);
    }

    void Air(UWorld* World, float Dt, bool Wind)
    {
        Clock+=Dt;
        for (auto& Sound:Breath) Sound.Tick(Dt);
        if (!Wind && Reunion.IsValid())
        {
            WLGRecordings::FadeMusic(1.09f);
            Reunion.Reset();
        }
        if (!Wind && WindTrack.IsValid())
        {
            WindTrack->FadeOut(1.f,0.f);
            WindTrack.Reset();
        }
        if (Wind && Clock>=NextWind)
        {
            WindTrack=WLGRecordings::Play(World,TEXT("FX_Wind_01"),WLGSoundMix::Effects,false,nullptr,Together ? Shelter : 1.f);
            if (!WindTrack.IsValid()) Breath[Gust%2].Wind(World,Gust,Together ? Shelter : 1.f);
            NextWind=Clock+(WindTrack.IsValid() ? 35.82 : 5.97);
            ++Gust;
        }
    }

    void Tracks(APawn* Pawn, float Dt, double Cm, double Length)
    {
        if (Cm>0. && Cm<450.*Dt+4.) Step+=Cm;
        if (Step>=Length)
        {
            Step=FMath::Fmod(Step,Length);
            if (!WLGRecordings::Foot(Pawn->GetWorld(),true,false)) Breath[0].Boot(Pawn->GetWorld(),++Footfall);
        }
    }

    void Trail(APawn* Pawn,float Dt,const FVector& Door,FWLGFoley& Reply)
    {
        const FVector P=Pawn->GetActorLocation();
        const double Cm=FVector::Dist2D(P,Previous);
        Tracks(Pawn,Dt,Cm,66.);
        // Only forward progress earns an answer from the guides. No bell
        // loop while idle, backtracking or within earshot of the door cue.
        const double Left=FVector::Dist2D(P,Door);
        if (Cm<450.*Dt+4.) GuideDistance+=FVector::Dist2D(Previous,Door)-Left;
        constexpr double Marks[]={525.,1860.,3460.};
        if (Together && Cm>.01 && Left>1710. && GuideRing<int(UE_ARRAY_COUNT(Marks)) &&
            GuideDistance>=Marks[GuideRing] && Clock-LastRing>=9.)
        {
            using Bell=WLGFoleyDSP::EStormBell;
            Reply.StormBell(Pawn->GetWorld(),GuideRing==1 ? Bell::Sweep : Bell::Trail,GuideRing==1 ? .44f : .52f);
            LastRing=Clock;
            ++GuideRing;
        }
        Previous=P;
    }

    float Density() const
    {
        // Keep the same low visibility while walking, in the shots and
        // after both chats join. The opaque cut is a separate canvas fade.
        return float(.672+.014*FMath::Sin(Clock*.51)+.008*FMath::Sin(Clock*1.23));
    }

    void Place(APlayerController* PC, APawn* Pawn)
    {
        FHitResult Hit;
        const FVector Z(0.,0.,380.);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(WLGStormMark),true,Pawn);
        FVector Mark=Clearing;
        if (Pawn->GetWorld()->LineTraceSingleByChannel(Hit,Mark+Z,Mark-Z,ECC_Visibility,Query)
            && Hit.ImpactNormal.Z>.66) Mark.Z=Hit.ImpactPoint.Z;
        Mark.Z+=Pawn->GetSimpleCollisionHalfHeight()+2.;
        const FRotator Facing(0.,0.,0.);
        Pawn->SetActorLocationAndRotation(Mark,Facing,false,nullptr,ETeleportType::TeleportPhysics);
        PC->SetControlRotation(FRotator(-6.,0.,0.));
        Previous=Mark;
        Step=0.;
    }

    bool Walk(APlayerController* PC, APawn* Pawn, float Dt)
    {
        const FVector P=Pawn->GetActorLocation();
        const double Cm=FVector::Dist2D(P,Previous);
        Previous=P;
        if (Ending || Turning)
        {
            SnowVeil=FMath::Min(1.,SnowVeil+Dt/1.18);
            if (SnowVeil<1.) return false;
            // Cut on a completely opaque gust. If the player headed out of
            // the playable terrain early, let them keep their walking time.
            Place(PC,Pawn);
            Unlock();
            Turning=false;
            if (Ending) RestoreSpeed();
            return Ending;
        }
        SnowVeil=FMath::Max(0.,SnowVeil-Dt/.86);
        if (auto* M=Boots.Get())
        {
            const float Deep=float(FMath::SmoothStep(0.,5.,Clock));
            const float Drag=float(67.+11.*FMath::Cos(1.11*Clock)-7.*FMath::Sin(.48*Clock));
            M->MaxWalkSpeed=FMath::Min(M->MaxWalkSpeed,FMath::Lerp(Speed,Drag,Deep));
        }
        Tracks(Pawn,Dt,Cm,52.);
        const bool Edge=FMath::Abs(P.X)>18100. || FMath::Abs(P.Y)>14900.;
        Ending=Progress.Walk(Dt,Cm,Edge);
        if (!Ending && !Edge) return false;
        Turning=!Ending;
        Lock(PC);
        UE_LOG(LogTemp,Display,TEXT("WLG_STORM walked=%.2f end=%d at %s"),
               Progress.Walking,int32(Ending),*P.ToString());
        return false;
    }

    void Arm(APlayerController* PC)
    {
        Lock(PC);
        Progress.Arm(PC->IsInputKeyDown(EKeys::E));
        Helpers.Prepare(PC->GetWorld());
    }

    bool Join(APlayerController* PC, float Dt)
    {
        const bool Down=PC->IsInputKeyDown(EKeys::E) || PC->WasInputKeyJustPressed(EKeys::E);
        UWorld* W=PC->GetWorld();
        const int Taps=Progress.Attempts;
        const double Joint=Progress.Joint;
        const double Assist=Progress.Assist, Strain=Progress.Strain, Broken=Progress.Broken;
        const bool Joined=Progress.Press(Dt,Down);
        if (Progress.Attempts!=Taps)
        {
            Breath[0].FrozenTap(W,Progress.Attempts);
            UE_LOG(LogTemp,Verbose,TEXT("WLG_STORM ice tap=%d joint=%.2f frost=%.2f"),
                   Progress.Attempts,Progress.Joint,Progress.Frost());
        }
        if (Assist==0. && Progress.Assist>0.)
            UE_LOG(LogTemp,Display,TEXT("WLG_STORM ice helpers t=%.3f"),Progress.Age);
        if (Joint>0. && Progress.Joint==0.)
            UE_LOG(LogTemp,Display,TEXT("WLG_STORM ice refrozen t=%.3f"),Progress.Age);
        if (Strain==0. && Progress.Strain>0.)
        {
            Breath[0].IceStrain(W);
            UE_LOG(LogTemp,Display,TEXT("WLG_STORM ice strain t=%.3f"),Progress.Age);
        }
        if (Broken==0. && Progress.Broken>0.)
        {
            Breath[0].IceBreak(W);
            UE_LOG(LogTemp,Display,TEXT("WLG_STORM ice broken t=%.3f"),Progress.Age);
        }
        if (!Joined)
        {
            Helpers.Push(PC,Progress);
            return false;
        }
        // The waltz takes the live helpers on this same tick.
        Unlock();
        return true;
    }

    static void Fade(UCanvas* C,double Opacity,bool White=true)
    {
        if (Opacity<=0.) return;
        const float A=float(FMath::SmoothStep(0.,1.,Opacity));
        C->K2_DrawTexture(nullptr,{0.,0.},{double(C->SizeX),double(C->SizeY)},{0.,0.},{1.,1.},
            White ? FLinearColor(1.f,1.f,1.f,A) : FLinearColor(.58f,.686f,.82f,A),BLEND_Translucent);
    }

    void Prompt(UCanvas* C) const
    {
        FWLGFrozenKey(C->SizeX,C->SizeY,Progress).Draw(C);
    }
};

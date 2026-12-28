#pragma once

#include "WLGBlizzard.h"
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
    TWeakObjectPtr<APlayerController> Held;
    TWeakObjectPtr<UCharacterMovementComponent> Boots;
    FWLGFoley Breath[2];
    FVector Previous=FVector::ZeroVector, Clearing=FVector::ZeroVector;
    double Clock=0., SnowVeil=0., Step=0., NextWind=0., Pulse=0.;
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

    void Air(UWorld* World, float Dt, bool Wind)
    {
        Clock+=Dt;
        for (auto& Sound:Breath) Sound.Tick(Dt);
        if (Wind && Clock>=NextWind)
        {
            Breath[Gust%2].Wind(World,Gust);
            NextWind=Clock+5.97;
            ++Gust;
        }
    }

    void Tracks(APawn* Pawn, float Dt, double Cm, double Length)
    {
        if (Cm>0. && Cm<450.*Dt+4.) Step+=Cm;
        if (Step>=Length)
        {
            Step=FMath::Fmod(Step,Length);
            Breath[0].Boot(Pawn->GetWorld(),++Footfall);
        }
    }

    void Trail(APawn* Pawn,float Dt)
    {
        const FVector P=Pawn->GetActorLocation();
        Tracks(Pawn,Dt,FVector::Dist2D(P,Previous),66.);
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
    }

    bool Join(APlayerController* PC, float Dt)
    {
        const bool Down=PC->IsInputKeyDown(EKeys::E) || PC->WasInputKeyJustPressed(EKeys::E);
        Pulse=Down && !Progress.Held ? 1. : FMath::Max(0.,Pulse-6.*Dt);
        if (!Progress.Press(Dt,Down)) return false;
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
        using namespace WLGStream;
        const double X=C->SizeX*.5, H=C->SizeY, Y=.763*H;
        const double S=FMath::Min(H/900.,C->SizeX/850.);
        const auto Point=[&](double A,double B){ return FVector2D(X+A*S,Y+B*S); };
        const FLinearColor Gold(1.f,.594f,.122f), Purple(.705f,.36f,1.f);
        const FLinearColor Dim(.128f,.135f,.207f);
        const double P=Progress.Charge/FWLGBlizzard::Taps;
        C->K2_DrawTexture(nullptr,Point(-247.,-57.),{494.*S,129.*S},{0.,0.},{1.,1.},
                          FLinearColor(.005f,.008f,.026f,.84f),BLEND_Translucent);
        Text(C,TEXT("Объединить чаты"),Point(0.,-27.),32.*S,435.*S,Snow);
        for (int Side: {-1,1})
        {
            const auto Color=Side<0 ? Gold : Purple;
            for (int J=0; J<6; ++J)
            {
                const double Start=Side*(222.-31.*J);
                const double U=FMath::Clamp(6.*P-J,0.,1.);
                C->K2_DrawLine(Point(Start,13.),Point(Start-Side*26.,13.),float(7.*S),Dim);
                if (U>0.) C->K2_DrawLine(Point(Start,13.),Point(Start-Side*26.*U,13.),float(7.*S),Color);
            }
        }
        const double R=19.+3.*Pulse;
        Box(C,X-R*S,Y+(13.-R)*S,R*2.*S,R*2.*S,Snow);
        Text(C,TEXT("E"),Point(0.,13.),(28.+3.*Pulse)*S,38.*S,Ink);
        Text(C,TEXT("Быстро нажимай E"),Point(0.,51.),19.*S,400.*S,Snow);
    }
};

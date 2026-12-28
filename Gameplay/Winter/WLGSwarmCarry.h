#pragma once

#include "Components/CapsuleComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"

// The swarm owns movement for one short flight. Keep free look so Denis can
// see the escort, the ducks falling behind and the runners under his feet.
class FWLGSwarmCarry
{
    TWeakObjectPtr<APlayerController> Controller;
    TWeakObjectPtr<APawn> Walker;
    EMovementMode PriorMode = MOVE_Walking;
    uint8 PriorCustom = 0;
    FVector From = FVector::ZeroVector, Seat = FVector::ZeroVector;
    FVector StepAside = FVector::RightVector;
    double Duration = 0., Clock = 0., Height=154.;
    bool OverTrees=false;

public:
    bool Holding() const { return Controller.IsValid(); }

    void Begin(APlayerController* PC, APawn* Pawn, const FTransform& Sled, bool AcrossForest=false)
    {
        if (Holding()) return;
        Controller = PC;
        Walker = Pawn;
        PC->SetIgnoreMoveInput(true);
        Pawn->ConsumeMovementInputVector();
        if (auto* C = Cast<ACharacter>(Pawn))
        {
            auto* Move = C->GetCharacterMovement();
            PriorMode = Move->MovementMode;
            PriorCustom = Move->CustomMovementMode;
            Move->StopMovementImmediately();
            Move->DisableMovement();
        }
        From = Pawn->GetActorLocation();
        // FT95 FX_Rider. The pawn's origin is the centre of its capsule.
        Seat = Sled.TransformPosition(FVector(-4.5,0.,53.7));
        StepAside = Sled.GetUnitAxis(EAxis::Y).GetSafeNormal2D();
        Seat.Z += Pawn->GetSimpleCollisionHalfHeight();
        Clock = 0.;
        const double Distance=FVector::Dist2D(From,Seat);
        Duration = FMath::Clamp(Distance/610.,2.55,7.);
        Height=154.;
        OverTrees=AcrossForest;
        if (OverTrees)
        {
            // A flight from the rim can cross the ridge. Sample the snow
            // once before takeoff, leaving the short scripted lift intact.
            const FCollisionQueryParams Params(SCENE_QUERY_STAT(WLGCarryHeight),false,Pawn);
            const int32 Steps=FMath::Clamp(FMath::CeilToInt(Distance/280.),2,160);
            for (int32 I=1; I<Steps; ++I)
            {
                const FVector At=FMath::Lerp(From,Seat,double(I)/Steps);
                FHitResult Hit;
                if (Pawn->GetWorld()->LineTraceSingleByChannel(Hit,At+FVector(0.,0.,5000.),At,
                        ECC_Visibility,Params))
                    Height=FMath::Max(Height,Hit.ImpactPoint.Z-At.Z+Pawn->GetSimpleCollisionHalfHeight()+155.);
            }
            // Only trunks block movement. Climb clear of their crowns
            // before crossing the forest, and descend over the runners.
            Height+=1340.;
            Duration=FMath::Clamp(2.6+Distance/2110.,5.6,14.);
        }
    }

    bool Tick(float Dt)
    {
        APawn* Pawn = Walker.Get();
        if (!Pawn || !Holding()) return false;
        Clock += FMath::Min(.1,double(Dt));
        // Let the carriers reach the shoulders before the feet leave the snow.
        const double U = FMath::Clamp((Clock-.52)/Duration,0.,1.);
        const double Along = OverTrees ? FMath::SmoothStep(.18,.82,U) : FMath::SmoothStep(.07,.93,U);
        FVector P = FMath::Lerp(From,Seat,Along);
        P.Z += (Height+6.*FMath::Sin(Clock*5.))*
            FMath::SmoothStep(0.,.26,U)*(1.-FMath::SmoothStep(OverTrees ? .74 : .71,1.,U));
        Pawn->SetActorLocation(P,false);
        return U>=1.;
    }

    void Release(bool Disembark = false)
    {
        if (auto* PC = Controller.Get()) PC->SetIgnoreMoveInput(false);
        if (auto* Pawn = Walker.Get(); Pawn && Pawn->GetWorld() && !Pawn->GetWorld()->bIsTearingDown)
        {
            // Step off beside the runners before chassis collision resumes.
            if (Disembark && FVector::DistSquared(Pawn->GetActorLocation(),Seat)<30.*30.)
            {
                const FVector Side = Seat - StepAside*163.;
                FHitResult Hit;
                if (Pawn->GetWorld()->LineTraceSingleByChannel(Hit,Side,Side-FVector(0.,0.,410.),
                        ECC_Visibility,FCollisionQueryParams(SCENE_QUERY_STAT(WLGStepOff),false,Pawn))
                    && Hit.ImpactNormal.Z>.71)
                    Pawn->SetActorLocation(Hit.ImpactPoint+FVector(0.,0.,Pawn->GetSimpleCollisionHalfHeight()+3.),false);
            }
            if (auto* C = Cast<ACharacter>(Pawn))
            {
                auto* Move = C->GetCharacterMovement();
                if (Move->MovementMode==MOVE_None)
                    Move->SetMovementMode(PriorMode,PriorCustom);
            }
        }
        Controller.Reset();
        Walker.Reset();
    }
};

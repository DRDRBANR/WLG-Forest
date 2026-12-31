#pragma once

#include "Camera/CameraComponent.h"
#include "CollisionShape.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"

// L_Story, centimetres. Data/Boreal/Layout_Story.json and the displaced
// shoreline in Tools/boreal.py use the same local metres as IceSurface.
struct FWLGLake
{
    static constexpr double Water=1900., SafeStrip=460.;

    static double Shore(const FVector& P)
    {
        const double X=(P.X+4800.)/80.+2.,Y=(P.Y-1400.)/78.-4.;
        const double U=(X-2.)/48.,V=(Y+4.)/34.;
        return FMath::Sqrt(U*U+V*V)+.052*FMath::Sin(.116*X+.092*Y)+.034*FMath::Cos(.108*X-.143*Y);
    }

    static bool Pier(const FVector& P)
    {
        // build_props.py puts the deck 94 cm lakeward from the ranger.
        // Leave the ladder, rails, stool and camp on its east side clear.
        return P.X>=-5020. && P.X<=-4420. && P.Y>=3770. && P.Y<=4550.;
    }

    static bool OnIce(const FVector& Feet)
    {
        // The cooked floor can be the ice sheet or the flat Land_Story bed
        // at 1879 cm. Allow for the walking capsule's small floor clearance.
        return Feet.Z>=Water-24. && Feet.Z<=Water+9. && FMath::Abs(Feet.X+4800.)<4200. &&
            FMath::Abs(Feet.Y-1400.)<2900. && !Pier(Feet) && Shore(Feet)<1.;
    }

    // Reconstruct the actual 384 rim vertices once, without searching through
    // level actors. A radial projection alone misses the closest bank in bays.
    static const TArray<FVector>& Rim()
    {
        static const TArray<FVector> Ring=[]
        {
            constexpr int N=384;
            TArray<FVector> Points;
            Points.Reserve(N);
            const FVector Centre(-4800.,1400.,Water);
            for (int I=0;I<N;++I)
            {
                const double A=I*(2.*UE_DOUBLE_PI/N);
                const FVector Ray(3840.*FMath::Cos(A),2652.*FMath::Sin(A),0.);
                double Lo=.90,Hi=1.10;
                for (int J=0;J<16;++J)
                {
                    const double T=(Lo+Hi)*.5;
                    if (Shore(Centre+Ray*T)<1.) Lo=T; else Hi=T;
                }
                Points.Add(Centre+Ray*((Lo+Hi)*.5));
            }
            return Points;
        }();
        return Ring;
    }

    static bool Deep(const FVector& Feet)
    {
        if (!OnIce(Feet)) return false;
        // The small extra margin covers the spacing between rim samples.
        for (const FVector& Edge:Rim())
            if (FVector::DistSquared2D(Feet,Edge)<FMath::Square(SafeStrip+3.)) return false;
        return true;
    }

    static bool SnowBank(const FHitResult& Hit)
    {
        const auto* Surface=Hit.GetComponent();
        if (!Surface || Surface->GetCollisionResponseToChannel(ECC_Pawn)!=ECR_Block) return false;
        if (Surface->ComponentHasTag(TEXT("WLG_SnowGround"))) return true;
        // A cooked mesh asset has a stable name even without the component tag.
        const auto* Floor=Cast<UStaticMeshComponent>(Surface);
        const UStaticMesh* Mesh=Floor ? Floor->GetStaticMesh() : nullptr;
        return Mesh && Mesh->GetFName()==TEXT("Land_Story");
    }

    static bool Landing(ACharacter* Player,const FVector& Hole,FVector& Result)
    {
        UWorld* World=Player->GetWorld();
        const auto* Capsule=Player->GetCapsuleComponent();
        if (!World || !Capsule) return false;
        const FVector Origin=Player->GetActorLocation();
        const FCollisionQueryParams Params(SCENE_QUERY_STAT(WLGIceBank),false,Player);
        const float Half=Capsule->GetScaledCapsuleHalfHeight();
        const float Radius=Capsule->GetScaledCapsuleRadius();
        const auto Hull=FCollisionShape::MakeCapsule(Radius+3.f,Half);
        const FCollisionQueryParams Ground(SCENE_QUERY_STAT(WLGIceFloor),true,Player);
        const auto& Ring=Rim();
        const int N=Ring.Num();
        TArray<FVector> Candidates;
        Candidates.Reserve(N*2);
        for (int I=0;I<N;++I)
        {
            const FVector Tangent=Ring[(I+1)%N]-Ring[(I+N-1)%N];
            const FVector Out=FVector(Tangent.Y,-Tangent.X,0.).GetSafeNormal2D();
            // The first row clears the snow lip. The second gives us a dry
            // alternative behind reeds, fallen trees and shoreline boulders.
            for (double Inland:{155.,280.})
            {
                const FVector Point=Ring[I]+Out*Inland;
                if (!Pier(Point) && Shore(Point)>1.01) Candidates.Add(Point);
            }
        }
        Candidates.Sort([&](const FVector& A,const FVector& B)
        {
            return FVector::DistSquared2D(Hole,A)<FVector::DistSquared2D(Hole,B);
        });
        const FVector Up=FVector::UpVector;
        // These are the same three legs travelled by the capsule in Tick.
        // A sweep down from flight height rejects trees and sloping obstructions
        // above the landing too. Only query physics when a break is imminent.
        const double Cruise=FMath::Max(Origin.Z,Water+Half+240.);
        const FVector High(Origin.X,Origin.Y,Cruise);
        // Lift with the actual capsule. Padding a grounded pawn can make a
        // single initial contact veto every route, even when moving away.
        if (High.Z>Origin.Z+.1 && World->SweepTestByChannel(Origin,High,
                FQuat::Identity,ECC_Pawn,FCollisionShape::MakeCapsule(Radius,Half),Params)) return false;
        const int Limit=FMath::Min(Candidates.Num(),192);
        for (int I=0;I<Limit;++I)
        {
            const FVector& P=Candidates[I];
            const FVector Over(P.X,P.Y,Cruise);
            FHitResult Hit;
            const bool Swept=World->SweepSingleByChannel(Hit,Over,P+Up*(Half-80.),
                FQuat::Identity,ECC_Pawn,Hull,Params);
            // Recover a missing floor hit on complex collision. Never trace
            // through a blocker or use a visibility hit as clearance.
            if (!Swept && !World->LineTraceSingleByChannel(Hit,Over,P-Up*80.,ECC_Visibility,Ground)) continue;
            if (Hit.bStartPenetrating || !SnowBank(Hit) || Hit.ImpactNormal.Z<.83 ||
                Hit.ImpactPoint.Z<Water+2. || Pier(Hit.ImpactPoint) || Shore(Hit.ImpactPoint)<=1. ||
                World->SweepTestByChannel(High,Over,FQuat::Identity,ECC_Pawn,Hull,Params)) continue;
            // For a line hit, lift the lower hemisphere clear of the slope.
            const FVector Seat=Swept ? Hit.Location+Up*3. :
                Hit.ImpactPoint+Up*(Half+3.+(Radius+3.)*(1./Hit.ImpactNormal.Z-1.));
            if (Seat.Z>=Cruise || (!Swept && World->SweepTestByChannel(Over,Seat,
                    FQuat::Identity,ECC_Pawn,Hull,Params))) continue;
            if (World->OverlapBlockingTestByChannel(Seat,FQuat::Identity,ECC_Pawn,Hull,Params)) continue;
            Result=Seat;
            return true;
        }
        return false;
    }
};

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
    bool Ice=false;
    FVector Hole=FVector::ZeroVector,NeutralEye=FVector::ZeroVector;
    TWeakObjectPtr<UCameraComponent> Eye;
    double LiftAt=0.,RetryAfter=0.;
    int Retries=0;

    void RestoreEye()
    {
        if (auto* C=Eye.Get()) C->SetRelativeLocation(NeutralEye);
        Eye.Reset();
    }

    void IcePath(ACharacter* Player,const FVector& Target,double Start)
    {
        From=Player->GetActorLocation();
        Seat=Target;
        LiftAt=Start;
        Height=FMath::Max(From.Z,FWLGLake::Water+Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()+240.);
        Duration=FMath::Clamp(2.15+FVector::Dist2D(From,Seat)/970.,2.85,5.75);
    }

    bool FlyIce(APawn* Pawn)
    {
        const double U=FMath::Clamp((Clock-LiftAt)/Duration,0.,1.);
        FVector P=FMath::Lerp(From,Seat,FMath::SmoothStep(.21,.76,U));
        P.Z=FMath::Lerp(From.Z,Height,FMath::SmoothStep(0.,.21,U));
        P.Z=FMath::Lerp(P.Z,Seat.Z,FMath::SmoothStep(.76,1.,U));
        FHitResult Block;
        Pawn->SetActorLocation(P,true,&Block);
        if (Block.bBlockingHit && FVector::DistSquared(P,Pawn->GetActorLocation())>1.)
        {
            // A new blocker during flight must not put the pawn inside it.
            // Replan once, retaining the original opening and voice clock.
            FVector Alternate;
            auto* Player=Cast<ACharacter>(Pawn);
            if (Retries++<1 && Player && FWLGLake::Landing(Player,Hole,Alternate))
            {
                IcePath(Player,Alternate,Clock);
                return false;
            }
            // Leave movement at the last swept position and let gravity
            // settle the pawn normally if both paths were blocked.
            PriorMode=MOVE_Falling;
            PriorCustom=0;
            return true;
        }
        return U>=1.;
    }

    void Lock(APlayerController* PC,APawn* Pawn)
    {
        Clock=0.;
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
    }

public:
    bool Holding() const { return Controller.IsValid(); }

    bool BeginIce(APlayerController* PC,APawn* Pawn)
    {
        auto* Player=Cast<ACharacter>(Pawn);
        if (!Player || !PC || Holding() || !Player->GetCharacterMovement() ||
            !Player->GetCharacterMovement()->IsMovingOnGround() ||
            !Player->GetCapsuleComponent()) return false;
        // Match FWLGGait's start of running, including acceleration and turns.
        // Ordinary walking tops out at 155 cm/s.
        if (Player->GetCharacterMovement()->Velocity.SizeSquared2D()<=178.*178.) return false;
        const FVector Feet=Player->GetActorLocation()-
            FVector::UpVector*Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
        FVector Target;
        auto* World=Player->GetWorld();
        if (!World || World->GetTimeSeconds()<RetryAfter || !FWLGLake::Deep(Feet)) return false;
        if (!FWLGLake::Landing(Player,Feet,Target))
        {
            RetryAfter=World->GetTimeSeconds()+.65;
            return false;
        }
        Lock(PC,Pawn);
        Ice=true;
        OverTrees=false;
        Hole={Feet.X,Feet.Y,FWLGLake::Water};
        Retries=0;
        IcePath(Player,Target,.52);
        return true;
    }

    bool InIce() const { return Ice && Holding(); }
    bool ReachedBank() const { return PriorMode!=MOVE_Falling && Clock>=LiftAt+Duration; }
    FVector IcePoint() const { return Hole; }
    double IceAge() const { return InIce() ? Clock : 0.; }

    // WalkView restores the neutral eye while input is locked. Dip the eye
    // only: the blocking capsule never sinks through the intact collision.
    void DipEye()
    {
        if (!InIce()) return;
        const double Dip=FMath::SmoothStep(.035,.36,Clock)*(1.-FMath::SmoothStep(.52,.98,Clock));
        if (Dip<=0.) { RestoreEye(); return; }
        if (!Eye.IsValid() && Walker.IsValid())
        {
            Eye=Walker->FindComponentByClass<UCameraComponent>();
            if (Eye.IsValid()) NeutralEye=Eye->GetRelativeLocation();
        }
        if (auto* C=Eye.Get())
        {
            const double Room=FMath::Clamp(C->GetComponentLocation().Z-FWLGLake::Water-26.,0.,136.);
            C->SetRelativeLocation(NeutralEye-FVector::UpVector*(Room*Dip));
        }
    }

    void Begin(APlayerController* PC, APawn* Pawn, const FTransform& Sled, bool AcrossForest=false)
    {
        if (Holding()) return;
        Lock(PC,Pawn);
        // FT95 FX_Rider. The pawn's origin is the centre of its capsule.
        Seat = Sled.TransformPosition(FVector(-4.5,0.,53.7));
        StepAside = Sled.GetUnitAxis(EAxis::Y).GetSafeNormal2D();
        Seat.Z += Pawn->GetSimpleCollisionHalfHeight();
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
        if (Ice) return FlyIce(Pawn);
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
        RestoreEye();
        if (auto* PC = Controller.Get()) PC->SetIgnoreMoveInput(false);
        if (auto* Pawn = Walker.Get(); Pawn && Pawn->GetWorld() && !Pawn->GetWorld()->bIsTearingDown)
        {
            // Step off beside the runners before chassis collision resumes.
            if (!Ice && Disembark && FVector::DistSquared(Pawn->GetActorLocation(),Seat)<30.*30.)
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
        Ice=false;
        RetryAfter=0.;
    }
};

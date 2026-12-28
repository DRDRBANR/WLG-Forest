#pragma once
#include "WLGSledRun.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/SplineComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"

// A live LS_Sleds shot. The seat, harness, rider and camera use the same
// transform on the very frame on which the view target changes.
class FWLGSledScene
{
    TWeakObjectPtr<APlayerController> Controller;
    TWeakObjectPtr<APawn> Walker;
    TWeakObjectPtr<ACameraActor> Camera;
    TWeakObjectPtr<USplineComponent> Road;
    EMovementMode PriorMode = MOVE_Walking;
    uint8 PriorCustom = 0;
    FVector From = FVector::ZeroVector, Verge = FVector::ZeroVector;
    FVector Bend = FVector::ZeroVector, Tangent = FVector::ZeroVector;
    FTransform Porch = FTransform::Identity;
    bool ToPorch = false, Stopped = false;
    double Tread = 0.;
    static constexpr double TurnLength = 1000.;
    FTransform Dock = FTransform::Identity;
    double Length = 0., Start = 0., ApproachYaw = 0.;
    int32 Shot = -1;

    FVector Point(double S) const
    {
        FVector P=Road->GetLocationAtDistanceAlongSpline(float(Start+S),ESplineCoordinateSpace::World);
        if (ToPorch && S>Length-TurnLength)
        {
            // Pull in parallel to the porch. Keep the snow profile down the
            // last slope and use the exact landing tangent for both runners.
            const FVector End=Porch.GetLocation()-FVector(0.,0.,2.);
            const FVector Forward=Porch.GetUnitAxis(EAxis::X);
            if (S>=Length) return End+Forward*(S-Length);
            const double U=1.-(Length-S)/TurnLength;
            const double Z=FMath::Lerp(P.Z,End.Z,FMath::SmoothStep(.70,.97,U));
            P=FMath::CubicInterp(Bend,Tangent*TurnLength,End,Forward*TurnLength,U);
            P.Z=Z;
        }
        return P+Verge*(1.-FMath::SmoothStep(0.,900.,S));
    }

    void LocateTread(APawn* Pawn)
    {
        const FVector Step=Frame.TransformPositionNoScale(FVector(20.-4.5*Frame.GetScale3D().X,120.,0.));
        const FVector Up(0.,0.,120.);
        FHitResult Hit;
        const bool Found=Pawn->GetWorld()->LineTraceSingleByChannel(Hit,Step+Up,Step-Up,
            ECC_Visibility,FCollisionQueryParams(SCENE_QUERY_STAT(WLGDownhill),false,Pawn)) &&
            Hit.ImpactNormal.Z>.7;
        Tread=Found ? Hit.ImpactPoint.Z : Step.Z+(ToPorch ? 6. : -2.);
        Stopped=true;
        UE_LOG(LogTemp,Display,TEXT("WLG_DESCENT stop porch=%d sled=%s step=%s z=%.2f"),
               int32(ToPorch),*Frame.GetLocation().ToString(),*Step.ToString(),Tread);
    }

    void Lens(APlayerController* PC, const FVector& Birds)
    {
        const double T=Run.Time, V=Run.Speed();
        const FVector P=Frame.GetLocation();
        const FRotator Yaw(0.,Frame.Rotator().Yaw,0.);
        const FVector Ahead=Yaw.Vector(), Right=FRotationMatrix(Yaw).GetUnitAxis(EAxis::Y);
        const FVector Up=FVector::UpVector;
        FVector Eye, Aim;
        double Fov, Roll=0.;
        int32 Angle;
        if (T<1.78)
        {
            // Broadside. Leave room both for the runner entering frame and
            // the pullers who take up the slack on impact.
            Angle=0;
            const double Mix=FMath::SmoothStep(0.,1.78,T);
            Aim=P+Ahead*(-95.+163.*Mix)+Up*(115.-19.*Mix);
            Eye=Aim+Right*(525.-112.*Mix)+Ahead*(145.-210.*Mix)+Up*(41.-78.*Mix);
            Fov=69.+6.*Mix;
            Roll=-1.85*Run.Settle();
        }
        else if (Run.Air>=0. && Run.Air<1.94)
        {
            // Hold on the three birds, including the space above their bills.
            Angle=2;
            const double U=Run.Air;
            Eye=Birds+FVector(445.-37.*U,261.+40.*U,93.+12.*U);
            Aim=Birds+Up*(47.+13.*FMath::SmoothStep(.1,.8,U));
            Fov=66.;
        }
        else if (Run.Air<0. && T<3.68)
        {
            // The camera overtakes the runners, looking back past Denis
            // towards the flashes. A little roll follows the turn off the bank.
            Angle=1;
            const double U=FMath::SmoothStep(1.78,3.8,T);
            Eye=P+Ahead*(112.+205.*U)+Right*(398.-159.*U)+Up*(120.+49.*U);
            Aim=P-Ahead*(91.+123.*U)+Up*(76.+68.*U);
            Fov=75.+11.*V;
            Roll=3.1*FMath::Sin(U*UE_DOUBLE_PI)+.34*V*FMath::Sin(19.*T);
        }
        else if (Run.Air<0. && T<5.65)
        {
            Angle=4;
            const double U=FMath::SmoothStep(3.68,5.25,T);
            Eye=P-Ahead*(128.+125.*U)+Right*385.+Up*(161.+68.*U);
            Aim=P+Ahead*74.+Up*71.;
            Fov=82.;
            Roll=-3.6;
        }
        else
        {
            Angle=3;
            Eye=P-Ahead*(373.+108.*V)+Right*(175.+45.*V)+Up*(213.+154.*V);
            Aim=P+Ahead*158.+Up*71.;
            Fov=68.+15.*V;
            // Carry the chase shot around the back of the sled. As Denis
            // stands, move in over his right shoulder, clear of the doorway.
            const double Pan=FMath::SmoothStep(FWLGSledRun::Stop-1.85,FWLGSledRun::Stop+.74,T);
            Eye=FMath::Lerp(Eye,P-Ahead*179.-Right*114.+Up*172.,Pan);
            Aim=FMath::Lerp(Aim,P+Ahead*9.+Right*108.+Up*115.,Pan);
            const double Turn=FMath::SmoothStep(FWLGSledRun::Stop+.27,FWLGSledRun::Stop+1.49,T);
            Eye+=Ahead*(109.*Turn)+Right*(158.*Turn)+Up*(12.*Run.Stand());
            Aim+=Right*(235.*Turn)+Up*(28.*Run.Stand());
        }
        ACameraActor* C=Camera.Get();
        FRotator View=(Aim-Eye).Rotation();
        View.Roll=Roll;
        if (const double Weight=Run.FirstPerson(); Weight>0.)
        {
            // Follow the real walking camera, including its FOV and eye offset.
            // The final few frames already have the exact gameplay view.
            FMinimalViewInfo Walk;
            Walker->CalcCamera(0.f,Walk);
            Eye=FMath::Lerp(Eye,Walk.Location,Weight);
            // Round the shoulder before closing the distance to the eyes.
            // The head leaves the left edge while the model is still visible.
            Eye+=(Right*19.-Ahead*29.)*(4.*Weight*(1.-Weight));
            View=FQuat::Slerp(View.Quaternion(),Walk.Rotation.Quaternion(),Weight).Rotator();
            Fov=FMath::Lerp(Fov,double(Walk.FOV),Weight);
        }
        C->SetActorLocationAndRotation(Eye,View);
        C->GetCameraComponent()->SetFieldOfView(float(Fov));
        if (Shot<0) PC->SetViewTarget(C);
        if (APlayerCameraManager* Manager=PC->PlayerCameraManager.Get())
        {
            if (Angle!=Shot) Manager->SetGameCameraCutThisFrame();
            Manager->UpdateCamera(0.f);
        }
        if (Angle!=Shot)
            UE_LOG(LogTemp,Display,TEXT("WLG_DESCENT shot=%d t=%.2f at=%s"),Angle,T,*P.ToString());
        Shot=Angle;
    }

public:
    FWLGSledRun Run;
    FTransform Frame = FTransform::Identity;
    double Travel = 0.;
    bool Active() const { return Controller.IsValid(); }
    bool ParkedAtPorch() const { return ToPorch && Stopped; }

    bool Begin(APlayerController* PC, APawn* Pawn, USplineComponent* Track,
               const FTransform& Berth, const FVector& Ridge, const FTransform* CabinStop, bool Assisted)
    {
        if (!Track || Active()) return false;
        auto Project=[Track](const FVector& P) {
            return Track->GetDistanceAlongSplineAtSplineInputKey(Track->FindInputKeyClosestToWorldLocation(P));
        };
        Start=Project(Berth.GetLocation());
        // Legacy levels without a cabin still stop short of the ridge cue.
        ToPorch=CabinStop!=nullptr;
        Length=(ToPorch ? Project(CabinStop->GetLocation()) : Project(Ridge)-1060.)-Start;
        if (Length<2200.) return false;
        if (ToPorch)
        {
            Porch=*CabinStop;
            const float Entry=float(Start+Length-TurnLength);
            Bend=Track->GetLocationAtDistanceAlongSpline(Entry,ESplineCoordinateSpace::World);
            Tangent=Track->GetDirectionAtDistanceAlongSpline(Entry,ESplineCoordinateSpace::World);
        }
        FActorSpawnParameters Params;
        Params.ObjectFlags |= RF_Transient;
        ACameraActor* C=Pawn->GetWorld()->SpawnActor<ACameraActor>(Params);
        if (!C) return false;
        C->GetCameraComponent()->bConstrainAspectRatio=false;
        Camera=C;
        Controller=PC;
        Walker=Pawn;
        Road=Track;
        Dock=Frame=Berth;
        Travel=Start;
        Verge=Dock.GetLocation()-Point(0.);
        From=Pawn->GetActorLocation();
        ApproachYaw=(Dock.GetLocation()-From).Rotation().Yaw;
        Run.Assisted=Assisted;
        PC->SetIgnoreMoveInput(true);
        PC->SetIgnoreLookInput(true);
        Pawn->ConsumeMovementInputVector();
        if (auto* Character=Cast<ACharacter>(Pawn))
        {
            auto* Move=Character->GetCharacterMovement();
            PriorMode=Move->MovementMode;
            PriorCustom=Move->CustomMovementMode;
            Move->StopMovementImmediately();
            Move->DisableMovement();
        }
        UE_LOG(LogTemp,Display,TEXT("WLG_DESCENT start length=%.1f assisted=%d"),Length,int32(Assisted));
        return true;
    }

    bool Step(double Dt, double Gap, const FVector& Birds)
    {
        APawn* Pawn=Walker.Get();
        auto* PC=Controller.Get();
        if (!Pawn || !PC || !Road.IsValid() || !Camera.IsValid()) return true;
        Run.Advance(Dt,Gap);
        const double S=Run.Progress()*Length;
        Travel=Start+S;
        FVector P=Point(S);
        FRotator R=(Point(S+62.)-Point(S-62.)).Rotation();
        const double Align=FMath::SmoothStep(0.,180.,S);
        P.Z+=2.*Align;
        R.Yaw=Dock.Rotator().Yaw+FMath::FindDeltaAngleDegrees(Dock.Rotator().Yaw,R.Yaw)*Align;
        R.Pitch*=Align;
        if (ToPorch)
        {
            const double AlignStop=FMath::SmoothStep(Length-145.,Length,S);
            R.Yaw+=FMath::FindDeltaAngleDegrees(R.Yaw,Porch.Rotator().Yaw)*AlignStop;
            R.Pitch*=1.-AlignStop;
        }
        Run.Slope=R.Pitch;
        R.Roll=Run.Speed()*1.7*FMath::Sin(S*.005);
        Frame=FTransform(R,P,Dock.GetScale3D());
        if (!Stopped && Run.Time>=FWLGSledRun::Stop) LocateTread(Pawn);

        const double U=Run.Leap();
        const double Reach=Run.Assisted ? 1. : FWLGSledRun::Unit(Run.Time/FWLGSledRun::Landing);
        const FVector Hip=Frame.TransformPosition(FVector(-4.5,0.,53.7))+FVector(0.,0.,12.);
        // Horizontal momentum is almost constant until the boots make contact.
        const double Ease=FMath::Max(0.,Reach-.88);
        FVector Pos=FMath::Lerp(From,Hip,(Reach-Ease*Ease/.24)/.94);
        Pos.Z=FMath::Lerp(From.Z,Hip.Z,U)+Run.Height();
        const double Face=Run.Assisted ? 1. : FMath::SmoothStep(.06,.89,U);
        double Yaw=ApproachYaw+FMath::FindDeltaAngleDegrees(ApproachYaw,R.Yaw)*Face;
        if (Stopped)
        {
            // Stand on the footboards, step off sideways, then transfer weight
            // to the tread. The capsule follows the entire motion continuously.
            Pos+=Frame.TransformVectorNoScale(FVector(20.,120.,0.))*Run.SideStep();
            const double H=Pawn->GetSimpleCollisionHalfHeight()+2.15;
            Pos.Z=FMath::Lerp(Hip.Z,P.Z+42.+H,Run.Stand());
            Pos.Z=FMath::Lerp(Pos.Z,Tread+H,Run.StepDown());
            Yaw+=90.*Run.Turn();
        }
        PC->SetControlRotation(FRotator(-6.*Run.Turn(),Yaw,0.));
        Pawn->SetActorLocationAndRotation(Pos,FRotator(0.,Yaw,0.),false);
        Lens(PC,Birds);
        return Run.Time>=FWLGSledRun::End;
    }

    void End(bool Land)
    {
        if (auto* Pawn=Walker.Get(); Pawn && Pawn->GetWorld() && !Pawn->GetWorld()->bIsTearingDown)
        {
            if (auto* Character=Cast<ACharacter>(Pawn))
            {
                auto* Move=Character->GetCharacterMovement();
                if (Move->MovementMode==MOVE_None) Move->SetMovementMode(PriorMode,PriorCustom);
            }
        }
        if (auto* PC=Controller.Get())
        {
            PC->SetIgnoreMoveInput(false);
            PC->SetIgnoreLookInput(false);
            if (PC->GetPawn() && PC->GetViewTarget()==Camera.Get() && !PC->GetWorld()->bIsTearingDown)
            {
                PC->SetViewTarget(PC->GetPawn());
                if (PC->PlayerCameraManager)
                {
                    if (!Land) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
                    PC->PlayerCameraManager->UpdateCamera(0.f);
                }
            }
        }
        if (auto* C=Camera.Get(); C && C->GetWorld() && !C->GetWorld()->bIsTearingDown) C->Destroy();
        *this=FWLGSledScene{};
    }
};

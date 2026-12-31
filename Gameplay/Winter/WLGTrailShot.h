#pragma once
#include "WLGForestStops.h"
#include "WLGRecordings.h"
#include "WLGSledRun.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"

// Short in-world inserts. The only moving seat is the existing tow rig.
class FWLGTrailShot
{
public:
    enum class EKind { None, Dryer, Mill, Seat };
    FWLGSledRun Pose;
    bool Offered=false, Tried=false;
    bool Active() const { return Kind!=EKind::None; }
    bool Seated() const { return Kind==EKind::Seat; }
    bool Line() const { return Seated() && (Saying==1 || Saying==2); }
    double Effort() const
    {
        if (!Seated()) return 0.;
        auto Pull=[&](double Start)
        {
            const double T=Age-Start;
            return FMath::SmoothStep(0.,.46,T)*(1.-FMath::SmoothStep(.52,.88,T));
        };
        return Pull(1.19)+Pull(2.24);
    }
    const FTransform& Cart() const { return Anchor; }

    bool Begin(APlayerController* PC,APawn* Pawn,EKind Mode,const FTransform& Frame)
    {
        if (Active() || PC->GetViewTarget()!=Pawn) return false;
        if (Mode==EKind::Seat)
        {
            FActorSpawnParameters Params;
            Params.ObjectFlags|=RF_Transient;
            Camera=Pawn->GetWorld()->SpawnActor<ACameraActor>(Params);
            if (!Camera.IsValid()) return false;
        }
        else
        {
            // Stay in the player's eyes for both reveals.
            LensComponent=Pawn->FindComponentByClass<UCameraComponent>();
            if (LensComponent.IsValid()) BaseLens=LastLens=LensComponent->FieldOfView;
        }
        Controller=PC;
        Walker=Pawn;
        Kind=Mode;
        Offered=false;
        Tried|=Seated();
        Anchor=Frame;
        Age=0.;
        Saying=0; SaidAt=0.; Exit=9.95;
        DryerCaption=true;
        Pose={};
        Foot=Pawn->GetActorTransform();
        Look=PC->GetControlRotation();
        PC->SetIgnoreLookInput(true);
        PC->SetIgnoreMoveInput(true);
        Pawn->ConsumeMovementInputVector();
        if (auto* C=Cast<ACharacter>(Pawn))
        {
            auto* M=C->GetCharacterMovement();
            Prior=M->MovementMode;
            Custom=M->CustomMovementMode;
            M->StopMovementImmediately();
            M->DisableMovement();
        }
        if (Camera.IsValid())
        {
            Camera->GetCameraComponent()->bConstrainAspectRatio=false;
            FrameView(PC,Pawn);
            PC->SetViewTarget(Camera.Get());
            if (PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
        }
        UE_LOG(LogTemp,Display,TEXT("WLG_TRAIL start kind=%d anchor=%s"),int32(Kind),*Frame.GetLocation().ToString());
        return true;
    }

    void Tick(APlayerController* PC,APawn* Pawn,float Dt,bool Skip)
    {
        if (!Active()) return;
        if (Controller.Get()!=PC || Pawn!=Walker.Get() ||
            (!Seated() ? PC->GetViewTarget()!=Pawn : !Camera.IsValid() || PC->GetViewTarget()!=Camera.Get()))
        { End(); return; }
        const double Was=Age;
        Age+=FMath::Min(.1,double(Dt));
        if (Seated())
        {
            if ((!Saying && Age>=Speech) ||
                (Line() && (Skip || Age-SaidAt>=(Saying==1 ? 3.05 : 3.67))))
            {
                ++Saying;
                SaidAt=Age;
                Chatter.Reset();
                if (Line())
                {
                    const TCHAR* Key=Saying==1 ? TEXT("VO_12d") : TEXT("VO_12e");
                    if (!WLGRecordings::Play(Pawn->GetWorld(),Key,WLGSoundMix::Voice))
                        Chatter.Murmur(Pawn->GetWorld(),Saying==1 ? 2.65f : 3.18f,Saying);
                }
                else
                {
                    // Finish the return move even if both phrases were dismissed.
                    LeaveFrom=FMath::SmoothStep(3.12,4.32,Age);
                    Exit=Age+.42;
                }
            }
            Chatter.Tick(Dt);
            if ((Was<1.17 && Age>=1.17) || (Was<2.22 && Age>=2.22)) Chatter.Chime(Pawn->GetWorld());
        }
        if (Kind==EKind::Dryer && Skip) DryerCaption=false;
        if (Age>=(Seated() ? Exit+1.12 : Kind==EKind::Mill ? 3.35 : 2.65))
        { End(); return; }
        FrameView(PC,Pawn);
    }

    void End()
    {
        if (!Active()) return;
        Chatter.Reset();
        auto* Pawn=Walker.Get();
        if (Pawn && Pawn->GetWorld() && !Pawn->GetWorld()->bIsTearingDown)
        {
            if (Seated()) Pawn->SetActorTransform(Foot,false,nullptr,ETeleportType::TeleportPhysics);
            if (auto* C=Cast<ACharacter>(Pawn))
                if (auto* M=C->GetCharacterMovement(); M->MovementMode==MOVE_None)
                    M->SetMovementMode(Prior,Custom);
        }
        if (auto* PC=Controller.Get())
        {
            PC->SetIgnoreLookInput(false);
            PC->SetIgnoreMoveInput(false);
            if (!Seated() && PC->GetPawn()==Pawn)
            {
                PC->SetControlRotation(Look);
                if (LensComponent.IsValid() && FMath::IsNearlyEqual(LensComponent->FieldOfView,LastLens))
                    LensComponent->SetFieldOfView(BaseLens);
            }
            else if (Camera.IsValid() && PC->GetPawn() && PC->GetViewTarget()==Camera.Get() && !PC->GetWorld()->bIsTearingDown)
            {
                if (PC->GetPawn()==Pawn) PC->SetControlRotation(Look);
                PC->SetViewTarget(PC->GetPawn());
                if (PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
            }
        }
        if (auto* C=Camera.Get(); C && C->GetWorld() && !C->GetWorld()->bIsTearingDown) C->Destroy();
        UE_LOG(LogTemp,Display,TEXT("WLG_TRAIL end kind=%d age=%.2f"),int32(Kind),Age);
        Kind=EKind::None;
        LensComponent.Reset(); Camera.Reset(); Controller.Reset(); Walker.Reset();
    }

    void Draw(UCanvas* C) const
    {
        const double W=C->SizeX,H=C->SizeY;
        if (Line())
        {
            WLGStream::Text(C,Saying==1 ? TEXT("Денис, ты тяжёлый, а мы малютки!") :
                            TEXT("Ты иди пешком, а сани мы для брёвен побережём!"),
                            {W*.5,H*.877},H*.036,W*.83,WLGStream::Snow,true,true);
        }
        else if (Kind==EKind::Dryer && DryerCaption)
            WLGStream::Text(C,TEXT("Ах, вот где она!"),{W*.5,H*.877},H*.036,W*.85,WLGStream::Snow,true,true);
        else if (Offered)
            WLGStream::Text(C,TEXT("[ E ]   Сесть в сани"),{W*.5,H*.812},H*.037,W*.42,WLGStream::Snow,true,true);
    }
private:
    static constexpr double Speech=3.23;
    double Exit=9.95, SaidAt=0., LeaveFrom=0.;
    int Saying=0;
    bool DryerCaption=true;
    TWeakObjectPtr<UCameraComponent> LensComponent;
    float BaseLens=85.f, LastLens=85.f;
    EKind Kind=EKind::None;
    double Age=0.;
    EMovementMode Prior=MOVE_Walking;
    uint8 Custom=0;
    FWLGFoley Chatter;
    TWeakObjectPtr<APlayerController> Controller;
    TWeakObjectPtr<APawn> Walker;
    TWeakObjectPtr<ACameraActor> Camera;
    FTransform Anchor=FTransform::Identity, Foot=FTransform::Identity;
    FRotator Look=FRotator::ZeroRotator;

    void FrameView(APlayerController* PC,APawn* Pawn)
    {
        FVector Eye,Aim;
        double Lens=55.;
        if (!Seated())
        {
            const bool Lock=Kind==EKind::Mill;
            const double T=Lock ? Age*(2.65/3.35) : Age;
            const double LookAt=FMath::SmoothStep(0.,.93,T)*(1.-FMath::SmoothStep(1.63,2.65,T));
            const FVector Target=Lock ? Anchor.TransformPosition(FVector(286.,-73.,110.)) : Anchor.GetLocation();
            const FRotator To=(Target-Pawn->GetPawnViewLocation()).Rotation();
            PC->SetControlRotation(Look+(To-Look).GetNormalized()*LookAt);
            if (LensComponent.IsValid())
            {
                // A settings change made while paused takes precedence.
                if (!FMath::IsNearlyEqual(LensComponent->FieldOfView,LastLens))
                    BaseLens=LensComponent->FieldOfView;
                const double Zoom=FMath::SmoothStep(.33,1.22,T)*(1.-FMath::SmoothStep(1.52,2.56,T));
                LastLens=float(BaseLens*(1.-(Lock ? .57 : .115)*Zoom));
                LensComponent->SetFieldOfView(LastLens);
            }
            return;
        }
        else
        {
            const double Board=FMath::SmoothStep(0.,1.,Age);
            const double Leave=FMath::SmoothStep(Exit,Exit+1.1,Age);
            const double Sit=Board*(1.-Leave);
            Pose.Time=Age<Exit ? FMath::Min(Age,1.16) : FWLGSledRun::Stop+1.5*(Age-Exit);
            Pose.Slope=Anchor.Rotator().Pitch;
            const double Tug=Effort();
            FVector Hip=Anchor.TransformPosition(FVector(-4.5,0.,53.7))+FVector(0.,0.,12.-2.*Tug);
            FVector Here=FMath::Lerp(Foot.GetLocation(),Hip,Sit);
            Here.Z+=Pose.Height()*(Age<Exit ? .56 : 0.)+21.*FMath::Sin(Leave*UE_PI);
            const double Yaw=Foot.Rotator().Yaw+Sit*FMath::FindDeltaAngleDegrees(Foot.Rotator().Yaw,Anchor.Rotator().Yaw);
            PC->SetControlRotation(FRotator(0.,Yaw,0.));
            Pawn->SetActorLocationAndRotation(Here,FRotator(0.,Yaw,0.),false);
            const double Reverse=Saying<3 ? FMath::SmoothStep(3.12,4.32,Age) :
                LeaveFrom*(1.-FMath::SmoothStep(SaidAt,Exit+.72,Age));
            Eye=Anchor.TransformPositionNoScale({134.+264.*Reverse,475.-190.*Reverse,169.+18.*Reverse});
            Aim=Anchor.TransformPositionNoScale({147.-53.*Reverse,0.,114.});
            Lens=62.-6.*Reverse;
        }
        Camera->SetActorLocationAndRotation(Eye,(Aim-Eye).Rotation());
        Camera->GetCameraComponent()->SetFieldOfView(float(Lens));
    }
};

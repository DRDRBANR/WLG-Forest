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
    bool Line() const { return Seated() && Age>=Speech && Age<Exit; }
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
        FActorSpawnParameters Params;
        Params.ObjectFlags|=RF_Transient;
        Camera=Pawn->GetWorld()->SpawnActor<ACameraActor>(Params);
        if (!Camera.IsValid()) return false;
        Controller=PC;
        Walker=Pawn;
        Kind=Mode;
        Offered=false;
        Tried|=Seated();
        Anchor=Frame;
        Age=0.;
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
        Camera->GetCameraComponent()->bConstrainAspectRatio=false;
        FrameView(PC,Pawn);
        PC->SetViewTarget(Camera.Get());
        if (PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
        UE_LOG(LogTemp,Display,TEXT("WLG_TRAIL start kind=%d anchor=%s"),int32(Kind),*Frame.GetLocation().ToString());
        return true;
    }

    void Tick(APlayerController* PC,APawn* Pawn,float Dt,bool Skip)
    {
        if (!Active()) return;
        if (Controller.Get()!=PC || Pawn!=Walker.Get() || !Camera.IsValid() || PC->GetViewTarget()!=Camera.Get())
        { End(); return; }
        const double Was=Age;
        Age+=FMath::Min(.1,double(Dt));
        if (Seated())
        {
            if (Was<Speech && Age>=Speech)
            {
                if (!WLGRecordings::Play(Pawn->GetWorld(),TEXT("VO_12c"),WLGSoundMix::Voice))
                    Chatter.Murmur(Pawn->GetWorld(),5.65f,3);
            }
            if (Skip && Was>=Speech) { Age=FMath::Max(Age,Exit); Chatter.Reset(); }
            Chatter.Tick(Dt);
            if ((Was<1.17 && Age>=1.17) || (Was<2.22 && Age>=2.22)) Chatter.Chime(Pawn->GetWorld());
        }
        if (Age>=(Seated() ? Exit+1.12 : Kind==EKind::Mill ? 3.35 : 2.45) || (Skip && !Seated()))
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
            if (PC->GetPawn() && PC->GetViewTarget()==Camera.Get() && !PC->GetWorld()->bIsTearingDown)
            {
                if (PC->GetPawn()==Pawn) PC->SetControlRotation(Look);
                PC->SetViewTarget(PC->GetPawn());
                if (PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
            }
        }
        if (auto* C=Camera.Get(); C && C->GetWorld() && !C->GetWorld()->bIsTearingDown) C->Destroy();
        UE_LOG(LogTemp,Display,TEXT("WLG_TRAIL end kind=%d age=%.2f"),int32(Kind),Age);
        Kind=EKind::None;
        Camera.Reset(); Controller.Reset(); Walker.Reset();
    }

    void Draw(UCanvas* C) const
    {
        const double W=C->SizeX,H=C->SizeY;
        if (Line())
        {
            WLGStream::Text(C,TEXT("Чатерсы   •   Денис, ты тяжёлый, а малютки —"),
                            {W*.5,H*.795},H*.036,W*.88,WLGStream::Mint,true,true);
            WLGStream::Text(C,TEXT("иди пешком, а сани для брёвен оставим."),
                            {W*.5,H*.843},H*.036,W*.88,WLGStream::Snow,true,true);
        }
        else if (Kind==EKind::Dryer)
            WLGStream::Text(C,TEXT("Ах, вот где она!"),{W*.5,H*.81},H*.036,W*.85,WLGStream::Snow,true,true);
        else if (Offered)
            WLGStream::Text(C,TEXT("[ E ]   Сесть в сани"),{W*.5,H*.79},H*.037,W*.84,WLGStream::Snow,true,true);
    }
private:
    static constexpr double Speech=3.23, Exit=9.28;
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
        if (Kind==EKind::Dryer)
        {
            // Film the folded prop from its open side, clear of the trunk.
            const double U=FMath::SmoothStep(0.,2.55,Age);
            Aim=FWLGForestStops::Rack();
            Eye=Aim+FRotator(0.,-145.,0.).RotateVector({237.-49.*U,76.-60.*U,56.-19.*U});
            Lens=55.-5.*U;
        }
        else if (Kind==EKind::Mill)
        {
            // Both shots are inside the actual gate, along the open aisle.
            const bool Detail=Age>=1.68;
            const double U=FMath::SmoothStep(0.,1.68,Detail ? Age-1.68 : Age);
            Eye=Anchor.TransformPosition(Detail ? FVector(410.-22.*U,-34.-17.*U,123.) :
                FVector(654.-60.*U,48.-66.*U,169.));
            Aim=Anchor.TransformPosition(Detail ? FVector(286.,-73.,110.) : FVector(266.,-24.,126.));
            Lens=Detail ? 39. : 65.;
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
            const double Reverse=FMath::SmoothStep(3.12,4.32,Age)*(1.-FMath::SmoothStep(8.35,9.36,Age));
            Eye=Anchor.TransformPositionNoScale({134.+264.*Reverse,475.-190.*Reverse,169.+18.*Reverse});
            Aim=Anchor.TransformPositionNoScale({147.-53.*Reverse,0.,114.});
            Lens=62.-6.*Reverse;
        }
        Camera->SetActorLocationAndRotation(Eye,(Aim-Eye).Rotation());
        Camera->GetCameraComponent()->SetFieldOfView(float(Lens));
    }
};

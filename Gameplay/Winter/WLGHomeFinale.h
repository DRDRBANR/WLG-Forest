#pragma once

#include "WLGHomeGuests.h"
#include "WLGFoley.h"
#include "WLGStream.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"

// The portal can see Ira before Denis crosses. Only the first in-room tick
// starts the sled arrival. Walking to Ira starts a separate dialogue clock.
class FWLGHomeFinale
{
    enum class EBeat { Ready, Arrival, Waiting, Conversation, Together };
    EBeat Beat=EBeat::Ready;
    FWLGHomeGuests Guests;
    FWLGFoley Voice;
    TWeakObjectPtr<APlayerController> Viewer;
    TWeakObjectPtr<APawn> Walker;
    TWeakObjectPtr<ACameraActor> Camera;
    FTransform Start=FTransform::Identity;
    double Fov=85., Clock=0., T=0.;
    bool Locked=false, Hidden=false;

    void TakeView(APlayerController* PC,APawn* Pawn,bool Cuts)
    {
        if (Cuts)
        {
            FActorSpawnParameters S;
            S.ObjectFlags|=RF_Transient;
            Camera=Pawn->GetWorld()->SpawnActor<ACameraActor>(S);
        }
        // Even in cuts-off mode, wait for the white veil to clear before
        // allowing a held forward key to carry Denis into the sofa.
        if (!Camera.IsValid() && Beat!=EBeat::Arrival) return;
        PC->SetIgnoreLookInput(true);
        PC->SetIgnoreMoveInput(true);
        Pawn->ConsumeMovementInputVector();
        if (auto* C=Cast<ACharacter>(Pawn)) C->GetCharacterMovement()->StopMovementImmediately();
        Locked=true;
        if (!Camera.IsValid()) return;
        FMinimalViewInfo First;
        Pawn->CalcCamera(0.f,First);
        if (Beat==EBeat::Conversation)
        {
            PC->GetPlayerViewPoint(First.Location,First.Rotation);
            if (PC->PlayerCameraManager) First.FOV=PC->PlayerCameraManager->GetFOVAngle();
        }
        Start=FTransform(First.Rotation,First.Location-FWLGHomeGuests::Floor());
        Fov=First.FOV;
        auto* Lens=Camera->GetCameraComponent();
        Lens->bConstrainAspectRatio=false;
        Lens->PostProcessBlendWeight=0.f;
        Lens->SetFieldOfView(float(Fov));
        Camera->SetActorLocationAndRotation(First.Location,First.Rotation);
        // Keep this a subjective reverse shot. The dolly can cross Denis's
        // shoulder from either side of the room, depending on his approach.
        Hidden=!PC->HiddenActors.Contains(Pawn);
        if (Hidden) PC->HiddenActors.Add(Pawn);
        PC->SetViewTarget(Camera.Get());
    }

    void Release()
    {
        if (auto* PC=Viewer.Get(); PC && Locked)
        {
            if (Hidden && Walker.IsValid()) PC->HiddenActors.Remove(Walker.Get());
            if (Camera.IsValid() && PC->GetViewTarget()==Camera.Get() && PC->GetPawn() &&
                PC->GetWorld() && !PC->GetWorld()->bIsTearingDown)
            {
                PC->SetViewTarget(PC->GetPawn());
                if (PC->PlayerCameraManager) PC->PlayerCameraManager->UpdateCamera(0.f);
            }
            PC->SetIgnoreLookInput(false);
            PC->SetIgnoreMoveInput(false);
        }
        Hidden=Locked=false;
        if (auto* C=Camera.Get(); C && C->GetWorld() && !C->GetWorld()->bIsTearingDown) C->Destroy();
        Camera.Reset();
    }

    void Arrival(APlayerController* PC,APawn* Pawn)
    {
        const FVector Floor=FWLGHomeGuests::Floor();
        // Sweep across the TV aisle before looking back through the door.
        // Y stays in [312,354], clear of both the divider (Y<=217) and
        // library (Y>=390). Back away as the lead pair rounds the corner
        // to keep both the wing tips and nearest runner in the same frame.
        const double Slide=FMath::SmoothStep(0.,2.14,Clock);
        const double Turn=FMath::SmoothStep(.32,2.04,Clock);
        const double Follow=FMath::SmoothStep(2.26,4.52,Clock);
        const double Bend=FMath::SmoothStep(3.37,5.92,Clock);
        const double Back=FMath::SmoothStep(6.32,8.13,Clock);
        const FVector Rail=FMath::Lerp(FVector(-169.,312.,115.),FVector(-49.,354.,114.),Bend);
        FVector Eye=FMath::Lerp(Start.GetLocation(),Rail,Slide);
        const FVector Door=FMath::Lerp(FVector(-472.,0.,84.),FVector(-333.,1.,79.),Follow);
        const FVector Aim=FMath::Lerp(Door,FVector(-268.,177.,54.),Bend);
        FQuat Look=FQuat::Slerp(Start.GetRotation(),(Aim-Eye).Rotation().Quaternion(),Turn);
        double Field=FMath::Lerp(Fov,69.+24.*Bend,Turn);
        if (Back>0.)
        {
            const FVector Face=Floor+FWLGHomeGuests::Host()+FVector(0.,0.,137.);
            PC->SetControlRotation((Face-Pawn->GetPawnViewLocation()).Rotation());
            FMinimalViewInfo Walk;
            Pawn->CalcCamera(0.f,Walk);
            Eye=FMath::Lerp(Eye,Walk.Location-Floor,Back);
            Look=FQuat::Slerp(Look,Walk.Rotation.Quaternion(),Back);
            Field=FMath::Lerp(Field,double(Walk.FOV),Back);
        }
        Camera->SetActorLocationAndRotation(Floor+Eye,Look);
        Camera->GetCameraComponent()->SetFieldOfView(float(Field));
        if (PC->PlayerCameraManager) PC->PlayerCameraManager->UpdateCamera(0.f);
    }

    void Shot(APlayerController* PC,APawn* Pawn)
    {
        auto* Cam=Camera.Get();
        if (!Cam || PC->GetViewTarget()!=Cam) return;
        const FVector Floor=FWLGHomeGuests::Floor(), Host=FWLGHomeGuests::Host();
        const double Settle=FMath::SmoothStep(0.,1.72,T);
        const double Question=FMath::SmoothStep(4.5,6.6,T);
        const double Pan=FMath::SmoothStep(7.98,10.36,T);
        const double Dolly=FMath::SmoothStep(10.24,14.31,T);
        const double Back=FMath::SmoothStep(14.55,16.42,T);

        // Arc around her instead of interpolating through her head if
        // Denis walked up on the kitchen side. Stay inside the stove aisle.
        const FVector V=Start.GetLocation()-Host;
        const double Yaw=V.Rotation().Yaw;
        const double Arc=Yaw+FMath::FindDeltaAngleDegrees(Yaw,111.)*Settle;
        const double Range=FMath::Lerp(V.Size2D(),154.-26.*Question,Settle);
        FVector Eye=Host+FRotator(0.,Arc,0.).Vector()*Range;
        Eye.Z=FMath::Lerp(Start.GetLocation().Z,149.+3.*Question,Settle);
        const FVector Face=Host+FVector(-4.-7.*Question,5.,137.+7.*Question);
        const FQuat Portrait=FQuat::Slerp(Start.GetRotation(),(Face-Eye).Rotation().Quaternion(),Settle);
        const FVector Reverse(353.-26.*Dolly,-14.+13.*Dolly,94.-12.*Dolly);
        const FVector Group(48.,-45.,81.-6.*Dolly);
        const FQuat Wide=(Group-Reverse).Rotation().Quaternion();
        Eye=FMath::Lerp(Eye,Reverse,Pan);
        FQuat Look=FQuat::Slerp(Portrait,Wide,Pan);
        double Field=FMath::Lerp(Fov,55.-6.*Question,Settle);
        Field=FMath::Lerp(Field,80.+6.*Dolly,Pan);
        if (Back>0.)
        {
            PC->SetControlRotation((Floor+Group-Pawn->GetPawnViewLocation()).Rotation());
            FMinimalViewInfo Final;
            Pawn->CalcCamera(0.f,Final);
            Eye=FMath::Lerp(Eye,Final.Location-Floor,Back);
            Look=FQuat::Slerp(Look,Final.Rotation.Quaternion(),Back);
            Field=FMath::Lerp(Field,double(Final.FOV),Back);
        }
        Cam->SetActorLocationAndRotation(Floor+Eye,Look);
        Cam->GetCameraComponent()->SetFieldOfView(float(Field));
    }

public:
    bool Playing() const { return Beat==EBeat::Arrival || Beat==EBeat::Conversation; }

    void Reset()
    {
        Release();
        Voice.Reset();
        Guests.Reset();
        *this=FWLGHomeFinale{};
    }

    void Prepare(APlayerController* PC,APawn* Pawn)
    {
        if (!IsValid(PC) || !IsValid(Pawn) || (Walker.Get()==Pawn && Viewer.Get()==PC)) return;
        Reset();
        Walker=Pawn;
        Viewer=PC;
        Guests.Build(Pawn);
    }

    void Tick(APlayerController* PC,APawn* Pawn,float Dt,bool Cuts)
    {
        if (Dt<=0.f || !IsValid(PC) || !IsValid(Pawn)) return;
        Prepare(PC,Pawn);
        Voice.Tick(Dt);
        if (Beat==EBeat::Ready)
        {
            Beat=EBeat::Arrival;
            TakeView(PC,Pawn,Cuts);
            UE_LOG(LogTemp,Display,TEXT("WLG_HOME arrival begin camera=%d"),int32(Camera.IsValid()));
        }
        else Clock+=Dt;
        if (Beat==EBeat::Arrival)
        {
            const bool Active=Camera.IsValid() && PC->GetViewTarget()==Camera.Get();
            if (Active) Arrival(PC,Pawn);
            if (Clock>=(Active ? 8.25 : 1.32))
            {
                Release();
                Beat=EBeat::Waiting;
                UE_LOG(LogTemp,Display,TEXT("WLG_HOME arrival finished t=%.3f"),Clock);
            }
        }
        UWorld* W=Pawn->GetWorld();
        const FVector P=Pawn->GetActorLocation()-FWLGHomeGuests::Floor();
        if (Beat==EBeat::Waiting && PC->GetViewTarget()==Pawn &&
            P.Z>0. && P.Z<190. && FVector::DistSquared2D(P,FWLGHomeGuests::Host())<=159.*159.)
        {
            Beat=EBeat::Conversation;
            UE_LOG(LogTemp,Display,TEXT("WLG_HOME conversation at %s"),*Pawn->GetActorLocation().ToString());
            TakeView(PC,Pawn,Cuts);
        }
        if (Beat==EBeat::Conversation)
        {
            const double Last=T;
            T+=Dt;
            auto Cross=[&](double At){return Last<At && T>=At;};
            if (Cross(.64)) Voice.Murmur(W,2.38f,8);
            if (Cross(3.21)) Voice.Murmur(W,2.42f,9);
            if (Cross(6.23)) Voice.Question(W);
            if (Cross(9.63)) Voice.Chime(W);
            if (Locked && (!Camera.IsValid() || PC->GetViewTarget()!=Camera.Get())) Release();
            Shot(PC,Pawn);
            if (T>=16.47)
            {
                Release();
                Beat=EBeat::Together;
                UE_LOG(LogTemp,Display,TEXT("WLG_HOME together control returned"));
            }
        }
        else if (Beat==EBeat::Together) T+=Dt;
        Guests.Tick(Pawn,Clock,T);
    }

    void Draw(UCanvas* Canvas) const
    {
        if (!Canvas) return;
        const double W=Canvas->SizeX,H=Canvas->SizeY;
        if (Beat==EBeat::Waiting && Clock>1.5)
            WLGStream::Text(Canvas,TEXT("Подойди к Ире"),{W*.5,H*.83},H*.036,W*.83,WLGStream::Snow,true,true);
        if (Beat!=EBeat::Conversation) return;
        const TCHAR* Text=nullptr;
        if (T>=.52 && T<3.12) Text=TEXT("Ир, меня чуть утки не подстрелили!");
        if (T>=3.12 && T<6.02) Text=TEXT("А в метели вы с чатом меня спасли.");
        if (T>=6.15 && T<8.76) Text=TEXT("Ой, а кто с тобой пришёл?");
        if (!Text) return;
        const bool Ira=T>=6.15;
        WLGStream::Text(Canvas,Ira ? TEXT("ИРА") : TEXT("ДЕНИС"),{W*.5,H*.811},H*.029,W*.3,
            Ira ? WLGStream::Violet : FLinearColor(1.f,.72f,.28f),true,true);
        WLGStream::Text(Canvas,Text,{W*.5,H*.866},H*.042,W*.91,WLGStream::Snow,true,true);
    }
};

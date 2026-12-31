#pragma once
#include "WLGRecordings.h"

#include "WLGHomeGuests.h"
#include "WLGFieldHUD.h"
#include "WLGHoliday.h"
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
    enum class EBeat { Ready, Arrival, Waiting, Conversation, Evening, Finished };
    EBeat Beat=EBeat::Ready;
    FWLGHomeGuests Guests;
    FWLGHoliday Holiday;
    bool Backdrop=false;
    int32 ShotIndex=-1;
    FWLGFoley Voice;
    TWeakObjectPtr<APlayerController> Viewer;
    TWeakObjectPtr<APawn> Walker;
    TWeakObjectPtr<ACameraActor> Camera;
    FTransform Start=FTransform::Identity;
    double Fov=85., Clock=0., T=0., SpeechTime=0.;
    double FireAt=-1.;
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
        PC->SetControlRotation((Floor+Group-Pawn->GetPawnViewLocation()).Rotation());
        Cam->SetActorLocationAndRotation(Floor+Eye,Look);
        Cam->GetCameraComponent()->SetFieldOfView(float(Field));
    }

    void Montage(APlayerController* PC,AActor* Cat)
    {
        auto* Cam=Camera.Get();
        if (!Cam || PC->GetViewTarget()!=Cam) return;
        int32 W=0,H=0;
        PC->GetViewportSize(W,H);
        const double Aspect=W>0 && H>0 ? double(W)/H : 16./9.;
        FVector Eye,Aim;
        double Field;
        int32 Index;
        if (T<FWLGHoliday::Black)
        {
            Guests.Evening(T,Cat);
            struct FShot { double Until; FVector From,To,StartAim,EndAim; double First,Last; };
            static const FShot Reel[]={
                {6.8,{134,-360,155},{175,-330,144},{156,-99,121},{156,-99,121},58.,52.},
                {13.2,{146,342,112},{188,317,103},{175,151,88},{175,153,94},67.,64.},
                {18.5,{275,-285,104},{319,-252,85},{412,-235,82},{423,-235,78},69.,62.},
                {20.9,{389,339,164},{373,341,157},{216,51,100},{238,28,101},79.,77.},
                {24.,{279,84,132},{346,135,131},{400,233,114},{397,230,128},55.,40.}
            };
            Index=0;
            while (Index+1<int32(UE_ARRAY_COUNT(Reel)) && T>=Reel[Index].Until) ++Index;
            const auto& S=Reel[Index];
            const double U=FMath::SmoothStep(Index==0 ? 0. : Reel[Index-1].Until,S.Until,T);
            Eye=FMath::Lerp(S.From,S.To,U);
            Aim=FMath::Lerp(S.StartAim,S.EndAim,U);
            Aim.Z-=3.5*FMath::SmoothStep(24.,25.7,T);
            Field=FMath::Lerp(S.First,S.Last,U);
            Guests.Wood.Shot(T,Eye,Aim,Field,Index);
            if (Aspect>16./9.) Field=FMath::RadiansToDegrees(2.*FMath::Atan(
                FMath::Tan(FMath::DegreesToRadians(Field*.5))*Aspect*9./16.));
        }
        else
        {
            Index=5;
            Eye=FWLGHomeGuests::Theatre();
            Aim=Eye+FVector::ForwardVector;
            Field=90.;
            Backdrop=Guests.Fly(T-FWLGHoliday::Black,Aspect);
        }
        Cam->SetActorLocationAndRotation(FWLGHomeGuests::Floor()+Eye,(Aim-Eye).Rotation());
        Cam->GetCameraComponent()->SetFieldOfView(float(Field));
        if (auto* Manager=PC->PlayerCameraManager.Get())
        {
            if (ShotIndex!=Index) Manager->SetGameCameraCutThisFrame();
            Manager->UpdateCamera(0.f);
        }
        ShotIndex=Index;
    }

public:
    FWLGFirewood& Firewood() { return Guests.Wood; }
    bool Finished() const { return Beat==EBeat::Finished; }
    // Display, audio events and skip share the same boundaries, including
    // the frame in which the first syllable of each line becomes visible.
    static constexpr double Ducks=.64, Thanks=3.21, GuestsAt=6.23, ChimeAt=9.63;
    static int LineAt(double Seconds)
    {
        if (Seconds<Ducks || Seconds>=8.76) return -1;
        return Seconds<Thanks ? 0 : Seconds<GuestsAt ? 1 : 2;
    }
    static double NextLine(double Seconds)
    {
        const int I=LineAt(Seconds);
        return I<0 ? Seconds : I==0 ? Thanks : I==1 ? GuestsAt : ChimeAt;
    }
    bool Speaking() const { return Beat==EBeat::Conversation && LineAt(SpeechTime)>=0; }
    bool Playing() const { return Finished() || Beat==EBeat::Arrival || Beat==EBeat::Conversation || Beat==EBeat::Evening; }
    double EveningTime() const { return Beat==EBeat::Evening ? T : -1.; }
    double RoomTime() const { return Clock; }
    double FireTime() const { return FireAt<0. ? -1. : Clock-FireAt; }
    void Pause(bool Paused) { Holiday.Pause(Paused); }

    void Reset()
    {
        Release();
        Holiday.Stop();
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

    void Tick(APlayerController* PC,APawn* Pawn,float Dt,bool Cuts,AActor* Cat=nullptr)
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
            WLGRecordings::Play(W,TEXT("MX_Home_Full"),WLGSoundMix::Music);
            UE_LOG(LogTemp,Display,TEXT("WLG_HOME conversation at %s"),*Pawn->GetActorLocation().ToString());
            TakeView(PC,Pawn,Cuts);
        }
        if (Beat==EBeat::Conversation)
        {
            const double Last=T;
            const double BeforeSpeech=SpeechTime;
            if (WLGRecordings::Bank().Advance && Speaking())
            {
                Voice.Reset();
                SpeechTime=NextLine(SpeechTime);
            }
            T+=Dt;
            SpeechTime+=Dt;
            const int Line=LineAt(SpeechTime);
            if (Line>=0 && Line!=LineAt(BeforeSpeech) && !WLGRecordings::Say(W,57+Line))
            {
                if (Line==0) Voice.Murmur(W,2.38f,8);
                else if (Line==1) Voice.Murmur(W,2.42f,9);
                else Voice.Question(W);
            }
            if (Last<ChimeAt && T>=ChimeAt) Voice.Chime(W);
            if (Locked && (!Camera.IsValid() || PC->GetViewTarget()!=Camera.Get())) Release();
            Shot(PC,Pawn);
            // Without a montage, leave late in the conversation. Never use
            // elapsed time at the door or skippable speech to trigger flight.
            if (!Locked && T>=11.45 && FireAt<0.) FireAt=Clock;
            if (T>=15.45 && Locked)
            {
                Beat=EBeat::Evening;
                FireAt=Clock;
                T=0.;
                if (WLGRecordings::Bank().Music.IsValid())
                {
                    Holiday.Scene=W;
                    Holiday.Room=WLGRecordings::Bank().Music;
                }
                else Holiday.Start(W);
                Montage(PC,Cat);
                UE_LOG(LogTemp,Display,TEXT("WLG_HOME evening begin"));
                return;
            }
            if (T>=16.47)
            {
                Beat=EBeat::Finished;
            }
        }
        else if (Beat==EBeat::Evening)
        {
            const double Last=T;
            T+=Dt;
            Holiday.Tick(Last,T);
            if (T<FWLGHoliday::End && Camera.IsValid() && PC->GetViewTarget()==Camera.Get())
            {
                Montage(PC,Cat);
                return;
            }
            // The camera and pawn stay locked until level teardown.
            Holiday.Stop();
            Beat=EBeat::Finished;
            UE_LOG(LogTemp,Display,TEXT("WLG_HOME credits finished"));
            return;
        }
        if (Beat!=EBeat::Finished) Guests.Tick(Pawn,Clock,T,FireTime());
    }

    void Draw(UCanvas* Canvas) const
    {
        if (!Canvas) return;
        const double W=Canvas->SizeX,H=Canvas->SizeY;
        if (Beat==EBeat::Evening) { FWLGHoliday::Draw(Canvas,T,Backdrop); return; }
        if (Finished()) { FWLGHoliday::Shade(Canvas,1.); return; }
        if (Beat==EBeat::Conversation && Locked) FWLGHoliday::Shade(Canvas,FMath::SmoothStep(14.43,15.4,T));
        if (Beat==EBeat::Waiting && Clock>1.5)
            FWLGFieldHUD::Single(Canvas,TEXT("Вместе домой"),TEXT("Подойди к Ире"),Clock-1.5);
        if (Beat!=EBeat::Conversation) return;
        const int Line=LineAt(SpeechTime);
        if (Line<0) return;
        const TCHAR* Text=Line==0 ? TEXT("Ир, меня чуть утки не подстрелили!") :
            Line==1 ? TEXT("А в метели вы с чатом меня спасли.") : TEXT("Ой, а кто с тобой пришёл?");
        const bool Ira=Line==2;
        WLGStream::Text(Canvas,Ira ? TEXT("ИРА") : TEXT("ДЕНИС"),{W*.5,H*.824},H*.029,W*.3,
            Ira ? FLinearColor(.91f,.86f,1.f) : FLinearColor(.75f,.91f,1.f),true,true);
        WLGStream::Text(Canvas,Text,{W*.5,H*.903},H*.042,W*.86,WLGStream::Snow,true,true);
    }
};

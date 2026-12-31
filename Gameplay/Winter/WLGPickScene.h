#pragma once
#include "WLGRecordings.h"

#include "WLGMillLock.h"
#include "WLGPickAudio.h"
#include "WLGPickShot.h"
#include "WLGPickView.h"
#include "GameFramework/PawnMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"

// Keep the game's relative mouse capture. The pointer belongs to the canvas,
// including in a scaled PIE viewport, and never changes the OS cursor mode.
class FWLGPickScene
{
    FWLGMillLock Lock;
    FWLGPickAudio Sound;
    FWLGPickShot Shot;
    TWeakObjectPtr<APlayerController> Controller;
    TWeakObjectPtr<APawn> Walker;
    bool Gave=false, Clicked=false, Back=false;
    int BrokenAtStart=0;
    double LastCycle=0.;
    mutable FVector2D Pointer=FVector2D(-1.,-1.);

    void Release()
    {
        if (Caption()) WLGRecordings::StopSpeech();
        Shot.Reset();
        if (auto* PC=Controller.Get())
        {
            PC->SetIgnoreLookInput(false);
            PC->SetIgnoreMoveInput(false);
        }
        Controller.Reset();
        Walker.Reset();
        Pointer=FVector2D(-1.,-1.);
    }

public:
    bool Caption() const { return Lock.Caption()>=0; }
    bool Active() const { return Lock.Active(); }
    void Reset()
    {
        Release();
        Sound.Reset();
        *this=FWLGPickScene{};
    }

    void Draw(UCanvas* Canvas) const
    {
        if (Lock.Phase==FWLGMillLock::EPhase::Chat && Lock.Time>0.)
        {
            FWLGPickView::Handoff(Canvas,Lock);
            return;
        }
        const bool Switching=Lock.Phase==FWLGMillLock::EPhase::Chat && Lock.Time==0.;
        if ((!Switching && Lock.Phase!=FWLGMillLock::EPhase::Denis) || !Canvas || !Canvas->SizeX || !Canvas->SizeY) return;
        const bool Offer=Switching || Lock.Offer();
        const FVector2D Size(Canvas->SizeX,Canvas->SizeY);
        if (Offer && Pointer.X<0.)
            Pointer=(FWLGPickView::ButtonCenter(Size)+FVector2D(159.,7.)*FMath::Min(Size.X/1020.,Size.Y/760.))/Size;
        const FVector2D P=Pointer*Size;
        const bool Hover=Offer && FWLGPickView::OverButton(Size,Pointer);
        FWLGPickView::Draw(Canvas,Lock.Axis,Lock.Turn,Switching ? LastCycle : Lock.Cycle,Lock.Broken-BrokenAtStart,Offer,Hover);
        if (const int I=Lock.Caption(); I>=0)
        {
            static const TCHAR* Lines[]={
                TEXT("Чатерсы   •   Денис, нет!"), TEXT("Чатерсы   •   Не так!"),
                TEXT("Чатерсы   •   Неправильно!"), TEXT("Чатерсы   •   Нет, неправильно!")};
            WLGStream::Text(Canvas,Lines[I],{Size.X*.5,Size.Y*.913},Size.Y*.039,Size.X*.54,WLGStream::Snow,true,true);
        }
        if (Offer)
        {
            const double K=FMath::Max(.72,Size.Y/880.);
            for (int I=0;I<2;++I)
            {
                const FLinearColor Ink=I ? WLGStream::Snow : WLGStream::Ink;
                const float Width=float(K*(I ? 2. : 4.5));
                for (FVector2D End : {FVector2D(3.,16.),FVector2D(13.,10.),FVector2D(12.,17.)})
                    Canvas->K2_DrawLine(P,P+End*K,Width,Ink);
            }
        }
    }

    // True exactly once, at the successful twist. Camera and input stay
    // owned for a short reaction while the physical padlock drops.
    bool Tick(APlayerController* PC, APawn* Pawn, float Dt, bool Start, bool Tap, bool Twist,
              AActor* Padlock)
    {
        Sound.Tick(Dt);
        auto Edge=[&](const FKey& Key,bool& Held)
        {
            const bool Down=PC->IsInputKeyDown(Key);
            const bool Fire=!Held && (Down || PC->WasInputKeyJustPressed(Key));
            Held=Down;
            return Fire;
        };
        const bool Key=Edge(EKeys::F,Gave);
        const bool Click=Edge(EKeys::LeftMouseButton,Clicked);
        const bool Exit=Edge(EKeys::X,Back);
        if (Active() && (Walker.Get()!=Pawn || Controller.Get()!=PC || !IsValid(Padlock)))
        {
            Release();
            Sound.Reset();
            Lock.Leave();
            return false;
        }
        if (!Start && !Active()) return false;
        float DX=0.f,DY=0.f;
        PC->GetInputMouseDelta(DX,DY);
        if (Lock.Offer() && Pointer.X>=0.)
        {
            Pointer.X=FMath::Clamp(Pointer.X+DX/750.,0.,1.);
            Pointer.Y=FMath::Clamp(Pointer.Y-DY/480.,0.,1.);
        }
        const int Move=int(PC->IsInputKeyDown(EKeys::D))-int(PC->IsInputKeyDown(EKeys::A));
        const double Shift=Move*2.35*FMath::Min(Dt,.1f)+DX*.009;
        const int OldPin=FMath::RoundToInt(2.*Lock.Axis);
        const bool Talking=Caption();
        const bool Advance=WLGRecordings::Bank().Advance && Talking;
        if (Advance) Sound.StopSpeech();
        LastCycle=Lock.Cycle;
        // Use the pointer after applying this frame's delta, not the last paint.
        int32 Wd=0,Ht=0;
        if (Click && Lock.Offer()) PC->GetViewportSize(Wd,Ht);
        const bool Hit=Click && FWLGPickView::OverButton({double(Wd),double(Ht)},Pointer);
        const auto Event=Lock.Tick(Dt,Start,Exit,Key || Hit,Shift,Twist || Tap,Advance);
        UWorld* W=Pawn->GetWorld();
        if (Event.Start)
        {
            BrokenAtStart=Lock.Broken;
            Controller=PC;
            Walker=Pawn;
            PC->SetIgnoreLookInput(true);
            PC->SetIgnoreMoveInput(true);
            Pawn->ConsumeMovementInputVector();
            if (auto* M=Pawn->GetMovementComponent()) M->StopMovementImmediately();
            if (!WLGRecordings::Fx(W,TEXT("PickClick"),5)) Sound.Click(W);
            UE_LOG(LogTemp,Display,TEXT("WLG_PICK start"));
        }
        if (Event.Cancel)
        {
            if (Talking) WLGRecordings::StopSpeech();
            Release();
            Sound.Reset();
            UE_LOG(LogTemp,Display,TEXT("WLG_PICK cancel"));
            return false;
        }
        if (Event.Voice>=0)
        {
            if (!WLGRecordings::Say(W,48+Event.Voice)) Sound.Protest(W,Event.Voice);
            UE_LOG(LogTemp,Display,TEXT("WLG_PICK protest=%d"),Event.Voice);
        }
        if (Event.Snap)
        {
            if (!WLGRecordings::Fx(W,TEXT("PickSnap"),3)) Sound.Snap(W);
            const bool Player=Lock.Phase==FWLGMillLock::EPhase::Denis;
            UE_LOG(LogTemp,Display,TEXT("WLG_PICK break owner=%s count=%d"),
                   Player ? TEXT("Denis") : TEXT("Chat"),Player ? Lock.Broken : Lock.ChatBroken);
        }
        else if (Lock.Phase==FWLGMillLock::EPhase::Denis && (Tap || OldPin!=FMath::RoundToInt(2.*Lock.Axis)))
            if (!WLGRecordings::Fx(W,TEXT("PickClick"),5)) Sound.Click(W);
        if (Event.Offered) UE_LOG(LogTemp,Display,TEXT("WLG_PICK offer"));
        if (Event.HandOff)
        {
            Shot.Begin(PC,Padlock);
            UE_LOG(LogTemp,Display,TEXT("WLG_PICK handoff"));
        }
        if (Lock.Phase==FWLGMillLock::EPhase::Chat) Shot.Tick(Lock);
        if (Event.Slap)
        {
            Sound.Bonk(W);
            UE_LOG(LogTemp,Display,TEXT("WLG_PICK bonk"));
        }
        if (Event.Release)
        {
            if (!WLGRecordings::Fx(W,TEXT("Unlock"))) Sound.Unlock(W);
            UE_LOG(LogTemp,Display,TEXT("WLG_PICK unlock"));
        }
        if (Event.End)
        {
            Release();
            UE_LOG(LogTemp,Display,TEXT("WLG_PICK finish"));
        }
        return Event.Release;
    }
};

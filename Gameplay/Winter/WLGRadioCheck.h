#pragma once

#include "WLGFoley.h"
#include "WLGRecordings.h"
#include "WLGStream.h"

// A manual check of Denis's receiver. This never changes the quest, the
// player's tool selection or the story's radio cues during the storm.
class FWLGRadioCheck
{
    enum class EStep { Idle, Lift, Static, First, Second };
    EStep Step=EStep::Idle;
    FWLGFoley Foley;
    TWeakObjectPtr<UAudioComponent> Voice;
    float Left=0.f;
    bool Said=false;
    bool Held=false, Pressed=false;

    void EndLine()
    {
        // A missing second WAV must not leave the first source alive. Never
        // touch an unrelated line that has already taken over the voice bus.
        if (auto* C=Voice.Get(); C && C==WLGRecordings::Bank().Speech.Get())
        {
            C->FadeOut(.04f,0.f);
            WLGRecordings::Bank().Speech.Reset();
        }
        Voice.Reset();
        Foley.Reset();
    }

    void Say(UWorld* World,EStep Next)
    {
        Step=Next;
        const bool First=Step==EStep::First;
        Left=First ? 2.8f : 2.6f;
        EndLine();
        Voice=WLGRecordings::Play(World,First ? TEXT("VO_12f") : TEXT("VO_12g"),WLGSoundMix::Voice);
        if (auto* C=Voice.Get())
        {
            if (const auto* Sound=C->GetSound())
                Left=FMath::Max(Left,Sound->GetDuration()+.04f);
        }
        else Foley.Murmur(World,Left-.22f,First ? 1 : 3);
    }

public:
    bool Speaking() const { return Step==EStep::First || Step==EStep::Second; }
    // Sample even during menus and cinematics. A held button cannot turn
    // into a new click on pickup, on regaining control or after the check.
    void Sample(bool Down)
    {
        Pressed=Down && !Held;
        Held=Down;
    }
    void Cancel()
    {
        if (Step==EStep::Idle) return;
        EndLine();
        Left=0.f;
        Step=EStep::Idle;
    }
    bool Tick(UWorld* World,float Dt,bool Allow,bool Advance,bool PickingUp)
    {
        const bool Click=Pressed;
        Pressed=false;
        auto* Other=WLGRecordings::Bank().Speech.Get();
        if (!Allow || (Other && Other!=Voice.Get() && Other->IsPlaying()))
        {
            Cancel();
            return false;
        }
        if (Step==EStep::Idle)
        {
            if (!Click) return false;
            Step=EStep::Lift;
            Left=PickingUp ? .82f : .35f;
            return true;
        }
        Foley.Tick(Dt);
        Left-=Dt;
        if (Left<=0.f || (Advance && Speaking()))
        {
            switch (Step)
            {
            case EStep::Lift:
                Foley.Radio(World);
                Step=EStep::Static;
                Left=.45f;
                break;
            case EStep::Static:
                if (Said) Cancel();
                else { Said=true; Say(World,EStep::First); }
                break;
            case EStep::First: Say(World,EStep::Second); break;
            case EStep::Second: Cancel(); break;
            default: break;
            }
        }
        return Step!=EStep::Idle;
    }
    void Draw(UCanvas* Canvas) const
    {
        if (!Speaking()) return;
        const double W=Canvas->SizeX,H=Canvas->SizeY;
        WLGStream::Text(Canvas,Step==EStep::First ? TEXT("Не могу поймать никакой сигнал.") :
                        TEXT("Надеюсь, я выберусь отсюда."),{W*.5,H*.895},H*.037,W*.37,WLGStream::Snow,true,true);
    }
};

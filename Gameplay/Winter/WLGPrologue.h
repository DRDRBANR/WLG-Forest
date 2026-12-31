#pragma once

// Presentation-independent, one beat per tick. No objective can be accepted
// twice by holding E. The clearing is timed from the vanishing doorway.
struct FWLGPrologue
{
    enum class EBeat { Loft, Warm, Basket, Splinter, Desk, Broadcast, Radio, Door, Opening,
                       Crossing, ReturnLook, Notice, Meeting, Free };
    enum class ELine { None, Cold, Logs, Warn, Bots, Funny, Bye, Where, Chorus, Recognized, Mill, Gift, Mittens, Together };
    struct FInput
    {
        bool Use = false, Near = false, Outside = false;
    };
    EBeat Beat = EBeat::Loft;
    float T = 0.f, Live = 0.f;
    bool Held = false, Answer = false, HasRadio = false, HasNet = false;
    // The branch, the fingers and the stove all follow this clock, including
    // on frames where the renderer runs slower than the game.
    static constexpr float GrabAt=1.42f, SnapAt=2.74f, ReleaseAt=5.48f, ImpactAt=5.79f,
                           LogsAt=7.f, StandAt=10.35f, WalkTime=3.85f,
                           WarnAt=1.1f, ReplyAt=4.15f, BotsAt=5.25f, FunnyAt=7.68f,
                           ByeAt=9.95f, BroadcastEnd=13.6f;
    float TwigTime() const
    {
        if (Beat < EBeat::Splinter) return 0.f;
        if (Beat == EBeat::Splinter) return T;
        if (Beat == EBeat::Desk) return StandAt+T;
        return Beat == EBeat::Broadcast ? StandAt+WalkTime+T : 100.f;
    }

    // Speech can move ahead on Space. T and Live always run at normal speed.
    // MotionLead removes only stationary holds between camera moves.
    float SpeechLead=0.f, MotionLead=0.f, GiftLead=0.f;
    float SpeechTime() const { return T+SpeechLead; }
    float MotionTime() const { return T+MotionLead; }
    static constexpr float MittensAt = 11.65f, CallAt = 17.05f, HitchAt = 19.25f,
                           PullAt = 21.25f, OnRoadAt = 24.45f;
    float ClearingTime() const
    {
        if (Beat < EBeat::Meeting) return 0.f;
        if (Beat != EBeat::Meeting) return OnRoadAt;
        // Gather and Calm in FWLGSwarm finish at 2.94 and 12.8 respectively.
        // Never skip either gesture, the hitch, or the actual sled movement.
        if (T<2.94f) return T;
        if (MotionTime()<12.8f) return MotionTime();
        const float AfterCalm=MotionLead+HitchAt-12.8f;
        const float AfterGloves=GiftLead+HitchAt-(MittensAt+5.3f);
        const float Limit=AfterCalm<AfterGloves ? AfterCalm : AfterGloves;
        return T+(SpeechLead<Limit ? SpeechLead : Limit);
    }
    bool Inside() const { return Beat <= EBeat::Crossing; }
    void RangerGift() { if (Beat==EBeat::Free) HasNet=true; }
    bool Active() const { return Beat != EBeat::Free; }
    bool VisibleRack() const { return !Inside(); }
    bool PlayingShot() const { return Beat == EBeat::Broadcast; }
    bool Hold() const
    {
        return Beat == EBeat::Loft || Beat == EBeat::Warm || Beat == EBeat::Splinter ||
               (Beat == EBeat::Desk && T < WalkTime) || PlayingShot() ||
               Beat == EBeat::Opening || Beat == EBeat::ReturnLook;
    }
    ELine Line() const
    {
        const float At=SpeechTime();
        switch (Beat)
        {
        case EBeat::Warm: if (At >= .65f && At < 3.7f) return ELine::Cold; break;
        case EBeat::Splinter:
            if (At >= LogsAt && At < StandAt-.35f) return ELine::Logs;
            break;
        case EBeat::Broadcast:
            if (At >= WarnAt && At < ReplyAt-.35f) return ELine::Warn;
            if (At >= BotsAt && At < FunnyAt) return ELine::Bots;
            if (At >= FunnyAt && At < ByeAt) return ELine::Funny;
            if (At >= ByeAt && At < BroadcastEnd-.4f) return ELine::Bye;
            break;
        case EBeat::Meeting:
            if (At < 2.95f) return ELine::Where;
            if (At >= 3.25f && At < 6.15f) return ELine::Chorus;
            if (At >= 6.45f && At < 8.45f) return ELine::Recognized;
            if (At >= 8.75f && At < 11.30f) return ELine::Mill;
            if (At >= MittensAt && At < 16.2f) return At < MittensAt+1.85f ? ELine::Gift : ELine::Mittens;
            if (At >= CallAt && At < 18.95f) return ELine::Together;
            break;
        default: break;
        }
        return ELine::None;
    }
    void TrimHold(float StartMove,float EndPrevious)
    {
        if (MotionTime()>=StartMove) return;
        const float Idle=StartMove-(T>EndPrevious ? T : EndPrevious);
        MotionLead=Idle<SpeechLead ? Idle : SpeechLead;
    }

    // Consume a single spoken line. Normal Tick still owns all transitions.
    void Advance()
    {
        const ELine Current=Line();
        float Next;
        switch (Current)
        {
        case ELine::Cold: Next=3.7f; break;
        case ELine::Logs: Next=StandAt; break;
        case ELine::Warn: Next=BotsAt; break;
        case ELine::Bots: Next=FunnyAt; break;
        case ELine::Funny: Next=ByeAt; break;
        case ELine::Bye: Next=BroadcastEnd; break;
        case ELine::Where: Next=3.25f; break;
        case ELine::Chorus: Next=6.45f; break;
        case ELine::Recognized: Next=8.75f; break;
        case ELine::Mill: Next=MittensAt; break;
        case ELine::Gift: Next=MittensAt+1.85f; break;
        case ELine::Mittens: Next=CallAt; break;
        case ELine::Together: Next=HitchAt; break;
        default: return;
        }
        SpeechLead=Next-T;
        switch (Beat)
        {
        case EBeat::Warm: TrimHold(2.42f,0.f); break;
        case EBeat::Splinter: TrimHold(8.67f,7.18f); break;
        case EBeat::Broadcast: TrimHold(10.24f,3.8f); break;
        case EBeat::Meeting:
            if (Current<=ELine::Mill) GiftLead=SpeechLead;
            TrimHold(8.7f,2.94f);
            break;
        default: break;
        }
    }
    void To(EBeat Next)
    {
        Beat=Next;
        T=SpeechLead=MotionLead=GiftLead=0.f;
    }
    void Tick(float Dt, FInput Input)
    {
        if (Dt <= 0.f) return;
        // Don't skip an entire action on an initial shader compilation stall.
        const float D = Dt < .1f ? Dt : .1f;
        const bool Use = Input.Use && !Held && Input.Near;
        Held = Input.Use;
        T += D;
        Live += D;
        switch (Beat)
        {
        case EBeat::Loft: if (T >= 2.85f) To(EBeat::Warm); break;
        case EBeat::Warm: if (MotionTime() >= 3.7f) To(EBeat::Basket); break;
        case EBeat::Basket: if (Use) To(EBeat::Splinter); break;
        case EBeat::Splinter: if (MotionTime() >= StandAt) To(EBeat::Desk); break;
        // If a prop blocks the guided walk, control returns at the end of the
        // move. Approaching the microphone on foot resumes the same scene.
        case EBeat::Desk: if (T >= WalkTime && Input.Near) To(EBeat::Broadcast); break;
        case EBeat::Broadcast:
            if (SpeechTime() >= ReplyAt) Answer = true;
            if (MotionTime() >= BroadcastEnd) To(EBeat::Radio);
            break;
        case EBeat::Radio:
            if (Use) { HasRadio = true; To(EBeat::Door); }
            break;
        case EBeat::Door: if (Use && T > .7f) To(EBeat::Opening); break;
        case EBeat::Opening: if (T >= 1.65f) To(EBeat::Crossing); break;
        case EBeat::Crossing: if (Input.Outside) To(EBeat::ReturnLook); break;
        case EBeat::ReturnLook: if (T >= 5.95f) To(EBeat::Notice); break;
        case EBeat::Notice: if (T >= .25f) To(EBeat::Meeting); break;
        case EBeat::Meeting: if (ClearingTime() >= OnRoadAt) To(EBeat::Free); break;
        case EBeat::Free: break;
        }
    }
};

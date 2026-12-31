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

    // Seconds since the clearing came into view. One clock drives subtitles,
    // the mitten hand-off, the team taking up the slack and the runners moving.
    static constexpr float MittensAt = 11.65f, CallAt = 17.05f, HitchAt = 19.25f,
                           PullAt = 21.25f, OnRoadAt = 24.45f;
    float ClearingTime() const
    {
        return Beat < EBeat::Meeting ? 0.f : Beat == EBeat::Meeting ? T : OnRoadAt;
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
        switch (Beat)
        {
        case EBeat::Warm: if (T >= .65f) return ELine::Cold; break;
        case EBeat::Splinter:
            if (T >= LogsAt && T < StandAt-.35f) return ELine::Logs;
            break;
        case EBeat::Broadcast:
            if (T >= WarnAt && T < ReplyAt-.35f) return ELine::Warn;
            if (T >= BotsAt && T < FunnyAt) return ELine::Bots;
            if (T >= FunnyAt && T < ByeAt) return ELine::Funny;
            if (T >= ByeAt && T < BroadcastEnd-.4f) return ELine::Bye;
            break;
        case EBeat::Meeting:
            if (T < 2.95f) return ELine::Where;
            if (T >= 3.25f && T < 6.15f) return ELine::Chorus;
            if (T >= 6.45f && T < 8.45f) return ELine::Recognized;
            if (T >= 8.75f && T < 11.30f) return ELine::Mill;
            if (T >= MittensAt && T < 16.2f) return T < MittensAt+1.85f ? ELine::Gift : ELine::Mittens;
            if (T >= CallAt && T < 18.95f) return ELine::Together;
            break;
        default: break;
        }
        return ELine::None;
    }
    // Advance a single spoken beat. Normal Tick still owns all transitions.
    void Advance()
    {
        switch (Line())
        {
        case ELine::Cold: T=3.7f; break;
        case ELine::Logs: T=StandAt; break;
        case ELine::Warn: T=ReplyAt; break;
        case ELine::Bots: T=FunnyAt; break;
        case ELine::Funny: T=ByeAt; break;
        case ELine::Bye: T=BroadcastEnd; break;
        case ELine::Where: T=3.25f; break;
        case ELine::Chorus: T=6.45f; break;
        case ELine::Recognized: T=8.75f; break;
        case ELine::Mill: T=MittensAt; break;
        case ELine::Gift: T=MittensAt+1.85f; break;
        case ELine::Mittens: T=CallAt; break;
        case ELine::Together: T=HitchAt; break;
        default: break;
        }
    }
    void To(EBeat Next) { Beat = Next; T = 0.f; }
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
        case EBeat::Warm: if (T >= 3.7f) To(EBeat::Basket); break;
        case EBeat::Basket: if (Use) To(EBeat::Splinter); break;
        case EBeat::Splinter: if (T >= StandAt) To(EBeat::Desk); break;
        // If a prop blocks the guided walk, control returns at the end of the
        // move. Approaching the microphone on foot resumes the same scene.
        case EBeat::Desk: if (T >= WalkTime && Input.Near) To(EBeat::Broadcast); break;
        case EBeat::Broadcast:
            if (T >= ReplyAt) Answer = true;
            if (T >= BroadcastEnd) To(EBeat::Radio);
            break;
        case EBeat::Radio:
            if (Use) { HasRadio = true; To(EBeat::Door); }
            break;
        case EBeat::Door: if (Use && T > .7f) To(EBeat::Opening); break;
        case EBeat::Opening: if (T >= 1.65f) To(EBeat::Crossing); break;
        case EBeat::Crossing: if (Input.Outside) To(EBeat::ReturnLook); break;
        case EBeat::ReturnLook: if (T >= 5.95f) To(EBeat::Notice); break;
        case EBeat::Notice: if (T >= .25f) To(EBeat::Meeting); break;
        case EBeat::Meeting: if (T >= OnRoadAt) To(EBeat::Free); break;
        case EBeat::Free: break;
        }
    }
};

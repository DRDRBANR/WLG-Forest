#pragma once

// Presentation-independent, one beat per tick. No objective can be accepted
// twice by holding E. The clearing is timed from the vanishing doorway.
struct FWLGPrologue
{
    enum class EBeat { Loft, Warm, Basket, Splinter, Desk, Broadcast, Radio, Door, Opening,
                       Crossing, ReturnLook, Notice, Meeting, Free };
    enum class ELine { None, Cold, Empty, Warn, Here, Logs, Where, Chorus, Recognized, Mill, Gift, Mittens, Together };
    struct FInput
    {
        bool Use = false, Near = false, Outside = false;
    };
    EBeat Beat = EBeat::Loft;
    float T = 0.f, Live = 0.f;
    bool Held = false, Answer = false, HasRadio = false, HasNet = false;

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
        return Beat == EBeat::Loft || Beat == EBeat::Warm || Beat == EBeat::Splinter || PlayingShot() ||
               Beat == EBeat::Opening || Beat == EBeat::ReturnLook;
    }
    ELine Line() const
    {
        switch (Beat)
        {
        case EBeat::Warm: if (T >= .65f) return ELine::Cold; break;
        case EBeat::Splinter:
            if (T >= 1.65f && T < 4.5f) return ELine::Empty;
            if (T >= 4.7f) return ELine::Warn;
            break;
        case EBeat::Broadcast:
            if (T >= 1.f && T < 3.05f) return ELine::Here;
            if (T >= 5.85f && T < 10.1f) return ELine::Logs;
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
        case EBeat::Splinter: if (T >= 6.85f) To(EBeat::Desk); break;
        case EBeat::Desk: if (Use) To(EBeat::Broadcast); break;
        case EBeat::Broadcast:
            if (T >= 4.15f) Answer = true;
            if (T >= 10.75f) To(EBeat::Radio);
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

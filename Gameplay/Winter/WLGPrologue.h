#pragma once

// Presentation-independent, one beat per tick. No objective can be accepted
// twice by holding E. Distances and line of sight come from the live world.
struct FWLGPrologue
{
    enum class EBeat { Loft, Warm, Basket, Splinter, Desk, Broadcast, Radio, Door, Opening,
                       Crossing, ReturnLook, Notice, Shirt, Net, Equipped, Free };
    enum class ELine { None, Cold, Empty, Warn, Here, Logs, Found, Bought };
    struct FInput
    {
        bool Use = false, Near = false, Outside = false, Looking = false;
    };
    EBeat Beat = EBeat::Loft;
    float T = 0.f, Focus = 0.f, Live = 0.f;
    bool Held = false, Answer = false, HasRadio = false, HasNet = false;

    bool Inside() const { return Beat <= EBeat::Crossing; }
    bool Active() const { return Beat != EBeat::Free; }
    bool VisibleRack() const { return Beat >= EBeat::Notice || (Beat == EBeat::ReturnLook && T >= 3.65f); }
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
        case EBeat::Shirt:
            if (T < 2.45f) return ELine::Found;
            if (T >= 2.85f && T < 5.25f) return ELine::Bought;
            break;
        default: break;
        }
        return ELine::None;
    }
    void To(EBeat Next) { Beat = Next; T = Focus = 0.f; }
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
        case EBeat::ReturnLook: if (T >= 4.95f) To(EBeat::Notice); break;
        case EBeat::Notice:
            Focus = Input.Looking ? Focus + D : 0.f;
            if (Focus >= .32f) To(EBeat::Shirt);
            break;
        case EBeat::Shirt: if (Use && T >= 5.25f) To(EBeat::Net); break;
        case EBeat::Net:
            if (Use && T >= .52f) { HasNet = true; To(EBeat::Equipped); }
            break;
        case EBeat::Equipped: if (T > 3.4f) To(EBeat::Free); break;
        case EBeat::Free: break;
        }
    }
};

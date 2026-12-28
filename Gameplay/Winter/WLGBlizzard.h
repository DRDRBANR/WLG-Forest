#pragma once

// Progress is time spent walking, independent of heading and distance to
// the door. A gust can end the walk a little earlier near the terrain edge.
struct FWLGBlizzard
{
    static constexpr double Wander = 78.;
    static constexpr int Taps = 12;
    double Walking=0., Still=0., Charge=0., SinceTap=0.;
    bool Held=false;

    bool Walk(double Dt, double Cm, bool Edge)
    {
        // Ignore capsule settling, controller resets and cutscene placements.
        if (Dt>0. && Cm>Dt*4. && Cm<Dt*450.+4.)
        {
            Walking+=Dt;
            Still=0.;
        }
        else Still+=Dt;
        return Walking>=Wander || (Edge && Walking>=60.);
    }

    void Arm(bool Down)
    {
        Held=Down;
        SinceTap=Charge=0.;
    }

    bool Press(double Dt, bool Down)
    {
        // No keyboard repeat. A pause lets the two halves drift apart again.
        // Only drain the part of this frame outside the grace period.
        const double Over=SinceTap+Dt-.64;
        if (Over>0.)
        {
            Charge-=1.85*(Over<Dt ? Over : Dt);
            if (Charge<0.) Charge=0.;
        }
        SinceTap+=Dt;
        const bool Edge=Down && !Held;
        Held=Down;
        if (Edge)
        {
            SinceTap=0.;
            Charge+=1.;
            if (Charge>Taps) Charge=Taps;
        }
        return Charge>=Taps;
    }
};

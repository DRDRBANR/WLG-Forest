#pragma once

// The player's third knuckle contact is time zero for camera, sound and door.
// Use a rising edge per press. Fast taps can queue, but never stack impacts.
struct FWLGKnock
{
    static constexpr double Strike=.30, Cycle=.60, Hinge=.76, Receive=8.80, End=14.85;
    static constexpr double Starts[]={2.20,4.80,7.70,9.85};
    static constexpr double Durations[]={2.46,2.77,2.03,3.35};
    int Hits=0, Pending=0;
    double Tap=-1., Time=-1., SpeechLead=0.;
    bool Held=false, Prompt=false, Given=false, Done=false;

    bool Playing() const { return Hits==3 && !Done; }
    bool Tapping() const { return Tap>=0.; }
    static double Ease(double A,double B,double T)
    {
        if (T<=A) return 0.;
        if (T>=B) return 1.;
        double F=(T-A)/(B-A);
        return F*F*(3.-2.*F);
    }
    double Raise() const { return Ease(0.,.21,Tap)*(1.-Ease(.39,Cycle,Tap)); }
    double Contact() const { return Ease(.16,Strike,Tap)*(1.-Ease(Strike,.42,Tap)); }
    double Grasp() const { return Ease(Receive-.18,Receive+.04,Time); }
    double Angle() const
    {
        if (!Playing()) return 0.;
        return (68.*Ease(Hinge,2.04,Time)-2.*Ease(2.04,2.4,Time))*(1.-Ease(13.46,14.57,Time));
    }
    int Caption() const
    {
        const double Speech=Time+SpeechLead;
        for (int I=0;I<4;++I)
            if (Speech>=Starts[I] && Speech<Starts[I]+Durations[I]) return I;
        return -1;
    }
    struct FEvents
    {
        int Knock=0, Line=-1;
        bool Open=false, Keys=false, Fade=false, Finish=false;
    };
    void Interrupt()
    {
        const bool Keep=Given;
        *this=FWLGKnock{};
        Done=Given=Keep;
        Held=true;
    }
    FEvents Tick(double Dt,bool InReach,bool Facing,bool Down,bool Pressed,bool Advance=false)
    {
        FEvents Out;
        const bool Edge=!Held && (Down || Pressed);
        Held=Down;
        if (Done) return Out;
        if (Dt>.1) Dt=.1;
        if (Dt<=0.) return Out;
        if (!Playing())
        {
            if (!InReach)
            {
                Tap=-1.; Hits=Pending=0; Prompt=false;
                return Out;
            }
            Prompt=Facing;
            if (Facing && Edge && Hits+Pending<3) ++Pending;
            if (!Tapping() && Pending) Tap=0.;
        }
        if (Tapping())
        {
            const double Before=Tap;
            Tap+=Dt;
            if (Before<Strike && Tap>=Strike)
            {
                --Pending;
                Out.Knock=++Hits;
                if (Playing()) { Time=Tap-Strike; Prompt=false; }
            }
            if (Tap>=Cycle) Tap=Pending ? Tap-Cycle : -1.;
        }
        if (Playing() && !Out.Knock)
        {
            const double Previous=Time;
            const double BeforeSpeech=Time+SpeechLead;
            const int Line=Caption();
            // Only speech moves forward. Keep the door, handoff and
            // camera on the third knock's uninterrupted time base.
            if (Advance && Line>=0) SpeechLead=(Line<3 ? Starts[Line+1] : 13.46)-Time;
            Time+=Dt;
            auto Crossed=[&](double T){return Previous<T && Time>=T;};
            Out.Open=Crossed(Hinge);
            for (int I=0;I<4;++I)
                if (BeforeSpeech<Starts[I] && Time+SpeechLead>=Starts[I]) Out.Line=I;
            if (Crossed(Receive)) Out.Keys=Given=true;
            Out.Fade=Crossed(End-.5);
            if (Time>=End) Out.Finish=Done=true;
        }
        return Out;
    }
};

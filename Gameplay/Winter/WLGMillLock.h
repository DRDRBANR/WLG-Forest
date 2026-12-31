#pragma once

// One timeline for input, Foley and the two flyers. Only the second flyer
// can release the latch. A correct-looking input from Denis is still a gag.
struct FWLGMillLock
{
    enum class EPhase { Idle, Denis, Chat, Done };
    static constexpr double Interval=2., Arrival=4.10, Bonk=5., Unlock=6.70, Finish=7.50;
    static constexpr int OfferAfter=8; // Eight two-second attempts before the handoff.
    static constexpr float MaxStep=.15f;
    static constexpr double Lines[]={2.10,3.04,4.08,5.06};
    EPhase Phase=EPhase::Idle;
    double Time=0., Cycle=0., Axis=0., Turn=0.;
    int Broken=0, ChatBroken=0;
    bool Active() const { return Phase==EPhase::Denis || Phase==EPhase::Chat; }
    bool Offer() const { return Phase==EPhase::Denis && Broken>=OfferAfter; }

    struct FEvents
    {
        bool Start=false, Cancel=false, Snap=false, Offered=false, HandOff=false;
        bool Slap=false, Release=false, End=false;
        int Voice=-1;
    };

    // Preserve completed attempts if the player backs away. Incomplete
    // attempts always restart with an intact pick and a full two seconds.
    void Leave()
    {
        if (Phase==EPhase::Done) return;
        Phase=EPhase::Idle;
        Time=Broken*Interval;
        Cycle=Axis=Turn=0.;
        ChatBroken=0;
    }

    FEvents Tick(double Dt, bool Start, bool Exit, bool Give, double Shift, bool Twist)
    {
        FEvents Out;
        if (Phase==EPhase::Done) return Out;
        if (Phase==EPhase::Idle)
        {
            if (Start) { Phase=EPhase::Denis; Out.Start=true; }
            return Out;
        }
        // Never skip an entire reaction during a shader/streaming hitch.
        if (Dt>MaxStep) Dt=MaxStep;
        if (Dt<0.) Dt=0.;
        if (Phase==EPhase::Denis)
        {
            if (Exit) { Leave(); Out.Cancel=true; return Out; }
            if (Give && Offer())
            {
                Phase=EPhase::Chat;
                Time=Cycle=0.;
                Out.HandOff=true;
                return Out;
            }
            Axis=Clamp(Axis+Shift,-1.,1.);
            // A well placed tool almost turns the cylinder. It slips and
            // springs back as the new tool is inserted after every break.
            double Error=Axis-(Broken%2 ? -.42 : .48);
            double Limit=.4+.6/(1.+8.*Error*Error);
            Turn+=Clamp((Twist ? Limit : 0.)-Turn,-Dt*4.5,Dt*3.2);
            const double Before=Time;
            Time+=Dt;
            for (int I=0;I<4;++I)
                if (Before<Lines[I] && Time>=Lines[I]) Out.Voice=I;
            Cycle=Time-Broken*Interval;
            if (Cycle+1.e-7>=Interval)
            {
                ++Broken;
                Cycle=Clamp(Cycle-Interval,0.,Interval);
                Turn=0.;
                Out.Snap=true;
                Out.Offered=Broken==OfferAfter;
            }
            return Out;
        }
        const double Before=Time;
        Time+=Dt;
        auto Crossed=[&](double Mark){ return Before<Mark && Time>=Mark; };
        if (ChatBroken<2 && Crossed(Interval*(ChatBroken+1)))
        {
            ++ChatBroken;
            Out.Snap=true;
        }
        Out.Slap=Crossed(Bonk);
        Out.Release=Crossed(Unlock);
        if (Time>=Finish) { Phase=EPhase::Done; Out.End=true; }
        return Out;
    }

    int Caption() const
    {
        if (Phase!=EPhase::Denis || Time<Lines[0] || Time>6.48) return -1;
        return Time<Lines[1] ? 0 : Time<Lines[2] ? 1 : Time<Lines[3] ? 2 : 3;
    }
private:
    static double Clamp(double V,double Lo,double Hi) { return V<Lo ? Lo : V>Hi ? Hi : V; }
};

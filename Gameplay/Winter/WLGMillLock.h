#pragma once

// One mechanical timeline for input, Foley and the two flyers. Only the second flyer
// can release the latch. A correct-looking input from Denis is still a gag.
struct FWLGMillLock
{
    enum class EPhase { Idle, Denis, Chat, Done };
    static constexpr double Interval=2.;
    // Denis keeps his two-second cadence. The Chatter gets quicker with
    // each fresh pick. Audio, pose and badge all read the same five marks.
    static constexpr double Snaps[]={1.68,2.95,4.07,5.08,6.00};
    static constexpr int Tries=sizeof(Snaps)/sizeof(Snaps[0]);
    static constexpr double LastSnap=Snaps[Tries-1], Arrival=LastSnap+.10,
                            Bonk=LastSnap+1., TakeOver=Bonk+.72,
                            Unlock=Bonk+1.70, Finish=Unlock+1.04;
    static constexpr int OfferAfter=8; // Eight two-second attempts before the handoff.
    static constexpr float MaxStep=.15f;
    static constexpr double Lines[]={2.10,3.04,4.08,5.06};
    EPhase Phase=EPhase::Idle;
    double Time=0., Cycle=0., Axis=0., Turn=0.;
    int Broken=0, ChatBroken=0;
    // The four protests can be advanced without moving the mechanism or
    // the camera. Cancelling an attempt must not rewind the voice track.
    double SpeechTime=0.;
    int CurrentVoice=-1;
    bool Active() const { return Phase==EPhase::Denis || Phase==EPhase::Chat; }
    bool Offer() const { return Phase==EPhase::Denis && Broken>=OfferAfter; }

    double SinceSnap() const { return ChatBroken ? Time-Snaps[ChatBroken-1] : -1.; }
    int Attempt() const { return ChatBroken<Tries ? ChatBroken+1 : Tries; }
    int ShownAttempt() const
    {
        return ChatBroken && SinceSnap()<.28 ? ChatBroken : Attempt();
    }
    bool HelperInFrame() const { return Time>=Arrival+.44; }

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
        CurrentVoice=-1;
        Time=Broken*Interval;
        Cycle=Axis=Turn=0.;
        ChatBroken=0;
    }

    FEvents Tick(double Dt, bool Start, bool Exit, bool Give, double Shift, bool Twist, bool Advance=false)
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
            Time+=Dt;
            const double BeforeSpeech=SpeechTime;
            if (Advance && Caption()>=0)
            {
                if (CurrentVoice==3) CurrentVoice=-1;
                else SpeechTime=Lines[CurrentVoice+1];
            }
            else SpeechTime+=Dt;
            for (int I=0;I<4;++I)
                if (BeforeSpeech<Lines[I] && SpeechTime>=Lines[I]) CurrentVoice=Out.Voice=I;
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
        if (ChatBroken<Tries && Crossed(Snaps[ChatBroken]))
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
        return Phase==EPhase::Denis && SpeechTime<=6.48 ? CurrentVoice : -1;
    }
private:
    static double Clamp(double V,double Lo,double Hi) { return V<Lo ? Lo : V>Hi ? Hi : V; }
};

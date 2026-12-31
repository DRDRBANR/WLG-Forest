#pragma once

// Time is relative to the grille clearing its last stop. The same marks
// drive the actors, the cargo, the particles and the single story handoff.
struct FWLGRaidBeat
{
    static constexpr double Flip=5.35, Lift=6.15, Loaded=Lift+1.72;
    static constexpr double Call=8.15, Hold=9.88, Spell=11.85;
    static constexpr double First=14.84, Second=15.23, Takeoff=16.05;
    static constexpr double Impact=20.95, Recover=21.52, End=23.;
    static constexpr double Starts[]={Flip,Call,Hold,Spell};
    static constexpr double Stops[]={6.73,9.78,11.74,13.83};
    double Time=0., SpeechLead=0.;
    bool Started=false, Done=false;

    bool Active() const { return Started && !Done; }
    bool Start(bool Open)
    {
        if (!Open || Started) return false;
        Started=true;
        return true;
    }
    static double Unit(double A,double B,double T)
    {
        return T<=A ? 0. : T>=B ? 1. : (T-A)/(B-A);
    }
    static double Ease(double A,double B,double T)
    {
        const double U=Unit(A,B,T);
        return U*U*(3.-2.*U);
    }
    // A short acceleration, free flight, then snow ploughs up under the skids.
    double Distance() const
    {
        const double U=Unit(Takeoff,Impact,Time);
        return U<.16 ? U*U/(.32*.92) : (U-.08)/.92;
    }
    double Rise() const
    {
        const double U=Unit(Takeoff,Impact,Time);
        return 4.*U*(1.-U);
    }
    int Caption() const
    {
        const double Speech=Time+SpeechLead;
        for (int I=0;I<4;++I)
            if (Speech>=Starts[I] && Speech<Stops[I]) return I;
        return -1;
    }
    struct FEvents
    {
        bool Timber=false, Rack=false, OrangeA=false, OrangeB=false;
        bool Fly=false, Land=false, Place=false, Storm=false;
        int Line=-1;
    };
    FEvents Tick(double Dt,bool Advance=false)
    {
        if (!Active() || Dt<=0.) return {};
        const double Before=Time;
        const double BeforeSpeech=Time+SpeechLead;
        const int Current=Caption();
        if (Advance && Current>=0)
            SpeechLead=(Current<3 ? Starts[Current+1] : Stops[3])-Time;
        Time+=Dt>.1 ? .1 : Dt;
        int Line=-1;
        for (int I=0;I<4;++I)
            if (BeforeSpeech<Starts[I] && Time+SpeechLead>=Starts[I]) Line=I;
        auto Pass=[&](double Mark){ return Before<Mark && Time>=Mark; };
        Done=Time>=End;
        return {Pass(Lift),Pass(Loaded),Pass(First),Pass(Second),Pass(Takeoff),Pass(Impact),Pass(Recover),Done,Line};
    }
};

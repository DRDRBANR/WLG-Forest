#pragma once

// Progress is time spent walking, independent of heading and distance to
// the door. A gust can end the walk a little earlier near the terrain edge.
struct FWLGBlizzard
{
    static constexpr double Wander = 78.;
    static constexpr int Taps = 12;
    static constexpr int CallForHelp=4;
    static constexpr double FreezeTime=5.45, Stuck=.65, Reach=1.48, Heave=.54, Clear=1.22;
    static constexpr double Grace=.62, JointTaps=9.;
    double Walking=0., Still=0., Charge=0., SinceTap=0.;
    double Age=0., Cold=0., Assist=0., Strain=0., Broken=0.;
    double Joint=0., Warmth=0.;
    int Attempts=0;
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
        Attempts=0;
        Joint=Warmth=0.;
        SinceTap=Charge=Age=Cold=Assist=Strain=Broken=0.;
    }

    double Frost() const
    {
        if (Cold<=1.05) return 0.;
        if (Cold>=FreezeTime) return 1.-.49*Warmth;
        const double U=(Cold-1.05)/(FreezeTime-1.05);
        return U*U*(3.-2.*U);
    }

    bool Press(double Dt, bool Down)
    {
        if (Dt<=0.) return Broken>=Clear;
        Age+=Dt;
        SinceTap+=Dt;
        const bool Edge=Down && !Held;
        Held=Down;
        if (Broken>0.)
        {
            Broken+=Dt;
            return Broken>=Clear;
        }

        // Expire only the portion of a frame past the grace period, even if
        // the next strike arrives on this frame. Holding E still lets ice grow.
        const double Late=SinceTap-Grace;
        const double Idle=Late<=0. ? 0. : Late<Dt ? Late : Dt;
        const bool Ready=Assist>=Reach;
        if (Attempts>0) Cold+=Dt;
        if (Edge)
        {
            ++Attempts;
            SinceTap=0.;
        }
        if (Attempts>=CallForHelp && Cold>=FreezeTime+Stuck) Assist+=Dt;

        if (!Ready)
        {
            // Let the player almost succeed, then gradually take away travel
            // and progress. No early input carries into the joint effort.
            const double Limit=10.8-7.8*Frost();
            Charge-=Idle*1.85;
            if (Charge<0.) Charge=0.;
            if (Edge) Charge+=1.75;
            if (Charge>Limit) Charge=Limit;
            return false;
        }

        // The helpers hold their places. Only fresh strikes add pressure.
        Joint-=Idle*3.8;
        if (Joint<0.) Joint=0.;
        if (Edge) Joint+=1.;
        if (Joint>JointTaps) Joint=JointTaps;
        if (Joint>0. || Charge>3.) Charge=3.+Joint;

        // The moving ice front lags each tap. On a pause even partly open
        // cracks seal again and the same helpers are ready for a new attempt.
        const double Target=Joint/JointTaps;
        Warmth+=(Target-Warmth)*Dt/(Dt+.13);
        if (Joint==0. && Warmth<.001) Warmth=0.;
        const double Crack=Joint<=4. ? 0. : Joint>=8. ? Heave : Heave*(Joint-4.)*.25;
        if (Strain<Crack)
        {
            Strain+=Dt;
            if (Strain>Crack) Strain=Crack;
        }
        else Strain=Crack;

        // A final downstroke has to break the crust. Time can finish only
        // the release animation, including the click and the falling shards.
        if (Edge && Joint>=JointTaps && Strain>=Heave)
            Broken=Dt;
        return false;
    }
};

#pragma once

// Centimetres, seconds. Integrate the two acceleration ramps analytically:
// a hitch must not change the stopping point or the timing of the cut.
struct FWLGSledRun
{
    static constexpr double Takeoff = .18;
    static constexpr double Landing = .98;
    static constexpr double Launch = 1.18;
    static constexpr double Rise = 2.45;
    static constexpr double Coast = 4.97;
    static constexpr double Brake = 2.;
    static constexpr double Stop = Launch + Rise + Coast + Brake;
    static constexpr double End = Stop + 1.86;
    static constexpr double Breakaway = 1050.;
    double Time = 0., Air = -1., Slope = 0.;
    bool Assisted = false;
    static double Unit(double X) { return X<=0. ? 0. : X>=1. ? 1. : X; }
    static double Smooth(double X) { X=Unit(X); return X*X*(3.-2.*X); }
    static double Integral(double X) { X=Unit(X); return X*X*X*(1.-.5*X); }
    double Leap() const { return Assisted ? 1. : Unit((Time-Takeoff)/(Landing-Takeoff)); }
    // Keep the running stride through the apex. Reach for the seat on descent.
    double Tuck() const { return Smooth((Leap()-.67)/.33); }
    double Height() const
    {
        const double U=Leap();
        return .5*980.*(Landing-Takeoff)*(Landing-Takeoff)*U*(1.-U);
    }
    double Settle() const
    {
        if (Assisted) return 0.;
        const double U=Unit((Time-Landing)/.30);
        return 16.*U*U*(1.-U)*(1.-U);
    }
    double Stand() const { return Smooth((Time-Stop-.12)/.62); }
    double SideStep() const { return Smooth((Time-Stop-.55)/.85); }
    double Turn() const { return Smooth((SideStep()-.12)/.88); }
    double StepDown() const { return Smooth((SideStep()-.18)/.82); }
    double FirstPerson() const { return Smooth((Time-Stop-.96)/.82); }
    double Speed() const { return Smooth((Time-Launch)/Rise)-Smooth((Time-Stop+Brake)/Brake); }
    double Progress() const
    {
        const double T=Time-Launch;
        const double Cruise=T>Rise ? T-Rise : 0.;
        return Unit((Rise*Integral(T/Rise)+Cruise-Brake*Integral((Cruise-Coast)/Brake))/
                    (.5*(Rise+Brake)+Coast));
    }
    bool Advance(double Dt, double Gap)
    {
        if (!(Dt>0.) || Time>=End) return false;
        Dt=Dt>.1 ? .1 : Dt;
        Time+=Dt;
        if (Time>End) Time=End;
        if (Air>=0.) { Air+=Dt; return false; }
        // Only a real gap after acceleration counts. The rescue can initially
        // put the ducks a long way behind the parked sled.
        if (Progress()>.24 && Gap>=Breakaway) { Air=0.; return true; }
        return false;
    }
};

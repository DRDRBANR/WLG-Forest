#pragma once
#include <cmath>

// Centimetres, seconds. One step is half a cycle. The same stride drives
// prints, camera and the first person arms, including the new sprint range.
struct FWLGGait
{
    static double Unit(double V) { return V<0. ? 0. : V>1. ? 1. : V; }
    static double Stride(double Speed)
    {
        return 64.+23.*Unit((Speed-155.)/145.)+22.*Unit((Speed-300.)/80.);
    }

    double Step=.5, Weight=0., Running=0., Drop=0., Landing=0.;
    double Up=0., Side=0., Fore=0., Effort=0., Rest=0.;
    bool Air=false, Winded=false;

    // Returns the strength of a new exhalation. A held key against a wall
    // can't build up effort. Falling, teleporting and rides aren't footsteps.
    double Advance(double Dt, double Distance, double VerticalSpeed, bool Ground, bool Outside)
    {
        const double Speed=Distance/Dt;
        const double Pace=Ground ? Unit((Speed-3.)/135.) : 0.;
        const double Run=Ground ? Unit((Speed-178.)/190.) : 0.;
        if (Ground)
        {
            if (Air)
            {
                Landing=Unit((-Drop-105.)/255.);
                Step=.0;
            }
            Step=std::fmod(Step+Distance/Stride(Speed),2.);
        }
        else
        {
            if (!Air) Drop=0.;
            if (VerticalSpeed<Drop) Drop=VerticalSpeed;
        }
        Air=!Ground;
        const double Ease=1.-std::exp(-13.*Dt);
        Weight+=(Pace-Weight)*Ease;
        Running+=(Run-Running)*Ease;
        const double A=3.141592653589793*Step;
        const double Lift=-std::cos(2.*A)*(1.65+Running*.85)*Weight;
        const double Jump=Ground ? 0. : -1.6*Unit(VerticalSpeed/360.)+.65*Unit(-VerticalSpeed/300.);
        const double Soft=1.-std::exp(-30.*Dt);
        Up+=(Lift+Jump-5.3*Landing-Up)*Soft;
        Side+=(std::cos(A)*Weight*(1.22+.48*Running)-Side)*Soft;
        Fore+=(-.58*std::sin(2.*A)*Weight+.85*Running-Fore)*Soft;
        Landing*=std::exp(-11.*Dt);
        if (!Outside)
        {
            Effort=Rest=0.;
            Winded=false;
            return 0.;
        }
        if (Run>.48)
        {
            Effort+=Dt*.65;
            if (Effort>1.) Effort=1.;
            if (Effort>=.52) Winded=true;
            Rest=.08;
        }
        else if (Ground)
        {
            Effort-=Dt*(Winded ? .16 : .55);
            if (Effort<=0.) { Effort=0.; Winded=false; }
            Rest-=Dt;
            if (Winded && Rest<=0. && Speed<215.)
            {
                Rest=1.92-.76*Effort;
                return .4+.6*Effort;
            }
        }
        return 0.;
    }
};

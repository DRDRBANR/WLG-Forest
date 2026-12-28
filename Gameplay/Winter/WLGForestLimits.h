#pragma once

// Centimetres. L_Story uses the rectangular snow mesh in Tools/boreal.py.
// Use its live bounds if loaded, including any translation of the terrain.
struct FWLGForestLimits
{
    double MinX=-19200., MaxX=19200., MinY=-16000., MaxY=16000.;

    static bool Follows(double DistanceSquared, bool Moving)
    {
        const double Width=Moving ? 1050. : 850.;
        return DistanceSquared<=Width*Width;
    }

    // Signed distances along the road, in cm. Leave room for both the
    // runners and the capsule, even when the parking target is far ahead.
    static double Brake(double Advance, double ToPlayer, double SideSquared)
    {
        if (Advance*ToPlayer<=0. || SideSquared>145.*145.) return Advance;
        const double Gap=(ToPlayer>0. ? ToPlayer : -ToPlayer)-215.;
        if (Gap<=0.) return 0.;
        if (Gap>=175.) return Advance;
        const double Step=Advance*(Gap/175.);
        return Step>Gap ? Gap : Step<-Gap ? -Gap : Step;
    }

    bool AtEdge(double X, double Y, double MarginMetres) const
    {
        if (MarginMetres<=0.) return false;
        const double Pad=100.*(MarginMetres<3. ? 3. : MarginMetres);
        return X<=MinX+Pad || X>=MaxX-Pad || Y<=MinY+Pad || Y>=MaxY-Pad;
    }

    // Extend the horizontal road-to-player vector by the same distance
    // again. Crossing any side means the player has covered half the way.
    bool HalfwayToEdge(double X, double Y, double RoadX, double RoadY) const
    {
        const double AheadX=X+(X-RoadX), AheadY=Y+(Y-RoadY);
        return AheadX<=MinX || AheadX>=MaxX || AheadY<=MinY || AheadY>=MaxY;
    }
};

// Distances are measured between the runners and Denis, in centimetres.
// A stopped team waits for a new leg. When moving, approach a smaller
// radius, shedding speed over the final metre without reversing.
struct FWLGTowPace
{
    double Speed=0.;
    int Direction=0;

    double Step(double Gap,double Dt)
    {
        if (Dt<=0.) return 0.;
        if (!Direction && (Gap>610. || Gap< -610.))
            Direction=Gap<0. ? -1 : 1;
        if (!Direction) return 0.;
        const double Left=Direction*Gap-370.;
        if (Left<=1.) { *this={}; return 0.; }
        const double Target=Left>200. ? 665. : 3.325*Left;
        const double Accel=Target>Speed ? 820. : 1300.;
        const double Change=Target-Speed;
        Speed+=Change>Accel*Dt ? Accel*Dt : Change< -Accel*Dt ? -Accel*Dt : Change;
        return Direction*(Speed*Dt>Left ? Left : Speed*Dt);
    }
};

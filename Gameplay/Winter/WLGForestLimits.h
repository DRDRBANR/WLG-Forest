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

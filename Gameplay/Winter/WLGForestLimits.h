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

    bool AtEdge(double X, double Y, double MarginMetres) const
    {
        if (MarginMetres<=0.) return false;
        const double Pad=100.*(MarginMetres<3. ? 3. : MarginMetres);
        return X<=MinX+Pad || X>=MaxX-Pad || Y<=MinY+Pad || Y>=MaxY-Pad;
    }
};

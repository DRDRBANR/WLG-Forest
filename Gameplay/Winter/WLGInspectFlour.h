#pragma once

#include <algorithm>
#include <cmath>

struct FWLGInspectFlour
{
    // Local degrees relative to the front. Blend the whole pose with the shelf pose.
    double Yaw = 0., Pitch = 0., Blend = 0.;

    bool Active() const { return Holding || Travel > 0.; }

    void Reset()
    {
        Holding = false;
        Travel = Blend = Yaw = Pitch = RestYaw = Still = 0.;
        // Keep the sampled E state so a held key cannot pick the bag up again.
    }

    // Sample every frame, including when another interaction owns the controls.
    void Tick(double dt, bool canInteract, bool nearAndAimed, bool useDown,
              bool cancelDown, double dx, double dy)
    {
        const bool pressed = useDown && !WasDown;
        WasDown = useDown;
        if (!Active())
        {
            if (!canInteract || !nearAndAimed || !pressed || cancelDown) return;
            Holding = true;
        }
        else if (!canInteract || cancelDown || pressed)
            Holding = false;

        const double step = dt > 0. ? dt : 0.;
        Travel += (Holding ? step : -step) / .30;
        if (Travel < 1.e-7) Travel = 0.;
        if (Travel > 1. - 1.e-7) Travel = 1.;
        Blend = Smooth(Travel);
        if (!Holding)
        {
            if (Travel == 0.) Reset();
            return;
        }

        if (dx != 0. || dy != 0.)
        {
            // Mouse deltas already cover this frame. A 300 px drag turns the bag over.
            Yaw = std::remainder(Yaw + .6 * dx, 360.);
            Pitch = std::clamp(Pitch + .35 * dy, -25., 25.);
            RestYaw = Yaw;
            Still = 0.;
        }
        else if (Still < .32)
        {
            Still += step;
            const double face = std::round(RestYaw / 180.) * 180.;
            if (Still > .10 && std::abs(face - RestYaw) <= 16.)
            {
                const double t = std::clamp((Still - .10) / .22, 0., 1.);
                Yaw = RestYaw + (face - RestYaw) * Smooth(t);
            }
        }
    }

private:
    static double Smooth(double t) { return t * t * (3. - 2. * t); }
    bool Holding = false, WasDown = false;
    double Travel = 0., RestYaw = 0., Still = 0.;
};

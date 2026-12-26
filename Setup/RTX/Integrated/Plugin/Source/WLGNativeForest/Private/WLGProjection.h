#pragma once
#include "WLGForestABI.h"
#include <cmath>

namespace WLGProjection
{
    // WLG uses centimetres (+Z up), NVIDIA uses metres (+Y up) above terrain minimum.
    template<typename Vec>
    inline void Basis(float (&Out)[3], const Vec& V)
    {
        Out[0] = float(V.X);
        Out[1] = float(V.Z);
        Out[2] = float(V.Y);
    }

    template<typename Vec>
    inline bool Camera(WLGFrame& Frame, const Vec& Eye, const Vec& Forward, const Vec& Up,
                       double Floor, double XScale, double YScale)
    {
        if (!Frame.width || !Frame.height || !(XScale > 0) || !(YScale > 0) ||
            !std::isfinite(Floor) || !std::isfinite(XScale) || !std::isfinite(YScale)) return false;
        // An asymmetric lens or a stretched viewport would break occlusion against the cabin.
        if (std::abs(XScale * Frame.width - YScale * Frame.height) > 2.0 * (XScale + YScale)) return false;
        Frame.eye[0] = float(Eye.X * .01);
        Frame.eye[1] = float(Eye.Z * .01 - Floor);
        Frame.eye[2] = float(Eye.Y * .01);
        Basis(Frame.forward, Forward);
        Basis(Frame.up, Up);
        Frame.fovY = float(114.59155902616465 * std::atan(1.0 / YScale));
        return Frame.fovY > 1.f && Frame.fovY < 175.f;
    }
}

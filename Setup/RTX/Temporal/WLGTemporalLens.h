#pragma once
#include <cmath>
#include <stdint.h>

// Shared by UE and the isolated WLGRenderer v2. Both sides use one sample
// per pixel. UE's view matrix moves the projected point, so the primary
// ray must move in the opposite direction. DXR image Y points down.
struct WLGTemporalLens
{
    float scaleX, scaleY, shiftX, shiftY;
};
static_assert(sizeof(WLGTemporalLens) == 16);

namespace WLGTemporal
{
inline bool Valid(const WLGTemporalLens& lens, uint32_t width, uint32_t height)
{
    return width && height && lens.scaleX > 0.f && lens.scaleY > 0.f &&
           std::isfinite(lens.scaleX) && std::isfinite(lens.scaleY) &&
           std::abs(lens.shiftX * width) <= 4.f && std::abs(lens.shiftY * height) <= 4.f;
}

inline bool SetLens(WLGTemporalLens& lens, uint32_t width, uint32_t height,
                    double sx, double sy, double px, double py, double jitterX, double jitterY)
{
    // Continue rejecting lens shifts and asymmetric projections unrelated
    // to temporal sampling. Never infer the sample sequence from frame rate.
    if (!(std::abs(px - jitterX) < 1.e-6 && std::abs(py - jitterY) < 1.e-6))
        return false;
    lens = {float(sx), float(sy), float(-jitterX), float(jitterY)};
    return Valid(lens, width, height);
}

template<class Matrix>
inline Matrix RayProjection(Matrix projection, const WLGTemporalLens& lens)
{
    // GLM RH_ZO, column-major, w = -z. Use the actual UE lens even when
    // ViewRect got rounded by the primary resolution fraction.
    projection[0][0] = lens.scaleX;
    projection[1][1] = -lens.scaleY;
    projection[2][0] = lens.shiftX;
    projection[2][1] = lens.shiftY;
    return projection;
}
}

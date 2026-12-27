#include "WLGTemporalLens.h"
#include <glm/glm.hpp>
#include <glm/ext/matrix_clip_space.hpp>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
#include <limits>

namespace
{
void Check(bool ok, const char* message)
{
    if (!ok)
    {
        std::fprintf(stderr, "Temporal lens test failed: %s\n", message);
        std::exit(EXIT_FAILURE);
    }
}

void RoundTrip(uint32_t width, uint32_t height, double cameraAspect, glm::dvec2 sample)
{
    const glm::dvec2 size(width, height);
    const double fov = glm::radians(62.0);
    const double sy = 1.0 / std::tan(fov * 0.5);
    const double sx = sy / cameraAspect;
    const glm::dvec2 jitter = sample * glm::dvec2(2, -2) / size;
    WLGTemporalLens lens{};
    Check(WLGTemporal::SetLens(lens, width, height, sx, sy, jitter.x, jitter.y, jitter.x, jitter.y),
          "valid UE projection rejected");
    Check(lens.shiftX == float(-jitter.x) && lens.shiftY == float(jitter.y), "wrong jitter signs");

    // The sample builds its lens from the rounded buffer. UE retains the original aspect.
    constexpr double nearM = 0.1, farM = 2000.0;
    auto projection = glm::perspectiveRH_ZO(fov, size.x / size.y, nearM, farM);
    projection[1][1] *= -1.0;
    const auto inverse = glm::inverse(WLGTemporal::RayProjection(projection, lens));
    for (double x : {0.5, std::floor(width * 0.5) + 0.5, width - 0.5})
    for (double y : {0.5, std::floor(height * 0.5) + 0.5, height - 0.5})
    {
        const glm::dvec2 pixel(x, y);
        const auto ndc = 2.0 * pixel / size - 1.0;
        // Match DXR makeCameraRay, then independently project the ray with UE's Y-up convention.
        auto unproject = [&](double z) {
            const auto h = inverse * glm::dvec4(ndc, z, 1.0);
            return glm::dvec3(h) / h.w;
        };
        const auto front = unproject(0.0);
        const auto back = unproject(1.0);
        const auto ray = glm::normalize(back - front);
        const auto ueClip = glm::dvec2(sx * ray.x, sy * ray.y) / -ray.z + jitter;
        const auto projected = glm::dvec2(1.0 + ueClip.x, 1.0 - ueClip.y) * 0.5 * size;
        Check(ray.z < 0 && glm::distance(projected, pixel) < 0.0003, "ray missed UE pixel center");

        // WLGResolve converts Euclidean hit distance in metres to forward depth in centimetres.
        const glm::dvec2 plane((ndc.x - jitter.x) / sx, (ndc.y + jitter.y) / sy);
        auto forwardCM = [&](double distance) {
            return 100.0 * distance / std::sqrt(1.0 + glm::dot(plane, plane));
        };
        const double n = nearM * 100.0, f = farM * 100.0;
        auto reversedZ = [&](double distance) {
            return n / (n - f) + (n * f / (f - n)) / forwardCM(distance);
        };
        Check(std::abs(reversedZ(glm::length(front)) - 1.0) < 1.e-6, "near plane depth");
        Check(std::abs(reversedZ(glm::length(back))) < 1.e-10, "far plane depth");
        Check(reversedZ(glm::length(front) * 0.99) > 1.0 && reversedZ(glm::length(back) * 1.01) < 0.0,
              "out-of-range hits must be clipped");
        Check(std::abs(n / forwardCM(37.0) - n / (-ray.z * 3700.0)) < 1.e-8, "infinite reversed Z");
    }
}
}

int main()
{
    for (auto sample : {glm::dvec2(0), glm::dvec2(-0.49, 0.38), glm::dvec2(0.42, -0.24),
                        glm::dvec2(0.25, 0.125), glm::dvec2(-0.125, -0.25)})
    {
        RoundTrip(1920, 1080, 16.0 / 9.0, sample);
        RoundTrip(1287, 724, 16.0 / 9.0, sample); // 67% of 1920x1080, rounded up
        RoundTrip(3440, 1440, 3440.0 / 1440.0, sample);
        RoundTrip(719, 1279, 9.0 / 16.0, sample);
    }

    WLGTemporalLens lens{};
    const auto nan = std::numeric_limits<double>::quiet_NaN();
    Check(!WLGTemporal::SetLens(lens, 1280, 720, 1, 1, 0.001, 0, 0, 0), "asymmetric X");
    Check(!WLGTemporal::SetLens(lens, 1280, 720, 1, 1, 0, -0.001, 0, 0), "asymmetric Y");
    Check(!WLGTemporal::SetLens(lens, 1280, 720, nan, 1, 0, 0, 0, 0), "NaN scale");
    Check(!WLGTemporal::SetLens(lens, 1280, 720, 1, 1, 0, nan, 0, nan), "NaN jitter");
    Check(!WLGTemporal::SetLens(lens, 1280, 720, 1, 1, 0.1, 0, 0.1, 0), "excessive jitter");
    Check(!WLGTemporal::SetLens(lens, 0, 720, 1, 1, 0, 0, 0, 0), "empty viewport");
}

#pragma once
// Shared Win64 wire data. Directions point towards the source, Y up. Positions
// are in metres relative to the same terrain datum as WLGFrame::eye.
struct WLGForestLight
{
    float moon[4];         // xyz, light mode
    float moonColor[4];    // linear lux RGB, indirect multiplier
    float sky[4];          // calibrated sky RGB, snow multiplier
    float lamp[8][4];      // xyz, radius (zero terminates the list)
    float lampColor[8][4]; // linear candela RGB. Slot 0.w carries 1 - needle saturation, even if unlit.
};
static_assert(sizeof(WLGForestLight) == 304, "WLG light ABI mismatch");

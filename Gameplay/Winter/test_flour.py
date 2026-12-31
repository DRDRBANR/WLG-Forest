"""Check both sides of the flour packet and the actual inspection controls."""
from pathlib import Path
import runpy
import shutil
import struct
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


class FlourTest(unittest.TestCase):
    def test_art_and_integration(self):
        image = ROOT/"Design/Exports/LS_Apartment/Art/Flour.png"
        width, height = struct.unpack_from(">II", image.read_bytes(), 16)
        self.assertEqual(width * 2, height * 3)
        sources = runpy.run_path(str(ROOT/"Setup/RTX/Temporal/temporal_patch.py"))
        for header in ("WLGFlourBag.h", "WLGInspectFlour.h"):
            self.assertIn(header, sources["WINTER_HEADERS"])
        self.assertIn("Art/Flour.png", (ROOT/"Setup/Windows/Contest/package_player.py").read_text("utf-8"))
        entry = (HERE/"WLGEntrance.h").read_text("utf-8")
        self.assertLess(entry.index("Loft.Flour.Tick"), entry.index("Sofa(PC,Pawn,Local,Use,Dt)"))
        self.assertIn("Flow.Held=SofaUse=Use", entry)
        self.assertIn("WasLooking && !Inspecting()) Unlock()", entry)

    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_controls(self):
        run = runpy.run_path(str(HERE/"test_hands.py"))["run_cpp"]
        output = run('#include "' + (HERE/'WLGInspectFlour.h').as_posix() + '"\n' + r"""
#include <cstdio>
#include <cstdlib>

#define REQUIRE(expr) do { if (!(expr)) { \
    std::fprintf(stderr, "Line %d failed: %s\n", __LINE__, #expr); std::exit(1); \
} } while (false)

static bool Close(double a, double b) { return std::abs(a - b) < 1.e-7; }

static void AtRest(const FWLGInspectFlour& bag)
{
    REQUIRE(!bag.Active());
    REQUIRE(bag.Blend == 0. && bag.Yaw == 0. && bag.Pitch == 0.);
}

static void Cycle(int fps, int exitMode)
{
    FWLGInspectFlour bag;
    const double dt = 1.f / static_cast<float>(fps);
    const int frames = (3 * fps + 9) / 10;

    // Holding E across a change of focus or permission is not a new press.
    bag.Tick(dt, false, true, true, false, 40., 20.);
    bag.Tick(dt, true, true, true, false, 40., 20.);
    AtRest(bag);
    bag.Tick(dt, true, true, false, false, 0., 0.);
    bag.Tick(dt, true, false, true, false, 0., 0.);
    bag.Tick(dt, true, true, true, false, 0., 0.);
    AtRest(bag);
    bag.Tick(dt, true, true, false, false, 0., 0.);

    for (int i = 1; i <= fps; ++i)
    {
        const double prev = bag.Blend;
        bag.Tick(dt, true, i == 1, true, false, 300. / fps, 10. / fps);
        REQUIRE(bag.Active() && prev <= bag.Blend && bag.Blend <= 1.);
        REQUIRE((bag.Blend == 1.) == (i >= frames));
    }
    REQUIRE(Close(std::abs(bag.Yaw), 180.) && Close(bag.Pitch, 3.5));
    bag.Tick(dt, true, false, false, false, 0., 0.);
    const double angle = bag.Yaw;
    for (int i = 1; i <= frames; ++i)
    {
        const double prev = bag.Blend;
        // E, cancel (Esc/RMB), or loss of control for just one frame.
        // Trying E again during the return must not interrupt or queue a pickup.
        bag.Tick(dt, exitMode != 2 || i > 1, true, exitMode == 0 || i > 1,
                 exitMode == 1 && i == 1, -60., -100.);
        REQUIRE(bag.Blend >= 0. && bag.Blend < prev);
        REQUIRE(bag.Active() == (i < frames));
        if (bag.Active()) REQUIRE(bag.Yaw == angle && Close(bag.Pitch, 3.5));
    }
    bag.Tick(dt, true, true, true, false, 0., 0.);
    AtRest(bag);
    bag.Tick(dt, true, true, false, false, 0., 0.);
    bag.Tick(dt, true, true, true, false, 0., 0.);
    REQUIRE(bag.Active() && bag.Yaw == 0.);
    bag.Reset();
    bag.Tick(dt, true, true, true, false, 0., 0.);
    AtRest(bag);
}

static void Turn(int fps, double pixels, double expected)
{
    FWLGInspectFlour bag;
    const double dt = 1. / fps;
    bag.Tick(.30, true, true, true, false, 0., 0.);
    for (int i = 0; i < fps; ++i)
        bag.Tick(dt, true, false, false, false, pixels / fps, 100. / fps);
    REQUIRE(bag.Pitch == 25.);
    const double stop = std::remainder(pixels * .6, 360.);
    REQUIRE(Close(bag.Yaw, stop));
    bag.Tick(.09, true, false, false, false, 0., 0.);
    REQUIRE(Close(bag.Yaw, stop));
    bag.Tick(.12, true, false, false, false, 0., 0.);
    REQUIRE(Close(bag.Yaw, (stop + expected) * .5));
    for (int i = 0; i < fps; ++i)
        bag.Tick(dt, true, false, false, false, 0., 0.);
    REQUIRE(Close(bag.Yaw, expected));
    bag.Tick(dt, true, false, false, false, 2405., -500.);
    REQUIRE(Close(bag.Yaw, std::remainder(expected + 3., 360.)));
    REQUIRE(bag.Pitch == -25.);
}

int main()
{
    for (int fps : {15, 24, 30, 60, 90, 120, 144, 240})
    {
        for (int mode = 0; mode < 3; ++mode) Cycle(fps, mode);
        for (double sign : {-1., 1.})
        {
            Turn(fps, sign * 20., 0.);
            Turn(fps, sign * 150., sign * 90.);
            Turn(fps, sign * 280., sign * 180.);
            Turn(fps, sign * 320., -sign * 180.);
        }
        std::printf("PASS %d fps\n", fps);
    }
    FWLGInspectFlour bag;
    bag.Tick(.1, true, true, true, true, 0., 0.);
    bag.Tick(.1, true, true, true, false, 0., 0.);
    AtRest(bag);
    bag.Tick(0., true, true, false, false, 0., 0.);
    bag.Tick(0., true, true, true, false, 20., 10.);
    REQUIRE(bag.Active() && bag.Blend == 0. && Close(bag.Yaw, 12.));
    bag.Tick(0., false, false, false, false, 0., 0.);
    AtRest(bag);
    bag.Tick(.15, true, true, true, false, 280., 0.);
    REQUIRE(Close(bag.Blend, .5));
    bag.Tick(.12, true, false, false, false, 0., 0.);
    const double partial = bag.Yaw;
    REQUIRE(partial > 168. && partial < 180.);
    bag.Tick(.01, true, false, false, false, -100., 0.);
    REQUIRE(Close(bag.Yaw, partial - 60.));
    // At 0.28 s into the lift, 0.13 s of return leaves 0.15 s of travel.
    bag.Tick(.13, true, false, false, true, 0., 0.);
    REQUIRE(bag.Active() && Close(bag.Blend, .5));
    bag.Tick(.15, true, true, false, false, 0., 0.);
    AtRest(bag);
    std::puts("PASS simultaneous input, zero time, interrupted snap and partial return");
}
""")
        self.assertIn("PASS simultaneous input", output)

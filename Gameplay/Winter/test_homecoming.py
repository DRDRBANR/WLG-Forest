"""Check the last threshold and real loft collision boxes without starting PIE."""
import math
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


def header(name):
    return (HERE / f"WLG{name}.h").read_text(encoding="utf-8")


def vector(source, marker):
    return tuple(map(float, source.split(marker, 1)[1].split(")", 1)[0].split(",")))


def segment(a, b, steps):
    for i in range(steps + 1):
        yield tuple(x + (y - x) * i / steps for x, y in zip(a, b))


class Homecoming(unittest.TestCase):
    def test_loft_window_tracks_the_eye(self):
        # Replay UE's row-vector projection. Even at the edge of the
        # doorway each corner must stay pinned while nearer objects clip.
        source = header("PortalView")
        dims = source.split("static constexpr double ", 1)[1].split(";", 1)[0]
        matrix = source.split("C->CustomProjectionMatrix=", 1)[1].split(";", 1)[0]
        code = r"""
#include <cassert>
#include <cmath>
#include <initializer_list>
struct FPlane { double x,y,z,w; };
struct FMatrix { FPlane r,u,f,t; };
struct FVector { double X,Y,Z; };
int main() {
    constexpr double DIMS;
    for (double d : {10.,40.,162.,230.})
    for (double y : {-43.,0.,43.})
    for (double z : {83.,149.,172.}) {
        const FVector Local{-d,y,z};
        const double D=Depth-Local.X;
        const auto m=MATRIX;
        for (double a : {-1.,0.,1.}) for (double b : {-1.,0.,1.}) {
            double x=HalfW*a-y, h=Centre+HalfH*b-z;
            double w=m.f.w*D+m.t.w;
            assert(std::abs((x*m.r.x+D*m.f.x+m.t.x)/w-a)<1.e-8);
            assert(std::abs((h*m.u.y+D*m.f.y+m.t.y)/w-b)<1.e-8);
            assert(std::abs((m.f.z*D+m.t.z)/w-1.)<1.e-8);
            assert((m.f.z*(D-1.)+m.t.z)/(D-1.)>1.);
        }
    }
}
"""
        run = runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"]
        run(code.replace("DIMS", dims).replace("MATRIX", matrix))

    def test_walk_through_opening(self):
        # Replay the production gate with W held down before and after the
        # blocker releases. At 5 Hz the pawn can skip the entire centre strip.
        walk = header("Winter").split("void FinishWalk(", 1)[1]
        gate = re.search(r"const bool Crossing =.*?return;", walk, re.S)[0]
        opens = re.search(r"Seconds>=([\d.]+f)", header("EntrySet").split("void Arrive(")[1])[1]
        program = r"""
#include <cassert>
#include <cmath>
#include <initializer_list>
struct FMath { static double Abs(double a) { return std::abs(a); } };
struct Offset { double X,Y; };
bool enter(float Time, Offset Delta, double& DoorDistance) {
    bool NearDoor = true;
    GATE
    return true;
}
int main() {
    for (double hz : {5., 30., 60., 144.}) for (double speed : {155., 300.}) {
        double last = 165., x = last;
        bool home = false;
        for (int frame = 0; frame < hz*3; ++frame) {
            float t = float(frame/hz);
            if (enter(t, {x,0.}, last)) {
                assert(t>=OPENS && x<=14.);
                home = true;
                break;
            }
            x -= speed/hz;
            if (t<OPENS && x<41.) x=41.;
        }
        assert(home);
        assert(!enter(2.f,{0.,55.},last));
    }
}
""".replace("GATE", gate.replace("return;", "return false;")).replace("OPENS", opens)
        compile_cpp = runpy.run_path(str(HERE / "test_hunt.py"))["compile_cpp"]
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "crossing.cpp"
            src.write_text(program, encoding="utf-8")
            exe = Path(tmp) / ("crossing.exe" if os.name == "nt" else "crossing")
            compile_cpp(src, exe)
            subprocess.run([exe], check=True, cwd=tmp)

    def setUp(self):
        self.home = header("Entrance").split("static FTransform LandingView(", 1)[1]
        self.cat = vector(self.home.split("HomeCat=", 1)[1], "Floor+FVector(")
        self.boxes = []
        for pos, size in re.findall(r"Solid\(\{([0-9.,-]+)\},\{([0-9.,-]+)\}", header("Loft")):
            h, v, z = map(float, pos.split(","))
            self.boxes.append(((565-h, 450-v, z), tuple(float(w)/2 for w in size.split(","))))
        self.assertGreater(len(self.boxes), 20)

    def hit(self, point, half=(0, 0, 0)):
        for centre, ext in self.boxes:
            if all(abs(a-b) < r+s for a, b, r, s in zip(point, centre, ext, half)):
                return centre

    def test_landing_and_walk_to_stove(self):
        landing = vector(self.home, "Landing=Floor+FVector(")
        aim = vector(self.home, "Aim=Floor+FVector(")
        # Conservative box around the walker's capsule. Even with W still
        # down it gets over 1.4 metres of clear floor before the sofa.
        route = segment(landing[:2], aim[:2], 1000)
        capsule = (32, 32, 88)
        for xy in route:
            stop = self.hit((*xy, 90), capsule)
            if stop:
                break
        self.assertEqual(stop, (175, 132, 47))
        self.assertGreater(math.dist(landing[:2], xy), 140)
        path = [landing[:2], (352, 320), (352, 0), (335, -150)]
        for a, b in zip(path, path[1:]):
            for xy in segment(a, b, 200):
                self.assertIsNone(self.hit((*xy, 90), capsule), xy)
        for p in segment((*landing[:2], 160), (*self.cat[:2], 28), 300):
            self.assertIsNone(self.hit(p), p)

    def test_loaded_sled_enters_and_brakes_before_bookshelf(self):
        # Replay the exact hall transform at 240 Hz. Check an envelope around
        # the whole FT95 (including the kick lever and the raised cargo).
        source = header("Swarm")
        path = source.split("static FTransform HallPose", 1)[1].split("\npublic:", 1)[0]
        program = r"""
#include <algorithm>
#include <cmath>
#include <cstdio>
constexpr double UE_DOUBLE_PI = 3.141592653589793;
struct FMath {
    static double Clamp(double x,double a,double b) { return std::clamp(x,a,b); }
    static double Max(double a,double b) { return std::max(a,b); }
    static double Atan2(double y,double x) { return std::atan2(y,x); }
    static double RadiansToDegrees(double r) { return r*180./UE_DOUBLE_PI; }
    static double SmoothStep(double a,double b,double t) {
        double u=Clamp((t-a)/(b-a),0.,1.);
        return u*u*(3.-2.*u);
    }
};
struct FVector { double x,y,z; };
struct FRotator { double pitch,yaw,roll; };
struct FTransform { FRotator r; FVector p; };
static FTransform hallPATH
int main() {
    for (int i=0;i<=8*240;++i) {
        const auto f=hall(i/240.);
        std::printf("%.8f %.8f %.8f %.8f\n",f.p.x,f.p.y,f.p.z+6000.,f.r.yaw);
    }
}
""".replace("PATH", path)
        compile_cpp = runpy.run_path(str(HERE / "test_hunt.py"))["compile_cpp"]
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "sled.cpp"
            src.write_text(program, encoding="utf-8")
            exe = Path(tmp) / ("sled.exe" if os.name == "nt" else "sled")
            compile_cpp(src, exe)
            rows = subprocess.check_output([exe], cwd=tmp, text=True).splitlines()
        last = None
        landing = vector(self.home, "Landing=Floor+FVector(")
        self.boxes.append(((*landing[:2], 90.), (32., 32., 88.)))
        for i, row in enumerate(rows):
            x, y, z, yaw = map(float, row.split())
            c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            # The projection of the full rotated chassis on each room axis.
            centre = (x+7.5*c, y+7.5*s, z+41.)
            half = (98*abs(c)+46*abs(s), 98*abs(s)+46*abs(c), 41.)
            self.assertIsNone(self.hit(centre, half), (i, row))
            if abs(centre[0]+500.) < half[0]+12:
                self.assertLess(abs(centre[1])+half[1], 49.)
                self.assertGreater(z, 2.4)
            if i>=4.5*240:  # no part of the rig in the closing door
                self.assertGreater(centre[0]-half[0], -475.)
            if last:
                self.assertLess(math.dist((x,y,z),last[:3])*240, 165.)
                self.assertLess(abs(yaw-last[3])*240, 115.)
            if i>=6.3*240:
                self.assertAlmostEqual(x, -236.)
                self.assertAlmostEqual(y, 181.)
                self.assertAlmostEqual(yaw, 90.)
            last = (x,y,z,yaw)

    def test_guides_clear_furniture_and_cat(self):
        flight = header("Whiteout").split("void Enter(", 1)[1]
        self.assertEqual(vector(self.home, "FVector Floor("), vector(flight, "FVector Floor("))
        cat = (*self.cat[:2], 20)
        self.assertIsNone(self.hit(cat, (23, 23, 20)))
        self.boxes.append((cat, (23, 23, 20)))
        start, rest = vector(flight, "Start("), vector(flight, "Rest(")
        # Bound *all* phases of the orbit, including the wings, at each
        # point along the arc. Independent of elapsed time at the threshold.
        for i, (x, y, z) in enumerate(segment(start, rest, 1000)):
            u = i/1000
            lift, orbit = math.sin(math.pi*u), .58 + .42*u
            p = (x + 40*lift, y, z + 53*lift)
            self.assertIsNone(self.hit(p, (24*orbit+5, 27*orbit+5, 26)), p)


if __name__ == "__main__":
    unittest.main()

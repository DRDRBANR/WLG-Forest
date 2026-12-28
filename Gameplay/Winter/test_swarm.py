"""Regression checks for the lamp handoff and animated flight assets."""
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import unittest

HERE = Path(__file__).resolve().parent


class FlightTest(unittest.TestCase):
    def test_animated_cast(self):
        manifest = json.loads((HERE / "StoryAssets.json").read_bytes())
        content = HERE.parents[1] / "Unreal/Content"
        for kind in ("Ember1001", "EmberGold"):
            stem = "SK_" + kind
            base = f"WLG_Story/Chatter07/{kind}/{stem}/SkeletalMeshes/{stem}"
            for suffix in ("", "Hover_" + kind, "Guide_" + kind, "Tow_" + kind, "Gesture_" + kind):
                name = base + suffix + ".uasset"
                self.assertEqual(hashlib.sha256((content / name).read_bytes()).hexdigest(), manifest[name])
        for kind in ("Glow", "Trail"):
            name = "WLG_Story/Materials/M_WLGSwarm" + kind + ".uasset"
            self.assertEqual(hashlib.sha256((content / name).read_bytes()).hexdigest(), manifest[name])

    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_lamp_handoff(self):
        header = (HERE / "WLGSwarm.h").read_text(encoding="utf-8")
        profile = header[header.index("    double AlongFlight"):header.index("    void Relay(")]
        orbit = header[header.index("    FVector RelayPoint"):header.index("    // Fixed-time")]
        compile_run = runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"]
        compile_run(r"""
#include <algorithm>
#include <cassert>
#include <cmath>
using int32 = int;
struct FVector {
    double X,Y,Z;
    FVector operator+(FVector p) const {return {X+p.X,Y+p.Y,Z+p.Z};}
    FVector operator-(FVector p) const {return {X-p.X,Y-p.Y,Z-p.Z};}
    FVector operator*(double k) const {return {X*k,Y*k,Z*k};}
    double Length() const {return std::hypot(X,Y,Z);}
};
struct FMath {
    static double Cos(double x) {return cos(x);}
    static double Sin(double x) {return sin(x);}
    static double Square(double x) {return x*x;}
    static double Clamp(double x,double a,double b) {return std::clamp(x,a,b);}
    static double Min(double a,double b) {return std::min(a,b);}
    static double SmoothStep(double a,double b,double x) {
        double t=Clamp((x-a)/(b-a),0.,1.);return t*t*(3.-2.*t);
    }
    template<class T> static T Lerp(T a,T b,double t) {return a+(b-a)*t;}
};
enum class ESplineCoordinateSpace {World};
struct Road {
    double GetSplineLength() const {return 8000.;}
    FVector GetLocationAtDistanceAlongSpline(float p,ESplineCoordinateSpace) const {return {p,0,0};}
};
struct Test {
    Road R;
    Road* Track=&R;
    struct Posts {
        struct Post {FVector Position; double At;};
        Post operator[](int i) const {return {{2000.+3000.*i,i ? 332. : -332.,216.},2000.+3000.*i};}
        bool IsValidIndex(int i) const {return i==0 || i==1;}
    } Lamps;
    int Beacon=0, PreviousBeacon=-1;
    double Clock=10., Departure=0., Duration=5., Progress=1775., FlightFrom=0.;
""" + profile + orbit + r"""
};
int main(){
    for (int j=0;j<13;j++){
        Test t;
        FVector old=t.RelayPoint(j);
        t.PreviousBeacon=0;t.Beacon=1;t.FlightFrom=2000.;t.Departure=10.;t.Duration=8.;
        assert((old-t.RelayPoint(j)).Length()<1.e-6);
        for (int fps:{30,60,120}){
            double previous=2000.;
            for (int i=0;i<10*fps;i++){
                t.Clock=10.+double(i)/fps;
                double next=t.AlongFlight(5000.,.112*(j%7));
                assert(next>=previous && next<=5000.);
                assert((next-previous)*fps < 437.);
                if (double(i)/fps<=.112*(j%7)) assert(next==2000.);
                previous=next;
            }
            assert(previous==5000.);
        }
    }
}
""")


if __name__ == "__main__":
    unittest.main()

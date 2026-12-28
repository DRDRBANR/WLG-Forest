"""Check the real FP meshes against the arm animation and the walking camera."""
import math
import os
from pathlib import Path
import runpy
import shutil
import struct
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
HEADER = (HERE / "WLGHands.h").read_text(encoding="utf-8")
GLB = runpy.run_path(str(HERE / "build_meshes.py"))
ASSETS = HERE.parents[1] / "Unreal/Content/WLG_Story/Props"


def vertices(name):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / (name + ".glb")
        GLB["flatten"](GLB["SOURCE"] / GLB["catalogue"]()[name]["GLB"], path)
        doc, data = GLB["_read"](path)
        for primitive in doc["meshes"][0]["primitives"]:
            pos = doc["accessors"][primitive["attributes"]["POSITION"]]
            view = doc["bufferViews"][pos["bufferView"]]
            start = view.get("byteOffset", 0)
            for x, y, z in struct.iter_unpack("<3f", data[start:start+view["byteLength"]]):
                yield (100*x, 100*z, 100*y)


def placed(points, pose, socket):
    # UE yaw points right and positive pitch points upwards.
    p, y, r = map(math.radians, pose[:3])
    cp, cy, cr = map(math.cos, (p, y, r))
    sp, sy, sr = map(math.sin, (p, y, r))
    axes = [(cp*cy, cp*sy, sp),
            (sr*sp*cy-cr*sy, sr*sp*sy+cr*cy, -sr*cp),
            (-cr*sp*cy-sr*sy, cy*sr-cr*sp*sy, cr*cp)]
    for point in points:
        a,b,c = (x-y for x,y in zip(point,socket))
        yield tuple(a*axes[0][i]+b*axes[1][i]+c*axes[2][i]+pose[i+3] for i in range(3))


def project(points, pose, socket, ratio):
    width = 2*math.tan(math.radians(42.5))
    for x,y,z in placed(points,pose,(0,0,socket)):
        yield .46*x, .5+y/(width*x), .5-ratio*z/(width*x)


class HandsTest(unittest.TestCase):
    def test_inventory_and_sockets(self):
        for name in ("MittenL", "MittenR", "Net", "Radio", "Hearth", "Shirt", "Ember1001", "Peg", "Jar"):
            basename = "SM_WLG_" + name
            mesh = ASSETS / name / basename / "StaticMeshes" / (basename+".uasset")
            self.assertGreater(mesh.stat().st_size, 4096, "Missing mesh or LFS pointer: "+name)
        for name, material in (("MittenL","WinterKnit"), ("MittenL","Linen"), ("Shirt","Plaid"),
                               ("Hearth","Graphite"), ("Hearth","Grip"), ("Net","Saddle")):
            asset = ASSETS / name / ("SM_WLG_"+name) / "Materials" / ("M_"+material+".uasset")
            self.assertGreater(asset.stat().st_size, 256)
        for name, socket, xyz in (("Net", "FX_Grip", (0,0,13.5)), ("MittenR","FX_Palm",(-4.1,0,13)),
                                  ("MittenR","FX_Peg",(3.8,0,2.4)), ("Peg","FX_Jaw",(0,0,.8)),
                                  ("Jar","Lid",(-5.1,0,16.1)), ("Jar","FX_Captive",(0,0,11.1)),
                                  ("MittenL","FX_Palm",(-4.1,0,13)), ("Radio","FX_Speaker",(2.45,0,5.6))):
            doc, _ = GLB["_read"](GLB["SOURCE"] / GLB["catalogue"]()[name]["GLB"])
            x, y, z = next(n["translation"] for n in doc["nodes"] if n["name"] == socket)
            self.assertLess(math.dist(xyz, (x*100, z*100, y*100)), .001)

    def test_cuff_and_belt(self):
        # Place the actual clips relative to the mitten. The two jaws must
        # be distinct, and the glowing visitor must touch the inner peg.
        peg = list(vertices("Peg"))
        clips = []
        for side in (-1,1):
            anchor = (3.8,side*1.1,2.4*.74)
            pose = (-16,0,side*8,*anchor)
            clips.append(list(placed(peg,pose,(0,0,.8))))
        self.assertLess(max(y for x,y,z in clips[0]), min(y for x,y,z in clips[1]))
        perch = next(placed([(1.28,.54,7.75)],pose,(0,0,.8)))
        self.assertLess(min(math.dist(perch,p) for p in clips[1]),.035)
        # Belt is below the standing camera, in view when looking down at -82°.
        jar = list(vertices("Jar"))
        for sway in (-1,0,1):
            relative = list(placed(jar,(-3+2.6*sway,0,1.4*sway,-4,-13,91-162),(-5.1,0,16.1)))
            for d,x,y in project(relative,(82,0,0,0,0,0),0,21/9):
                self.assertTrue(d>10. and 0.<x<1. and 0.<y<1.)
        self.assertIn('if (!Ready || !Shown || !Glove || !Glove->IsVisible()) return false;', HEADER)
        self.assertIn('TransformPosition(FVector(-4.1,0.,13.))',HEADER)
        self.assertIn('Belt(Feet,HasNet);',HEADER)
        self.assertIn('Pin->SetVisibility(HasPegs)',HEADER)

    @unittest.skipUnless(shutil.which("clang++"), "requires C++20")
    def test_holding_inspection_swing_and_visitor(self):
        # Exercise the C++ curves directly; check projection against all GLB vertices.
        functions = HEADER[HEADER.index("    static FTransform Gear("):HEADER.index("    static FTransform PinPose(")]
        functions += HEADER[HEADER.index("    static double Sweep("):HEADER.index("\npublic:")]
        program = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <iostream>
constexpr double UE_DOUBLE_PI = 3.141592653589793;
namespace FMath {
    double Clamp(double x,double a,double b) { return std::clamp(x,a,b); }
    double Sin(double x) { return std::sin(x); }
    double Square(double x) { return x*x; }
    double SmoothStep(double a,double b,double x) {
        const double t=Clamp((x-a)/(b-a),0.,1.); return t*t*(3.-2.*t);
    }
}
struct FRotator { double p,y,r; };
struct FVector { double x,y,z; };
struct FTransform { FRotator r; FVector v; };
// CURVES
int main() {
    assert(Sweep(0.)==0. && Sweep(.105)<0 && Sweep(.37)>.99 && std::abs(Sweep(.75))<1e-8);
    assert(Bounce(1.315)==0. && Bounce(1.43)>1.5 && Bounce(1.55)<1.e-6);
    assert(PinAngle(1,1.315).p==-16 && PinAngle(1,1.351).p>-11.1);
    assert(PinAngle(1,1.55).p==-16 && PinAngle(1,1.586).p>-12.3);
    assert(PinAngle(-1,1.351).p==-16 && PinAngle(-1,1.586).p==-16);
    for(const auto& P : {Gear(true,0,0),Gear(true,1,0),Gear(false,0,0),Gear(false,0,Sweep(.37))})
        std::cout << P.r.p << ' ' << P.r.y << ' ' << P.r.r << ' '
                  << P.v.x << ' ' << P.v.y << ' ' << P.v.z << '\n';
}
"""
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / "hands"
            subprocess.run(["clang++", "-std=c++20", "-x", "c++", "-", "-o", exe],
                           input=program.replace("// CURVES", functions), text=True, check=True)
            result = subprocess.check_output([exe], cwd=folder, text=True)
        poses = [tuple(map(float, s.split())) for s in result.splitlines()]
        radio, net = list(vertices("Radio")), list(vertices("Net"))
        for i, pose in enumerate(poses):
            for ratio in [16/9, 21/9]:
                projected = list(project(radio if i<2 else net, pose, 5 if i<2 else 13.5, ratio))
                self.assertGreater(min(p[0] for p in projected), 10.)
                inside = sum(0 < x < 1 and 0 < y < 1 for _, x, y in projected)
                self.assertGreater(inside / len(projected), .88, (i, ratio))
                if i == 0:
                    self.assertLess(max(x for _, x, _ in projected), .4)
                if i == 2:
                    self.assertGreater(min(x for _, x, _ in projected), .6)
                if i == 3:
                    self.assertLess(min(x for _, x, _ in projected), .5)

    @unittest.skipUnless(shutil.which("clang++") and os.environ.get("WLG_UE_SOURCE") and
                         os.environ.get("WLG_UE_SYNTAX_RSP"), "requires Unreal headers and compiler arguments")
    def test_unreal_syntax(self):
        engine = Path(os.environ["WLG_UE_SOURCE"]).resolve()
        rsp = Path(os.environ["WLG_UE_SYNTAX_RSP"]).resolve(strict=True)
        subprocess.run(["clang++", "-fsyntax-only", "@"+str(rsp), "-Werror=c++11-narrowing",
                        "-Werror=deprecated-declarations", "-I", HERE, "-x", "c++", "-"],
                       input='#include "WLGHands.h"\n', text=True, check=True,
                       cwd=engine / "Source" if (engine / "Source").is_dir() else engine)


if __name__ == "__main__":
    unittest.main()

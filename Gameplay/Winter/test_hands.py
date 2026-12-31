"""Check the real FP meshes against the arm animation and the walking camera."""
import math
import os
from itertools import product
from pathlib import Path
import runpy
import shutil
import struct
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
HEADER = (HERE / "WLGHands.h").read_text(encoding="utf-8")
GLOVE = (HERE / "WLGGlove.h").read_text(encoding="utf-8")
GLB = runpy.run_path(str(HERE / "build_meshes.py"))
ASSETS = HERE.parents[1] / "Unreal/Content/WLG_Story/Props"
CLANG, MSVC = shutil.which("clang++"), shutil.which("cl")


def run_cpp(program):
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "hands.cpp"
        source.write_text(program, encoding="utf-8")
        exe = Path(folder) / ("hands.exe" if os.name == "nt" else "hands")
        cmd = ([CLANG, "-std=c++20", source, "-o", exe] if CLANG else
               [MSVC, "/nologo", "/utf-8", "/EHsc", "/std:c++20", source, "/Fe:"+str(exe)])
        subprocess.run(cmd, check=True, cwd=folder)
        return subprocess.check_output([exe], cwd=folder, text=True)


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
        for name in ("MittenL", "MittenR", "Net", "Radio", "Hearth", "Shirt", "Ember1001", "EmberGold", "Ranger", "Peg", "Jar"):
            basename = "SM_WLG_" + name
            mesh = ASSETS / name / basename / "StaticMeshes" / (basename+".uasset")
            self.assertGreater(mesh.stat().st_size, 4096, "Missing mesh or LFS pointer: "+name)
        for name, material in (("MittenL","WinterKnit"), ("MittenL","Linen"), ("MittenL","Marigold"), ("Shirt","Plaid"),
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
        # Place the actual clips in the rotated cuff frame. The two jaws must
        # be distinct, and the glowing visitor must touch the inner peg.
        peg = list(vertices("Peg"))
        clips = []
        for side in (-1,1):
            anchor = (5.33,side*1.1,-.55)
            pose = (-16,0,side*8,*anchor)
            clips.append(list(placed(peg,pose,(0,0,.8))))
        self.assertLess(max(y for x,y,z in clips[0]), min(y for x,y,z in clips[1]))
        perch = next(placed([(1.28,.54,7.75)],pose,(0,0,.8)))
        self.assertLess(min(math.dist(perch,p) for p in clips[1]),.035)
        # Check both jaw anchors and the perch after the wrist rotates to the
        # net. During the taps the hand rises 10 cm towards the centre.
        cuff = placed(clips[0]+clips[1]+[perch],(0,-48,0,0,0,0),(0,0,0))
        local = [(x+4.85,8.39-z,y) for x,y,z in cuff]
        for depth,u,v in project(local,(-67,27,4,47,11.5,1.5),0,21/9):
            self.assertTrue(depth>10. and 0.<u<1. and 0.<v<.87)
        # Belt is below the standing camera, in view when looking down at -82°.
        jar = list(vertices("Jar"))
        for sway in (-1,0,1):
            relative = list(placed(jar,(-3+2.6*sway,0,1.4*sway,-4,-13,91-162),(-5.1,0,16.1)))
            for d,x,y in project(relative,(82,0,0,0,0,0),0,21/9):
                self.assertTrue(d>10. and 0.<x<1. and 0.<y<1.)
        twig = HEADER.split('void HoldTwig(')[1].split('void TakePicks(')[0]
        self.assertIn('Reach>0. && !Shown && !Right.Covered',twig)
        self.assertIn('!Right.BareHand.IsValid()',twig)
        self.assertIn('!Right.Palm.IsValid()',twig)
        self.assertIn('Pose.RotateVector(FVector(-3.9,0.,10.5))',twig)
        self.assertIn('Belt(Feet,HasNet && !HideExternal && !Kit.Lowered);',HEADER)
        self.assertIn('OnBelt=Equipped && !Pinching && JarHold<=.015;',HEADER)
        self.assertIn('Jar->SetVisibility(OnBelt)',HEADER)
        self.assertIn('Pin->SetVisibility(HasPegs)',HEADER)

    @unittest.skipUnless(CLANG or MSVC, "requires C++20")
    def test_articulated_gloves(self):
        # Feed the production joint solver and deformer to a tiny math harness.
        # Test all intermediate finger poses, both seams and both grip profiles.
        model = GLOVE[GLOVE.index("    struct FDigit"):GLOVE.index("\npublic:")]
        model += GLOVE[GLOVE.index("    static constexpr int32 Girth"):GLOVE.index("    // A small rounded nail")]
        model += GLOVE[GLOVE.index("    FStrip Wool;"):GLOVE.index("    void Wear(")]
        ik = HEADER[HEADER.index("    static void SolveArm("):HEADER.index("    void Arm(")]
        gear = HEADER[HEADER.index("    static FTransform Gear("):HEADER.index("    static double Bounce(")]
        circle = GLOVE[GLOVE.index("        for (int32 J=0; J<2*Half; ++J)", GLOVE.index("    void Build(")):
                       GLOVE.index("        TArray<int32> Triangles;")]
        program = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <iostream>
#include <vector>
#define UE_ARRAY_COUNT(x) std::size(x)
constexpr double UE_DOUBLE_PI = 3.141592653589793;
using int32 = int;
struct FVector2D { double X,Y; };
struct FVector {
    double X,Y,Z;
    static const FVector ForwardVector;
    FVector operator+(FVector q) const { return {X+q.X,Y+q.Y,Z+q.Z}; }
    FVector operator-(FVector q) const { return {X-q.X,Y-q.Y,Z-q.Z}; }
    FVector operator*(double k) const { return {X*k,Y*k,Z*k}; }
    friend FVector operator*(double k,FVector p) { return p*k; }
    double Size() const { return std::sqrt(X*X+Y*Y+Z*Z); }
    bool IsNearlyZero() const { return Size()<1.e-7; }
    static double DotProduct(FVector a,FVector b) { return a.X*b.X+a.Y*b.Y+a.Z*b.Z; }
    FVector GetSafeNormal() const { return *this*(1./Size()); }
    static FVector CrossProduct(FVector a,FVector b) {
        return {a.Y*b.Z-a.Z*b.Y,a.Z*b.X-a.X*b.Z,a.X*b.Y-a.Y*b.X};
    }
};
const FVector FVector::ForwardVector = {1.,0.,0.};
template<class T> using TArray = std::vector<T>;
template<class T> using TWeakObjectPtr = T*;
struct FRotator { double p,y,r; };
struct FTransform { FRotator r; FVector v; };
namespace FMath { double SmoothStep(double,double,double); double Sin(double); double Cos(double); }
static double SwingWeight(double);
// GEAR
struct UProceduralMeshComponent;
struct FProcMeshTangent { FVector t; bool flip; };
namespace FMath {
    double Clamp(double x,double a,double b) { return std::clamp(x,a,b); }
    template<class T> T Min(T a,T b) { return std::min(a,b); }
    template<class T> T Max(T a,T b) { return std::max(a,b); }
    template<class T> T Lerp(T a,T b,double t) { return a+(b-a)*t; }
    double SmoothStep(double a,double b,double x) {
        double t=std::clamp((x-a)/(b-a),0.,1.); return t*t*(3.-2.*t);
    }
    double Sin(double a) { return std::sin(a); }
    double Cos(double a) { return std::cos(a); }
    double Sqrt(double a) { return std::sqrt(a); }
    double Square(double a) { return a*a; }
}
struct Model {
// ARM
// SOLVER
    void CheckOverhand() {
        // Recreate the net frame with the thumb side along the handle.
        // Validate the arm lengths and wrist throughout a moving swing.
        const double deg=UE_DOUBLE_PI/180.;
        for(int frame=0;frame<=300;++frame) {
            double sec=.75*frame/300.,t=frame*UE_DOUBLE_PI/90.;
            const auto net=Gear(false,0.,sec);
            const double p=net.r.p*deg,y=net.r.y*deg,r=net.r.r*deg;
            const FVector x{cos(p)*cos(y),cos(p)*sin(y),sin(p)};
            const FVector side{sin(r)*sin(p)*cos(y)-cos(r)*sin(y),
                               sin(r)*sin(p)*sin(y)+cos(r)*cos(y),-sin(r)*cos(p)};
            const FVector shaft=FVector::CrossProduct(x,side);
            const FVector back=x*cos(NetRoll(sec))+side*sin(NetRoll(sec));
            const FVector fingers=FVector::CrossProduct(back,shaft);
            const FVector shoulder=FVector{-8.,23.,-21.}+NetShoulderOffset(SwingWeight(sec));
            const auto seat=net.v+FVector{.8*sin(t),.55*sin(t),.56*cos(2*t)+.45*sin(t)}*(1.-SwingWeight(sec));
            const double cant=56.*deg;
            const auto palm=fingers*cos(cant)+shaft*sin(cant);
            const auto offset=palm*8.39-back*4.85;
            assert(back.Y>.71);
            assert(FVector::DotProduct(FVector::CrossProduct(fingers,back),shaft)>.999);
            FVector w=seat-offset,aim=palm,e;
            SolveArm(1.,shoulder,w,e,aim,0.,1.);
            assert((w+offset-seat).Size()<1.e-6);
            assert(std::abs((e-shoulder).Size()-34.)<1.e-6);
            assert(std::abs((w-e).Size()-31.)<1.e-6);
            assert(FVector::DotProduct((w-e).GetSafeNormal(),palm)>cos(19.*deg));
        }
    }
    void CheckReach() {
        // Simulate picks at eye, shelf and floor height. Frame the whole
        // chain together, including the two extremes of the viewing pitch.
        for(double sign:{-1.,1.}) for(double pitch:{-85.,-43.,0.,43.,85.}) {
            double a=pitch*UE_DOUBLE_PI/180.;
            auto view=[=](FVector p) {
                return FVector{p.X*std::cos(a)-p.Z*std::sin(a),p.Y,p.X*std::sin(a)+p.Z*std::cos(a)};
            };
            const FVector shoulder{-8.,sign*23.,-21.};
            FVector offered{39.,sign*13.,-12.},elbow;
            FVector open=FVector{.74,-sign*.16,.67}.GetSafeNormal();
            SolveArm(sign,shoulder,offered,elbow,open,1.);
            assert(FVector::DotProduct((offered-elbow).GetSafeNormal(),open)>.9);
            for(double height:{-150.,-52.,-10.,32.}) for(double range:{12.,45.,160.}) {
                FVector last;
                for(int frame=0;frame<=60;++frame) {
                    const double t=FMath::SmoothStep(0.,60.,frame);
                    FVector w=FMath::Lerp(FVector{26.,sign*23.,-69.},FVector{range,sign*12.,height},t);
                    FVector aim=FVector{.6,-sign*.45,1.6*t-1.}.GetSafeNormal(),e;
                    SolveArm(sign,shoulder,w,e,aim);
                    const auto upper=view(e-shoulder),fore=view(w-e);
                    assert(std::abs(upper.Size()-34.)<1.e-6);
                    assert(std::abs(fore.Size()-31.)<1.e-6);
                    assert(std::abs(aim.Size()-1.)<1.e-6);
                    assert(FVector::DotProduct(fore.GetSafeNormal(),view(aim))>=.8660254);
                    if(frame) assert((last-e).Size()<9.);
                    last=e;
                }
            }
        }
    }
    void CheckMitten(double side) {
        Drape(side);
        for(int i=0;i<int(Wool.P.size());i++) {
            assert(std::isfinite(Wool.P[i].Size()));
            assert(std::isfinite(Wool.N[i].Size()));
            assert(std::isfinite(Wool.T[i].t.Size()));
        }
        // All 40 points at the distal pole close at a single finite position.
        for(int i=1;i<=Circumference;i++)
            assert((Wool.P[ShellCount-i]-Wool.P[ShellCount-1]).Size()<1.e-7);
        for(int row=0;row<Rows;row++) {
            int a=ShellCount+row*Columns,b=a+Rows*Columns;
            assert((Wool.P[a]-Wool.P[b+Half]).Size()<1.e-7);
            assert((Wool.P[a+Half]-Wool.P[b]).Size()<1.e-7);
        }
    }
    void Check() {
// CIRCLE
        for(auto& s:Strip) { s.P.resize(VertexCount); s.N.resize(VertexCount); s.T.resize(VertexCount); }
        Palm.P.resize(PalmCount); Palm.N.resize(PalmCount); Palm.T.resize(PalmCount);
        const int n=ShellCount+2*Rows*Columns;
        Wool.P.resize(n); Wool.N.resize(n); Wool.T.resize(n);
        for(double side : {-1.,1.}) for(int frame=0;frame<=24;frame++) {
            LastGrip=std::min(1.,frame/20.);
            for(int d=0;d<5;d++) {
                FBone base[4];
                Solve(d,side,0.,0.,0.,base);
                FBone j[4];
                Solve(d,side,LastGrip,0.,std::max(0.,(frame-20)/4.),j,false,side>0.);
                if(d==4 && side>0. && frame>=20) {
                    auto tip=(j[3].End-j[2].End).GetSafeNormal();
                    assert(tip.X<-.74 && tip.Y<0. && j[3].End.X< -7. && j[3].End.Y<4.);
                }
                for(int i=1;i<=3;i++)
                    assert(std::abs((j[i].End-j[i-1].End).Size()-Pattern[d].Length[i-1])<1e-8);
                Skin(d,j);
                if(frame==20) assert((j[3].End-base[3].End).Size()>3.);
                for(int k=d*Rows*Columns;k<(d+1)*Rows*Columns;++k) {
                    if(k%Columns==0) for(int s=0;s<2;s++)
                        assert((Strip[s].P[k]-Strip[1-s].P[k+Half]).Size()<1.e-7);
                    for(auto& strip:Strip) {
                        assert(std::abs(strip.N[k].Size()-1.)<1.e-7);
                        const auto p=strip.P[k];
                        if(side>0) assert(std::hypot(p.X+4.85,p.Z-8.39)>2.17);
                    }
                }
            }
            PalmPose(side);
            CheckMitten(side);
            for(int i=0;i<PalmCount;i++){
                assert(std::isfinite(Palm.P[i].Size()));
                assert(std::isfinite(Palm.N[i].Size()));
            }
            for(int j=0;j<2*Half;j++) {
                int k=4*Rows*Columns+j%Half;
                assert((Palm.P[ThumbEdge(j,int(side))]-Strip[j/Half].P[k]).Size()<1.e-7);
            }
            for(int c=0;c<Girth;c++){
                int a=c/(4*Half), f=a?7-c/Half:c/Half, d=side>0?3-f:f;
                assert((Palm.P[Index(Knuckles,c)]-Strip[a].P[d*Rows*Columns+c%Half]).Size()<1.e-7);
            }
            for(int d=0;d<5;d++) for(int k=d*Rows*Columns;k<(d+1)*Rows*Columns;k++) {
                for(auto& strip:Strip) {
                    assert(std::isfinite(strip.N[k].Size()));
                    const auto p=strip.P[k];
                    if(side>0) assert(std::hypot(p.X+4.85,p.Z-8.39)>2.17);
                    if(frame==20) std::cout<<side<<' '<<d<<' '<<p.X<<' '<<p.Y<<' '<<p.Z<<'\n';
                }
            }
        }
        // The small branch runs along wrist Y, between the bare finger pads.
        // Sample each digit on the actual deformed mesh throughout the curl.
        for(int frame=0;frame<=30;++frame) {
            LastGrip=frame/30.;
            for(int d=0;d<5;++d) {
                FBone j[4];
                Solve(d,1.,LastGrip,.85,0.,j,true);
                for(int i=1;i<=3;++i)
                    assert(std::abs((j[i].End-j[i-1].End).Size()-Pattern[d].Length[i-1])<1e-8);
                Skin(d,j);
                double gap=100.;
                for(int k=d*Rows*Columns;k<(d+1)*Rows*Columns;++k)
                    for(auto& strip:Strip) {
                        const auto p=strip.P[k];
                        gap=std::min(gap,std::hypot(p.X+3.9,p.Z-10.5)-.75);
                    }
                if(frame==30) assert(std::abs(gap)<.06);
            }
        }
    }
};
int main() {
    for(bool radio:{true,false}) {
        const auto p=Gear(radio,0.,0.);
        std::cout<<p.r.p<<' '<<p.r.y<<' '<<p.r.r<<' '<<p.v.X<<' '<<p.v.Y<<' '<<p.v.Z<<'\n';
    }
    Model().CheckReach();
    Model().CheckOverhand();
    Model().Check();
}
"""
        lines = run_cpp(program.replace("// SOLVER", model).replace("// ARM",ik).replace("// CIRCLE", circle)
                        .replace("// GEAR", gear)).splitlines()
        poses = [tuple(map(float, s.split())) for s in lines[:2]]
        groups = {}
        for line in lines[2:]:
            side, digit, x, y, z = map(float, line.split())
            groups.setdefault((side, digit), []).append((x,y,z))
        self.assertEqual(len(groups), 10)
        # Bin actual GLB vertices in 3 mm cells to test fingertip proximity.
        def cell(xyz):
            return tuple(math.floor(a/.3) for a in xyz)
        radio = {}
        for p in vertices("Radio"):
            radio.setdefault(cell(p), []).append(p)

        def touches_radio(points):
            for p in points:
                for key in product(*(range(i-1,i+2) for i in cell(p))):
                    if any(math.dist(p,q)<.3 for q in radio.get(key,())):
                        return True
            return False

        for (side,digit), points in groups.items():
            self.assertGreater(len(points), 750)
            if side > 0:
                # The actual round shaft has a 2.2 cm core with raised 2.38 cm ribs.
                radius = min(math.hypot(x+4.85,z-8.39) for x,y,z in points)
                self.assertGreater(radius, 2.2, digit)
                self.assertLess(radius, 2.48, digit)
                angle = math.radians(49)
                c,s = math.cos(angle),math.sin(angle)
                local = [(c*(x+4.85)+s*(z-8.39),s*(x+4.85)-c*(z-8.39),10.5+y)
                         for x,y,z in points]
            else:
                # The four fingers hold the back, the thumb opposes on the speaker side.
                local = [(8.35-z,x+6.1,5-y) for x,y,z in points]
                self.assertTrue(touches_radio(local), digit)
                if digit==4:
                    self.assertLess(max(z for x,y,z in points if x < -5.5), 6.25)
                    # The supporting thumb sits on the grille below the LCD.
                    self.assertLess(max(z for x,y,z in local if x>2.35 and abs(y)<2.06), 8.26)
                else:
                    self.assertGreater(min(z for x,y,z in points if x < -4.7), 10.37)
            for depth,u,v in project(local,poses[side>0],10.5 if side>0 else 5,21/9):
                self.assertTrue(depth>10. and 0.<u<1. and 0.<v<1., (side,digit,u,v))

    @unittest.skipUnless(CLANG or MSVC, "requires C++20")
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
    double Cos(double x) { return std::cos(x); }
    double Square(double x) { return x*x; }
    double SmoothStep(double a,double b,double x) {
        const double t=Clamp((x-a)/(b-a),0.,1.); return t*t*(3.-2.*t);
    }
}
struct FRotator { double p,y,r; };
struct FVector { double x,y,z; };
struct FTransform { FRotator r; FVector v; };
static double SwingWeight(double);
// CURVES
int main() {
    assert(Sweep(0.)==0. && Sweep(.105)<0 && Sweep(.37)>.99 && std::abs(Sweep(.75))<1e-8);
    assert(Bounce(1.315)==0. && Bounce(1.43)>1.5 && Bounce(1.55)<1.e-6);
    assert(ShowCuff(0.)==0. && ShowCuff(1.315)==1. && ShowCuff(1.55)==1. && ShowCuff(2.52)==0.);
    assert(PinAngle(1,1.315).p==-16 && PinAngle(1,1.351).p>-11.1);
    assert(PinAngle(1,1.55).p==-16 && PinAngle(1,1.586).p>-12.3);
    assert(PinAngle(-1,1.351).p==-16 && PinAngle(-1,1.586).p==-16);
    for(const auto& P : {Gear(true,0,0),Gear(true,1,0),Gear(false,0,0),Gear(false,0,.29)})
        std::cout << P.r.p << ' ' << P.r.y << ' ' << P.r.r << ' '
                  << P.v.x << ' ' << P.v.y << ' ' << P.v.z << '\n';
    for (int i=0;i<=26;i++) {
        const auto P=Gear(false,0,.16+.01*i);
        std::cout << P.r.p << ' ' << P.r.y << ' ' << P.r.r << ' '
                  << P.v.x << ' ' << P.v.y << ' ' << P.v.z << '\n';
    }
}
"""
        result = run_cpp(program.replace("// CURVES", functions))
        poses = [tuple(map(float, s.split())) for s in result.splitlines()]
        radio, net = list(vertices("Radio")), list(vertices("Net"))
        # The rim must descend *along* the opening normal (+X). A lateral
        # sweep across the face of the net would fail the dot-product test.
        ring = [(0.,0.,80.6),(1.,0.,80.6)]
        arc = [list(placed(ring,p,(0.,0.,10.5))) for p in poses[4:]]
        self.assertGreater(arc[0][0][2],30)
        self.assertLess(arc[-1][0][2],-23)
        self.assertGreater(poses[4][5]-poses[-1][5],9.)
        for center, normal in arc:
            self.assertLess(normal[2]-center[2],-.77)
        for (start,normal),(end,_) in zip(arc,arc[1:]):
            dot = sum((x-a)*(b-a) for a,x,b in zip(start,normal,end))
            self.assertGreater(dot/math.dist(start,end),.998)
        for i, pose in enumerate(poses[:4]):
            for ratio in [16/9, 21/9]:
                projected = list(project(radio if i<2 else net, pose, 5 if i<2 else 10.5, ratio))
                self.assertGreater(min(p[0] for p in projected), 10.)
                inside = sum(0 < x < 1 and 0 < y < 1 for _, x, y in projected)
                self.assertGreater(inside / len(projected), .88, (i, ratio))
                if i == 0:
                    self.assertLess(max(x for _, x, _ in projected), .4)
                if i == 2:
                    self.assertGreater(min(x for _, x, _ in projected), .6)
                if i == 3:
                    self.assertLess(min(x for _, x, _ in projected), .5)

    @unittest.skipUnless(CLANG or MSVC, "requires C++20")
    def test_delivery_and_rehearsal(self):
        begin = HEADER[HEADER.index("    void Welcome("):HEADER.index("    void BeginPickup(")]
        tick = HEADER[HEADER.index("        if (WelcomeTime>=0.)"):HEADER.index("        // The eye sits ahead")]
        fields = HEADER[HEADER.index("    double WelcomeTime"):HEADER.index("    bool IntroCamera")]
        run_cpp(r"""
#include <algorithm>
#include <cassert>
namespace FMath {
    double SmoothStep(double a,double b,double x) {
        double t=std::clamp((x-a)/(b-a),0.,1.); return t*t*(3.-2.*t);
    }
}
struct Hands {
    bool Left=false,Right=false,Ready=true;
    void PutOn(bool& hand,bool on=true) {hand=on;}
    // FIELDS
    // BEGIN
    void Tick(double D) {
        // TICK
    }
};
int main() {
    for (double fps:{15.,30.,60.,120.,240.}) {
        Hands h;
        assert(!h.Left && !h.Right);
        for (bool preview:{true,false,true}) {
            bool original=h.Welcomed;
            h.Welcome(preview);
            assert(h.Welcoming());
            for (int i=0;i<6*fps && h.Welcoming();++i) {
                h.Tick(1./fps);
                double t=h.WelcomeTime;
                if (t>1. && t<4.4) {
                    assert(h.Left==(t>=2.77) && h.Right==(t>=3.39));
                    if (t>=2.77 && t<=3.39) assert(h.WelcomePose>.999);
                }
            }
            assert(!h.Welcoming() && h.WelcomePose==0.);
            assert(h.Left==h.Right && h.Left==h.Welcomed);
            assert(h.Welcomed==(preview ? original : true));
        }
        h.Welcome(false);
        assert(!h.Welcoming());
    }
}
""".replace("// FIELDS", fields).replace("// BEGIN", begin).replace("// TICK", tick))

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

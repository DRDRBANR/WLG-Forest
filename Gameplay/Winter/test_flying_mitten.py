"""Exercise the actual mitten solver and skinning code on both BlueHour meshes."""
from pathlib import Path
import runpy
import shutil
import struct
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
HEADER = (HERE / "WLGFlyingMitten.h").read_text(encoding="utf-8")
GLB = runpy.run_path(str(HERE / "build_meshes.py"))


def panels(name):
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / (name + ".glb")
        GLB["flatten"](GLB["SOURCE"] / GLB["catalogue"]()[name]["GLB"], path)
        doc, data = GLB["_read"](path)
        def values(index, fmt):
            acc = doc["accessors"][index]
            view = doc["bufferViews"][acc["bufferView"]]
            start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
            return struct.iter_unpack(fmt, data[start:start+acc["count"]*struct.calcsize(fmt)])
        for part in doc["meshes"][0]["primitives"]:
            a = part["attributes"]
            points = [(100*x,100*z,100*y, nx,nz,ny, tx,tz,ty)
                      for (x,y,z),(nx,ny,nz),(tx,ty,tz,_) in zip(
                          values(a["POSITION"], "<3f"), values(a["NORMAL"], "<3f"),
                          values(a["TANGENT"], "<4f"))]
            index = part["indices"]
            fmt = {5123:"<H", 5125:"<I"}[doc["accessors"][index]["componentType"]]
            yield doc["materials"][part["material"]]["name"], points, [i for i, in values(index, fmt)]


# A minimal vector adapter, no Unreal process. The horizontal wrist points
# along world X, the back along world Y. World gravity is local -Y.
ADAPTER = r"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <fstream>
#include <iostream>
#include <map>
#include <tuple>
#include <vector>
using int32 = int;
struct FVector {
    double X=0.,Y=0.,Z=0.;
    static const FVector ZeroVector,UpVector,ForwardVector,RightVector;
    FVector operator+(FVector v) const { return {X+v.X,Y+v.Y,Z+v.Z}; }
    FVector operator-(FVector v) const { return {X-v.X,Y-v.Y,Z-v.Z}; }
    FVector operator*(double s) const { return {X*s,Y*s,Z*s}; }
    FVector operator/(double s) const { return *this*(1./s); }
    void operator+=(FVector v) { *this=*this+v; }
    void operator-=(FVector v) { *this=*this-v; }
    static double DotProduct(FVector a,FVector b) { return a.X*b.X+a.Y*b.Y+a.Z*b.Z; }
    static FVector CrossProduct(FVector a,FVector b) {
        return {a.Y*b.Z-a.Z*b.Y,a.Z*b.X-a.X*b.Z,a.X*b.Y-a.Y*b.X};
    }
    double Size() const { return std::sqrt(DotProduct(*this,*this)); }
    FVector GetSafeNormal() const { return Size()<1.e-4 ? FVector{} : *this/Size(); }
    FVector GetClampedToMaxSize(double s) const { return Size()>s ? GetSafeNormal()*s : *this; }
};
const FVector FVector::ZeroVector{}, FVector::UpVector{0.,0.,1.}, FVector::ForwardVector{1.,0.,0.};
const FVector FVector::RightVector{0.,1.,0.};
struct FQuat {
    FVector Axis;
    double Angle;
    FVector RotateVector(FVector p) const {
        double c=std::cos(Angle), s=std::sin(Angle);
        return p*c + FVector::CrossProduct(Axis,p)*s + Axis*((1.-c)*FVector::DotProduct(Axis,p));
    }
};
using FVector2D = FVector;
struct FTransform { FVector InverseTransformPosition(FVector p) const { return {p.Y,p.Z,p.X}; } };
struct FProcMeshTangent { FVector Axis; bool Flip; };
template<class T> void Swap(T& a,T& b){std::swap(a,b);}
template<class K,class V> struct TMap {
    std::map<std::tuple<double,double,double>,V> entries;
    void Add(K k,V v){ entries.emplace(std::make_tuple(k.X,k.Y,k.Z),v); }
    const V* Find(K k) const {
        auto it=entries.find({k.X,k.Y,k.Z});
        return it==entries.end() ? nullptr : &it->second;
    }
};
template<class T> struct TArray : std::vector<T> {
    int Num() const { return int(this->size()); }
    int Add(T x) { this->push_back(x); return Num()-1; }
    void Append(std::initializer_list<T> x) { this->insert(this->end(),x); }
};
namespace FMath {
    double Sqrt(double v) {return std::sqrt(v);}
    double Max(double a,double b) {return std::max(a,b);}
    double Lerp(double a,double b,double t) {return a+(b-a)*t;}
    double Clamp(double x,double a,double b) {return std::clamp(x,a,b);}
    double Exp(double x) {return std::exp(x);}
    double Abs(double x) {return std::abs(x);}
    double Sin(double x) {return std::sin(x);}
    int Min(int a,int b) {return std::min(a,b);}
    double Max3(double a,double b,double c) {return std::max({a,b,c});}
    FVector Lerp(FVector a,FVector b,double t) {return a+(b-a)*t;}
    double SmoothStep(double a,double b,double x) {double t=Clamp((x-a)/(b-a),0.,1.);return t*t*(3.-2.*t);}
}
struct TestMitten {
// SOLVER
};
"""

EXERCISE = r"""
int main() {
    TestMitten cloth;
    auto& c=cloth.Chain;
    const FVector axis{1.,0.,0.}, back{0.,1.,0.}, start{c.Cuff,0.,0.};
    c.Reset(start,axis,1.);
    for (int i=0;i<240;++i) c.Step(start,axis,back,1.,1./120.,0.);
    const FVector tip=c.P[c.Count];
    std::cout << tip.Z << " ";
    for (int fps : {30,60,90,165,240}) {
        TestMitten::FChain other;
        const int steps=fps*((119+fps)/fps);
        other.Reset(start,axis,1.);
        for(int i=0;i<2*steps;++i) other.Step(start,axis,back,1.,1./steps,0.);
        assert(std::abs(other.P[other.Count].Z-tip.Z)<.4);
    }
    TestMitten::FSample frame[TestMitten::Rows+1];
    cloth.Frames({},0.,frame);
    std::ifstream input("// DATA");
    int n,m,trim,panels=0;
    while (input>>n>>m>>trim) {
        TestMitten::FSection s;
        TestMitten::FVertex v{};
        for(int i=0;i<n;++i) {
            input>>v.P.X>>v.P.Y>>v.P.Z>>v.N.X>>v.N.Y>>v.N.Z>>v.T.X>>v.T.Y>>v.T.Z;
            s.Rest.Add(v);
        }
        TArray<int> out;
        for(int i=0;i<m;i+=3) { int a,b,d; input>>a>>b>>d; s.Triangle(out,a,b,d); }
        s.MarkThumb(out);
        for(const auto& vertex:s.Rest) assert(vertex.Thumb==(panels%4==3));
        if(trim) s.SeatTrim(trim==2);
        assert(out.Num()>=m && out.Num()<16*m);
        s.P.resize(s.Rest.Num()); s.N.resize(s.Rest.Num()); s.T.resize(s.Rest.Num());
        cloth.Skin(s,frame,false);
        double bend=0.;
        for(int i=0;i<s.Rest.Num();++i) {
            auto delta=(s.Rest[i].P-s.P[i]).Size();
            if(s.Rest[i].P.Z<=c.Cuff) assert(delta<1.e-7);
            bend=std::max(bend,delta);
            assert(std::abs(s.N[i].Size()-1.)<.001);
            assert(std::abs(s.T[i].Axis.Size()-1.)<.001);
            assert(std::abs(FVector::DotProduct(s.N[i],s.T[i].Axis))<.002);
        }
        assert(bend>.3);
        cloth.Skin(s,frame,true);
        for(int i=0;i<s.Rest.Num();++i) assert((s.Rest[i].P-s.P[i]).Size()<1.e-7);
        if(panels<4) {
            // The net is held in the right mitten (catalogue MittenL).
            const FVector socket=cloth.NetSocket();
            for(double curl:{.3,.7,1.,1.}) {
                cloth.WrapHandle(s,curl,false,true);
                for(int i=0;i<s.Rest.Num();++i) {
                    auto rest=s.Rest[i].P;
                    auto offset=s.P[i]-socket;
                    if(rest.Z<=c.Cuff) assert((rest-s.P[i]).Size()<1.e-7);
                    if(curl==1.) {
                        assert(std::hypot(offset.X,offset.Z)>2.28);
                        if(rest.Z>19.9) assert(offset.X<-1.7 && offset.Z<-2.);
                        if(s.Rest[i].Thumb && rest.Z>13.8) {
                            assert(offset.Y>8.5 && offset.Y<10.25);
                            assert(offset.X<0. && offset.Z<0.);
                        }
                    }
                }
            }
        }
        else {
            // The radio sits between the back pocket and opposing thumb.
            for(double curl:{.3,.5,.75,1.,1.}) {
                cloth.WrapHandle(s,curl,true);
                for(int i=0;i<s.Rest.Num();++i) {
                    const auto rest=s.Rest[i].P;
                    const auto offset=s.P[i]-cloth.RadioSocket();
                    if(rest.Z<=c.Cuff) assert((rest-s.P[i]).Size()<1.e-7);
                    if(curl!=1.) continue;
                    if(rest.Z>19.9) assert(offset.X<-3.2 && offset.Z>1.3);
                    if(s.Rest[i].Thumb && rest.Z>13.) assert(offset.Z<-2.4);
                    if(std::abs(offset.X)<2.06 && offset.Z<-2.35) assert(offset.Y>-3.26);
                }
            }
        }
        cloth.Skin(s,frame,true);
        for(int i=0;i<s.Rest.Num();++i) assert((s.P[i]-s.Rest[i].P).Size()<1.e-7);
        ++panels;
    }
    assert(panels==8);
    const FVector shifted=start+back*4.;
    c.Step(shifted,axis,back,1.,1./120.,0.);
    std::cout << c.P[c.Count].Y-tip.Y << " ";
    for(int t=0;t<=100;++t) {
        c.Step(shifted,axis,back,1.,1./120.,t*.01);
        assert((c.P[0]-shifted).Size()<1.e-7);
        for(int i=1;i<=c.Count;++i)
            assert(std::abs((c.P[i]-c.P[i-1]).Size()-c.Length)<1.e-7);
    }
    std::cout << (c.P[c.Count]-shifted-axis*(c.Length*c.Count)).Size() << "\n";
}
"""


class MittenTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_abrupt_stop_with_no_rebound(self):
        chain = HEADER[HEADER.index("    struct FChain"):HEADER.index("    struct FSample")]
        run = runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"]
        run(ADAPTER.replace("// SOLVER", chain) + r"""
int main() {
    for(int fps : {15, 30, 60, 90, 120, 144, 165, 240}) {
        int hz=fps*((119+fps)/fps);
        const double dt=1./hz;
        const FVector axis{0.,0.,-1.}, back{0.,-1.,0.};
        for(double sign : {-1.,1.}) {
            TestMitten::FChain c;
            FVector root{};
            c.Reset(root,axis,1.);
            c.Step(root,axis,back,1.,dt,0.);
            // Pull sideways at 40 cm/s, then hold the cuff exactly still.
            for(int i=0;i<hz/2;++i) {
                root.X+=sign*40.*dt;
                c.Step(root,axis,back,1.,dt,0.);
            }
            double lag=sign*(root.X-c.P[c.Count].X);
            assert(lag>.5 && lag<3.);
            for(int i=1;i<=hz;++i) {
                c.Step(root,axis,back,1.,dt,0.);
                const double next=sign*(root.X-c.P[c.Count].X);
                assert(next>=-1.e-7 && next<=lag+1.e-7);
                if(i*dt>=.2) assert(next<.1);
                for(int j=1;j<=c.Count;++j) {
                    assert(std::abs((c.P[j]-c.P[j-1]).Size()-c.Length)<1.e-7);
                    assert(sign*(c.P[j].X-c.P[j-1].X)<=1.e-7);
                }
                lag=next;
            }
        }
    }
}
""")

    def test_anchors_and_thumb_sides(self):
        for name, sign in (("MittenL",1), ("MittenR",-1)):
            pieces = list(panels(name))
            self.assertEqual({k for k,_,_ in pieces}, {"M_Linen","M_WinterKnit","M_Marigold"})
            self.assertEqual(sum(len(indices) for _,_,indices in pieces), 8544)
            thumb = pieces[-1][1]
            self.assertGreater(max(p[1]*sign for p in thumb), 8.)
            self.assertAlmostEqual(max(p[2] for _,pts,_ in pieces for p in pts),20.1,places=3)

    @unittest.skipUnless(shutil.which("clang++") or shutil.which("cl"), "requires C++20")
    def test_swing_length_embroidery_normals_and_fit(self):
        kernel = HEADER[HEADER.index("    struct FChain"):HEADER.index("    FTransform Previous")]
        kernel += HEADER[HEADER.index("    static constexpr int32 Rows"):HEADER.index("\npublic:")]
        kernel += HEADER[HEADER.index("    static FVector NetSocket"):HEADER.index("    void Tick(")].replace("private:", "public:")
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp) / "panels.txt"
            with data.open("w", encoding="ascii") as output:
                for name in ("MittenL", "MittenR"):
                    for material,points,indices in panels(name):
                        trim = {"M_Linen": 1, "M_Marigold": 2}.get(material, 0)
                        print(len(points), len(indices), trim, file=output)
                        for row in points:
                            print(*row, file=output)
                        print(*indices, file=output)
            run = runpy.run_path(str(HERE / "test_hands.py"))["run_cpp"]
            result = run(ADAPTER.replace("// SOLVER",kernel)+EXERCISE.replace("// DATA",data.as_posix()))
        sag, drift, fit = map(float,result.split())
        self.assertTrue(-15. < sag < -2., sag)
        self.assertLess(abs(drift),3.7)
        self.assertLess(fit,1e-6)


if __name__ == "__main__":
    unittest.main()

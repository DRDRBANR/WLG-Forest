"""Run the actual entry tick against controlled camera, input and visibility samples."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).parent
HEADER = (HERE / 'WLGEntrance.h').read_text(encoding="utf-8")


class EntranceTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "requires C++20")
    def test_walk_look_and_caption(self):
        # Keep the UE operations at the boundary. All transitions, timers and
        # input lock decisions come from the header used in the plugin.
        code = r"""
#include <cassert>
#include <algorithm>
#include <cmath>
#include <numbers>
#define UE_LOG(...)
#define SCENE_QUERY_STAT(x) 0
#define FCollisionQueryParams(...) 0
constexpr int ECC_Visibility = 0;
namespace FMath {
    double Abs(double a) { return std::abs(a); }
    float Min(float a, float b) { return std::min(a,b); }
    float Max(float a, float b) { return std::max(a,b); }
    double SmoothStep(double a, double b, double x) {
        double t = std::clamp((x-a)/(b-a),0.,1.); return t*t*(3.-2.*t);
    }
}
struct FRotator;
struct FVector {
    double X=0,Y=0,Z=0;
    FVector operator+(FVector v) const { return {X+v.X,Y+v.Y,Z+v.Z}; }
    FVector operator-(FVector v) const { return {X-v.X,Y-v.Y,Z-v.Z}; }
    static double DotProduct(FVector a,FVector b) { return a.X*b.X+a.Y*b.Y+a.Z*b.Z; }
    double SizeSquared() const { return DotProduct(*this,*this); }
    FVector GetSafeNormal() const { double n=sqrt(SizeSquared()); return {X/n,Y/n,Z/n}; }
    FRotator Rotation() const;
};
constexpr double Rad = std::numbers::pi/180.;
struct FRotator {
    double Yaw=0.;
    FRotator GetNormalized() const { return {std::remainder(Yaw,360.)}; }
    FRotator operator+(FRotator b) const { return {Yaw+b.Yaw}; }
    FRotator operator-(FRotator b) const { return {Yaw-b.Yaw}; }
    FRotator operator*(double s) const { return {Yaw*s}; }
    FVector Vector() const { return {cos(Yaw*Rad),sin(Yaw*Rad),0.}; }
};
FRotator FVector::Rotation() const { return {atan2(Y,X)/Rad}; }
struct APawn {
    FVector At;
    FRotator R;
    bool Blocked=false;
    bool IsValid() const { return true; }
    APawn* operator->() { return this; }
    FVector GetActorLocation() const { return At; }
    FRotator GetActorRotation() const { return R; }
    void SetActorRotation(FRotator v) { R=v; }
    APawn& GetActorTransform() { return *this; }
    FVector InverseTransformPosition(FVector p) const { return p; }
    APawn* GetWorld() { return this; }
    bool LineTraceTestByChannel(FVector,FVector,int,int) { return Blocked; }
};
struct APlayerController {
    FRotator R;
    FRotator GetControlRotation() const { return R; }
    void SetControlRotation(FRotator v) { R=v; }
    void GetPlayerViewPoint(FVector& p,FRotator& r) { p={0.,0.,84.}; r=R; }
};
struct Entry {
    APawn Frame,Leaf,Dryer;
    bool Hall=true,Rack=false,Locked=false;
    void Lock(APlayerController*) { assert(!Locked); Locked=true; }
    void Unlock() { Locked=false; }
    void Show(bool& slot,bool state) { slot=state; }
    void Skip() { assert(false); }
    // STATE
    // SHAPES
    // CAPTION
    // TICK
int main() {
    for (float dt: {1.f/15, 1.f/60, 1.f/144}) for(bool guide : {false,true}) {
        Entry e;
        APawn pawn;
        APlayerController pc;
        e.Step=Entry::EStep::Apartment;
        e.Dryer.At={0.,-430.,0.};
        auto frames=[&](double sec) {
            for(int i=0;i<ceil(sec/dt);i++) {
                e.TickCaption(dt);
                assert(!e.Tick(&pc,&pawn,dt,guide));
            }
        };
        pawn.At={155.,0.,92.};
        frames(.6);
        assert(e.Locked && e.Leaf.R.Yaw>0 && e.Leaf.R.Yaw<99.);
        frames(4.);
        assert(!e.Locked && e.Leaf.R.Yaw==99. && e.Hall && !e.Rack);
        pawn.At.X=-20.;
        frames(1.);
        pawn.At.X=16.;
        frames(.2);
        assert(e.Hall && !e.Through && !e.HasCaption());
        pawn.At.X=-48.;
        frames(.25);
        assert(!e.Hall && !e.Rack && !e.HasCaption());
        pawn.Blocked=true;
        frames(2.4);
        assert(e.Rack && !e.Locked && !e.HasCaption());
        if (guide) assert(std::abs(pc.R.Yaw+90.)<.1);
        else { assert(pc.R.Yaw==0.); pc.R.Yaw=-90.; }
        pawn.Blocked=false;
        frames(.13);
        pc.R.Yaw=45.;
        frames(.5);
        assert(!e.HasCaption());
        pc.R.Yaw=-90.;
        int count=0;
        for(int i=0;i<ceil(.6/dt);i++) count+=e.Tick(&pc,&pawn,dt,guide);
        assert(count==1 && !e.HasCaption());
        frames(.42);
        assert(e.HasCaption());
        frames(3.);
        assert(!e.HasCaption() && !e.Locked);
        pawn.At.X=155.;
        frames(2.);
        assert(!e.Hall && e.Rack && !e.HasCaption());
    }
}
"""
        state = HEADER[HEADER.index('    enum class EStep'):HEADER.index('    static void Show')]
        state = state.replace('FRotator::ZeroRotator','FRotator{}')
        shapes = HEADER[HEADER.index('    void Advance'):HEADER.index('public:')]
        caption = HEADER[HEADER.index('    bool HasCaption'):HEADER.index('    // Called after')]
        code = code.replace('// STATE',state).replace('// SHAPES',shapes).replace(
            '// CAPTION',caption).replace('// TICK',HEADER[HEADER.index('    bool Tick('):])
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'entry'
            subprocess.run(['clang++','-std=c++20','-x','c++','-','-o',path],text=True,input=code,check=True)
            subprocess.run([path],check=True,cwd=temp)


if __name__ == '__main__':
    unittest.main()

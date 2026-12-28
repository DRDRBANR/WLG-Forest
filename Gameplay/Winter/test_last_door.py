"""Replay the final door with a fake actor list and a counted portal factory."""
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent

PROGRAM = r"""
#include <cassert>
#include <cmath>
#include <string_view>
#include <vector>
#define TEXT(S) S
#define UE_LOG(...)
struct FVector {
    double X=0,Y=0,Z=0;
    double SizeSquared2D() const { return X*X+Y*Y; }
};
struct FMath { static double Abs(double a) { return std::abs(a); } };
struct FTransform {
    FVector p;
    static const FTransform Identity;
    FVector GetLocation() const { return p; }
};
const FTransform FTransform::Identity{};
template<class T> struct TWeakObjectPtr {
    T* p=nullptr;
    void operator=(T* q) { p=q; }
    T* operator->() const { return p; }
    T* Get() const { return p; }
    bool IsValid() const { return p!=nullptr; }
    void Reset() { p=nullptr; }
};
struct UStaticMesh {
    std::string_view id;
    auto GetFName() const { return id; }
};
struct UStaticMeshComponent {
    UStaticMesh* mesh;
    auto GetStaticMesh() const { return mesh; }
};
struct AActor;
struct UWorld { std::vector<AActor*> actors; bool bIsTearingDown=false; };
struct AActor {
    UWorld* world;
    std::string_view tag;
    UStaticMeshComponent component;
    FTransform pose;
    bool hidden=false, collision=true;
    bool ActorHasTag(std::string_view t) const { return tag==t; }
    void SetActorHiddenInGame(bool b) { hidden=b; }
    void SetActorEnableCollision(bool b) { collision=b; }
    template<class T> T* FindComponentByClass() { return &component; }
    FTransform GetActorTransform() const { return pose; }
    UWorld* GetWorld() const { return world; }
};
template<class T> struct TActorIterator {
    UWorld* world;
    size_t i=0;
    operator bool() const { return i<world->actors.size(); }
    T* operator->() const { return world->actors[i]; }
    T* operator*() const { return world->actors[i]; }
    void operator++() { ++i; }
};
struct FWLGPortal {
    static inline int calls=0;
    static inline float time=-1.f;
    static inline bool live=false, fail=false, hidden=false;
    static inline int flashes=0;
    void Veil(bool b) { assert(live); hidden=b; flashes+=!b; }
    bool Build(UWorld*,UStaticMesh* door,UStaticMesh* hearth,FVector where) {
        assert(!live && door && hearth && where.X==17000);
        ++calls;
        live=true; // A failed build might already have spawned a barrier.
        return !fail;
    }
    void Arrive(FTransform t,float dt) { assert(live && t.p.X==17000); time=dt; }
    void Reset() { live=false; }
};
#include "WLGLastDoor.h"
int main() {
    UWorld w;
    UStaticMesh slab{"SM_WLG_Portal"}, wood{"SM_WLG_Hearth"};
    AActor marker{&w,"WLG_Home",{&slab},{{17000,4500,656}}};
    AActor violet{&w,"WLG_Merge"}, prologue{&w,"WLG_Apartment",{&slab}};
    AActor hearth{&w,"WLG_Apartment",{&wood}};
    w.actors={&marker,&prologue,&hearth,&violet};
    for (auto a:w.actors) FWLGLastDoor::Conceal(a);
    assert(marker.hidden && !marker.collision && violet.hidden && !violet.collision);
    assert(!prologue.hidden && prologue.collision);
    FWLGLastDoor door;
    assert(!door.Reveal(&w,true,{},.04));
    assert(door.Prepare(&w,{}).X==17000);
    assert(!door.Reveal(&w,false,{},.04));
    assert(!door.Reveal(&w,true,{0,901,0},.04));
    assert(!door.Reveal(&w,true,{800,800,0},.04));
    assert(!door.Reveal(&w,true,{0,0,-6000},.04));
    assert(!FWLGPortal::calls && marker.hidden);
    assert(!door.Reveal(&w,true,{900,0,-90},.04));
    assert(FWLGPortal::hidden && door.Age()==0.);
    door.Open(.8f);
    assert(FWLGPortal::time==0.f);
    for(int i=0;i<33;++i) assert(!door.Reveal(&w,true,{2100,0,-90},.04));
    assert(FWLGPortal::hidden);
    assert(door.Reveal(&w,true,{2100,0,-90},.04));
    assert(!FWLGPortal::hidden && FWLGPortal::flashes==1);
    assert(marker.hidden && FWLGPortal::live && FWLGPortal::time==0.f);
    door.Open(.7f);
    assert(door.Reveal(&w,true,{2100,0,-90},.04));
    assert(door.Reveal(&w,true,{100,0,-90},.04));
    assert(FWLGPortal::calls==1 && FWLGPortal::time==.7f);
    assert(FWLGPortal::flashes==1);
    door.Reset();
    assert(door.Age()<0.);
    assert(!FWLGPortal::live && marker.hidden && !door.Reveal(&w,true,{},.04));
    FWLGPortal::fail=true;
    door.Prepare(&w,{});
    assert(door.Reveal(&w,true,{},.04) && !FWLGPortal::live && !marker.hidden);
    assert(door.Reveal(&w,true,{},.04) && FWLGPortal::calls==2);
    door.Open(.1f);
    assert(marker.hidden && !marker.collision);
    door.Reset();
}
"""


class FinalDoor(unittest.TestCase):
    def test_spawn_open_and_fallback(self):
        compile_cpp = runpy.run_path(str(HERE/"test_hunt.py"))["compile_cpp"]
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ("WLGEntrySet.h", "EngineUtils.h"):
                (folder/name).touch()
            (folder/"WLGLastDoor.h").write_bytes((HERE/"WLGLastDoor.h").read_bytes())
            source = folder/"door.cpp"
            source.write_text(PROGRAM, encoding="utf-8")
            exe = folder/("door.exe" if os.name == "nt" else "door")
            compile_cpp(source, exe)
            subprocess.run([exe], cwd=folder, check=True)


if __name__ == "__main__":
    unittest.main()

"""Loft contract tests using the shipped package names and the actual collision layout."""
import math
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
HEADER = (HERE / 'WLGLoft.h').read_text(encoding="utf-8")
ASSETS = HERE.parents[1] / 'Unreal/Content/WLG_Story/Props'


class LoftTest(unittest.TestCase):
    def test_existing_meshes_and_slots(self):
        names = set(re.findall(r'Asset\(TEXT\("(\w+)"\)\)', HEADER))
        self.assertTrue({'Hearth', 'Desk', 'Basket', 'Window', 'Table', 'Chair'} <= names)
        for key in names:
            mesh = ASSETS / key / ('SM_WLG_'+key) / 'StaticMeshes' / ('SM_WLG_'+key+'.uasset')
            self.assertGreater(mesh.stat().st_size, 256, key+' must be checked out with LFS')
        for key, slot in re.findall(r'Slot\((Hearth|Desk),TEXT\("(M_\w+)"\)\)', HEADER):
            folder = ASSETS / key / ('SM_WLG_'+key)
            self.assertTrue((folder / 'Materials' / (slot+'.uasset')).is_file(), slot)
            self.assertIn(slot.encode(), (folder / 'StaticMeshes' / ('SM_WLG_'+key+'.uasset')).read_bytes())
        glass = ASSETS / 'Jar/SM_WLG_Jar/Materials/M_Jar_SodaLime.uasset'
        self.assertIn(b'BLEND_Translucent', glass.read_bytes())

    def test_screen_socket_alignment(self):
        meshes = runpy.run_path(str(HERE/'build_meshes.py'))
        doc, _ = meshes['_read'](meshes['SOURCE']/meshes['catalogue']()['Desk']['GLB'])
        sockets = {n['name']:n['translation'] for n in doc['nodes'] if n['name'].startswith('FX_')}
        self.assertIn('D.Model(Desk,{160.,397.,0.},-90.)', HEADER)
        stream = (HERE / 'WLGStream.h').read_text(encoding="utf-8")
        for name, prefix in [('FX_Screen_L', 'Feed.Attach(Owner,Plane,Material,{'),
                             ('FX_Screen_C', 'const FVector Centre('),
                             ('FX_Chat', 'Chat.Attach(Owner,Plane,Material,{')]:
            coordinates = re.search(re.escape(prefix) + r'([\d., -]+)[})]', stream)
            self.assertIsNotNone(coordinates, name)
            pos = tuple(map(float, coordinates[1].split(',')))
            x, z, y = sockets[name]
            self.assertLess(math.dist((160.+y*100.,397.-x*100.,z*100.), pos), .01)

    @unittest.skipUnless(shutil.which("clang++"), "requires C++20")
    def test_hall_and_stove(self):
        # Compile the actual placement calls against a geometry collector. Only
        # collision boxes matter here, never the number of decorative instances.
        calls = []
        for method in ('Room', 'Stove', 'Kitchen', 'Broadcast'):
            start = HEADER.index('void '+method+'(')
            body = HEADER[start:HEADER.index('\n    }',start)]
            for line in body.splitlines():
                line = line.strip()
                if line.startswith(('Solid(P.', 'D.Block({', 'D.Block(Basket', 'D.Block(Center,{',
                                    'D.Block(Table', 'D.Block(Base')):
                    calls.append(re.sub(r'Solid\(P\.\w+,', 'D.Block(', line))
        self.assertGreaterEqual(len(calls), 12)
        code = r"""
#include <cassert>
#include <cmath>
#include <initializer_list>
#include <vector>
namespace FMath {
double Asin(double a){return asin(a);} double Sqrt(double a){return sqrt(a);}
double Sin(double a){return sin(a);} double Cos(double a){return cos(a);}
}
struct FVector {
    double X,Y,Z;
    FVector operator+(FVector q)const{return {X+q.X,Y+q.Y,Z+q.Z};}
};
struct Bounds { FVector P,Size; };
struct Collector {
    std::vector<Bounds> Boxes;
    void Block(FVector p,FVector s,bool=false){Boxes.push_back({p,s});}
    bool Clear(double x,double y){
        for(auto b:Boxes){
            if (b.P.Z+b.Size.Z*.5<=0. || b.P.Z-b.Size.Z*.5>=176.) continue;
            if (fabs(x-b.P.X)<b.Size.X*.5+32 && fabs(y-b.P.Y)<b.Size.Y*.5+32) return false;
        }
        return true;
    }
} D;
// HOOD
int main(){
    for(double S:{-1.,1.}) for(double X:{-63.,63.}){
        FVector Basket(431.,102.,0.), Center(530.,S*260.,44.), Table(72.,-220.,0.);
        FVector Base=Table+FVector(X,S*79.,0.);
        // COLLIDERS
    }
    for(double x=-555.; x<=330.; x+=2.) assert(D.Clear(x,0.));
    for(double y=0.; y<=291.; y+=2.) assert(D.Clear(160.,y));
    assert(D.Clear(340.,77.));
    assert(D.Clear(-355.,-95.));
    assert(!D.Clear(480.,0.) && !D.Clear(160.,397.) && !D.Clear(-500.,84.));
    assert(D.Clear(635.,0.)); // original player start
    for(int i=0;i<70;++i){
        double h=.69*i/69.;
        auto p=Shell(h,Mouth(h));
        assert(fabs(pow(p.Y/(82.*.84),2)+pow(h/.69,2)-1.)<1e-6);
    }
    // Eye to ember must cross the glass opening below its metal rim.
    double crown=Shell(.69,0.).Z;
    double top=162.+(81.-162.)*(419.-325.)/(461.-325.);
    assert(top<crown-10.);
}
"""
        hood = HEADER[HEADER.index('    static double Mouth'):HEADER.index('    static UStaticMesh* Hood')]
        code = code.replace('// HOOD', hood).replace('// COLLIDERS','\n'.join(calls))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'loft'
            subprocess.run(['clang++','-std=c++20','-x','c++','-','-o',path],text=True,input=code,check=True)
            subprocess.run([path],check=True,cwd=temp)

    @unittest.skipUnless(shutil.which("clang++") and os.environ.get("WLG_UE_SOURCE") and
                         os.environ.get("WLG_UE_SYNTAX_RSP"), "requires Unreal headers and compiler arguments")
    def test_unreal_syntax(self):
        base = Path(os.environ["WLG_UE_SOURCE"])
        rsp = Path(os.environ["WLG_UE_SYNTAX_RSP"]).resolve(strict=True)
        subprocess.run(["clang++", "-fsyntax-only", "@" + str(rsp), "-Werror=c++11-narrowing",
                        "-I", HERE, "-x", "c++", "-"], input='#include "WLGLoft.h"\n',
                       text=True, check=True, cwd=base / "Source" if (base / "Source").is_dir() else base)


if __name__ == '__main__':
    unittest.main()

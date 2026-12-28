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
        self.assertTrue({'Hearth', 'Desk', 'Basket', 'Loft', 'Mat', 'Cup'} <= names)
        for key in names:
            mesh = ASSETS / key / ('SM_WLG_'+key) / 'StaticMeshes' / ('SM_WLG_'+key+'.uasset')
            self.assertGreater(mesh.stat().st_size, 256, key+' must be checked out with LFS')
        for key, slot in re.findall(r'Slot\((Hearth|Desk|Loft),TEXT\("(M_\w+)"\)\)', HEADER):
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
        self.assertIn('Centre = DeskPoint(Centre);', stream)
        self.assertIn('Yaw -= 90.;', stream)
        self.assertIn('WLGStream::DeskPoint(FVector::ZeroVector)', HEADER)
        self.assertIn('D.Model(Desk,{512.,10.,0.},-180.)', HEADER)
        for name, prefix in [('FX_Screen_L', 'Feed.Attach(Owner,Plane,Material,{'),
                             ('FX_Screen_C', 'const FVector Centre('),
                             ('FX_Chat', 'Chat.Attach(Owner,Plane,Material,{')]:
            coordinates = re.search(re.escape(prefix) + r'([\d., -]+)[})]', stream)
            self.assertIsNotNone(coordinates, name)
            pos = tuple(map(float, coordinates[1].split(',')))
            x, z, y = sockets[name]
            self.assertLess(math.dist((160.+y*100.,397.-x*100.,z*100.), pos), .01)

            # Apply the same quarter turn as the socket to the old feed and chat positions.
            self.assertLess(math.dist((512.-x*100.,239.-y*100.,z*100.),
                                      (512.+pos[1]-397.,239.-pos[0]+160.,pos[2])),.01)

    def test_loft_textures_and_units(self):
        reader = runpy.run_path(str(HERE/'build_meshes.py'))['_read']
        root = HERE.parents[1] / 'Blender/Loft'
        doc, data = reader(root/'SM_WLG_Loft.glb')
        self.assertEqual(len(doc['meshes']),1)
        slots = {m['name']:m for m in doc['materials']}
        for key in ('Brick','Honey','Saddle','Walnut','Oak'):
            mat = slots['M_Loft_'+key]['pbrMetallicRoughness']
            self.assertIn('baseColorTexture',mat)
        skyline = slots['M_Loft_Dusk']['emissiveTexture']['index']
        self.assertEqual(doc['images'][doc['textures'][skyline]['source']]['name'], 'T_Loft_Dusk')
        for tex in doc['images']:
            view = doc['bufferViews'][tex['bufferView']]
            offset = view.get('byteOffset',0)
            self.assertEqual(data[offset:offset+view['byteLength']],(root/(tex['name']+'.png')).read_bytes())
        for prim in doc['meshes'][0]['primitives']:
            self.assertIn('TEXCOORD_0',prim['attributes'])
        brick = next(p for p in doc['meshes'][0]['primitives']
                     if doc['materials'][p['material']]['name']=='M_Loft_Brick')
        bounds = doc['accessors'][brick['attributes']['POSITION']]
        self.assertAlmostEqual(bounds['min'][0],-5.,delta=.02)
        self.assertAlmostEqual(bounds['max'][0],5.65,delta=.02)
        self.assertAlmostEqual(bounds['max'][1],5.,delta=.14)
        self.assertAlmostEqual(bounds['max'][2]-bounds['min'][2],9.,delta=.03)

    def test_hall_and_stove(self):
        # Exercise the actual Solid calls against a capsule on the new walking route.
        calls = [ln.strip() for ln in HEADER.splitlines() if ln.strip().startswith('Solid({')]
        self.assertGreaterEqual(len(calls),23)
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
    auto Solid = [&](FVector p,FVector s,bool interactive=false){
        D.Block({565.-p.X,450.-p.Y,p.Z},s,interactive);
    };
    // COLLIDERS
    auto walk=[](double x,double y,double x2,double y2){
        for(int i=0;i<=1000;++i){
            const auto t=i*.001;
            assert(D.Clear(x+(x2-x)*t,y+(y2-y)*t));
        }
    };
    walk(325.,-235.,407.,239.);    // basket to streaming rig
    walk(407.,239.,-186.,304.);    // aisle in front of the television
    walk(-186.,304.,-355.,0.);     // around the end of the partition
    walk(-355.,0.,-370.,-78.);     // shelf with the radio
    walk(-355.,0.,-555.,0.);       // through the original doorway
    assert(!D.Clear(480.,-235.) && !D.Clear(512.,239.) && !D.Clear(512.,10.));
    assert(!D.Clear(175.,132.) && !D.Clear(-74.,26.) && !D.Clear(-500.,84.));
    assert(D.Clear(635.,0.));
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
        compiler = runpy.run_path(str(HERE/'test_hunt.py'))['compile_cpp']
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/('loft.exe' if os.name=='nt' else 'loft')
            source = Path(temp)/'loft.cpp'
            source.write_text(code, encoding="utf-8")
            compiler(source,path)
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

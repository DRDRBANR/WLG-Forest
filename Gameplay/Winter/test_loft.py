"""Loft contract tests using the shipped package names and the actual collision layout."""
import math
import os
from pathlib import Path
import re
import runpy
import shutil
import struct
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
        for key in ('Brick','Honey','Saddle','Walnut','Oak','Wool','Peel'):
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

    def test_sink_clearance(self):
        # Vertical probes in the actual game GLB. An old pair of z=87 faces
        # on the bowl and cabinet, and overlapping z=93 lips, both flickered.
        read = runpy.run_path(str(HERE/'build_meshes.py'))['_read']
        doc, blob = read(HERE.parents[1] / 'Blender/Loft/SM_WLG_Loft.glb')

        def values(index, kind):
            acc = doc['accessors'][index]
            view = doc['bufferViews'][acc['bufferView']]
            start = view.get('byteOffset', 0) + acc.get('byteOffset', 0)
            return memoryview(blob)[start:start + view['byteLength']].cast(kind)

        triangles = []
        for part in doc['meshes'][0]['primitives']:
            mat = doc['materials'][part['material']]['name'].removeprefix('M_Loft_')
            if mat not in ('Walnut','Stone','Steel','Graphite'):
                continue
            v = values(part['attributes']['POSITION'], 'f')
            for ids in struct.iter_unpack('<III', values(part['indices'], 'I')):
                if not 2.10 < v[3*ids[0]] < 2.90 and mat not in ('Walnut','Stone'):
                    continue
                tri = [(565-100*v[3*i], 450-100*v[3*i+2], 100*v[3*i+1]) for i in ids]
                if min(p[0] for p in tri) < 351 and max(p[0] for p in tri) > 279:
                    triangles.append((mat, *tri))

        def probe(x, y):
            hits = []
            for mat, (a,b,c), (d,e,f), (g,h,i) in triangles:
                det = (e-h)*(a-g)+(g-d)*(b-h)
                if abs(det) < 1e-6:
                    continue
                u = ((e-h)*(x-g)+(g-d)*(y-h))/det
                v = ((h-b)*(x-g)+(a-g)*(y-h))/det
                if min(u,v,1-u-v) > 1e-6:
                    z = u*c+v*f+(1-u-v)*i
                    if z <= 94:
                        hits.append((z,mat))
            return sorted(hits,reverse=True)

        for x,y in ((302.3,856.2), (313.7,862.3), (338.3,870.1)):
            (floor,metal), (support,wood), *_ = probe(x,y)
            self.assertEqual((metal,wood), ('Steel','Walnut'))
            self.assertGreater(floor-support, 3)
            self.assertGreater(92-floor, 15)
        for x in (281.83,348.15):
            for y in (846.84,881.22):
                (rim,metal), (below,_), *_ = probe(x,y)
                self.assertEqual(metal,'Steel')
                self.assertGreater(rim-below,.45)

    def test_wlg_sign_orientation_and_opening_view(self):
        read = runpy.run_path(str(HERE/'build_meshes.py'))['_read']
        doc, blob = read(HERE.parents[1] / 'Blender/Loft/SM_WLG_Loft.glb')
        folder = ASSETS / 'Loft/SM_WLG_Loft'
        mesh = (folder/'StaticMeshes/SM_WLG_Loft.uasset').read_bytes()

        def surface(slot):
            self.assertIn(slot.encode(), mesh)
            self.assertTrue((folder/'Materials'/(slot+'.uasset')).is_file())
            prim, = [p for p in doc['meshes'][0]['primitives']
                     if doc['materials'][p['material']]['name'] == slot]
            acc = doc['accessors'][prim['attributes']['POSITION']]
            view = doc['bufferViews'][acc['bufferView']]
            start = view.get('byteOffset', 0) + acc.get('byteOffset', 0)
            # Blender's exported axes are X, Z, Y, in metres.
            return [(100*x,100*y,100*z) for x,z,y in
                    struct.iter_unpack('<fff', blob[start:start+12*acc['count']])]

        # The two flex runs must keep their HDR output and round profile.
        extension = 'KHR_materials_emissive_strength'
        self.assertIn(extension, doc['extensionsUsed'])
        for key in ('Crimson', 'Opal'):
            mat, = [m for m in doc['materials'] if m['name'] == 'M_Loft_'+key]
            self.assertGreater(mat['extensions'][extension]['emissiveStrength'] *
                               max(mat['emissiveFactor']), 1.)
            if key == 'Crimson':
                tex = doc['textures'][mat['emissiveTexture']['index']]
                self.assertEqual(doc['images'][tex['source']]['name'], 'T_Loft_Flex')
                self.assertTrue((folder/'Textures/T_Loft_Flex.uasset').is_file())
                self.assertIn(b'T_Loft_Flex', (folder/'Materials/M_Loft_Crimson.uasset').read_bytes())
        red = surface('M_Loft_Crimson')
        opal = surface('M_Loft_Opal')
        for points in (red,opal):
            depths = [y for x,y,z in points]
            self.assertGreater(max(depths)-min(depths), 2.)
            self.assertGreater(min(depths), -449.)
            self.assertLess(max(depths), -440.)
        left, right = min(p[0] for p in red), max(p[0] for p in red)
        self.assertGreater(right-left, 110.)
        # The four buttons are hollow rings in the upper right, not flat discs.
        for cx in (254.63,266.72):
            for cz in (291.4,303.49):
                ring = [math.hypot(x-cx,z-cz) for x,y,z in opal
                        if abs(x-cx)<6. and abs(z-cz)<6.]
                self.assertTrue(ring)
                self.assertGreater(min(ring), 2.7)
                self.assertLess(max(ring), 5.3)
        depth = min(y for x,y,z in red)
        # Cast both pendant cords onto the brick wall from either end of
        # the opening move. The sign must remain inside that gap.
        for x,y in [(-27.43,313.45), (17.21,234.40)]:
            cords = [x+(lamp-x)*(depth-y)/(-192.-y) for lamp in (99.,215.)]
            self.assertLess(cords[0], left)
            self.assertGreater(cords[1], right)

    def test_warm_lamps_and_bathroom_clearance(self):
        lights = HEADER.split("static void WarmSpot(", 1)[1].split("static void Room(", 1)[0]
        self.assertEqual(lights.count("WarmSpot(D,"), 2)
        self.assertIn("ReadingSconce(D,P);", HEADER)
        self.assertIn("BathLantern(D,P);", HEADER)
        self.assertIn("SetIntensityUnits(ELightUnits::Candelas)", lights)
        cd = float(re.search(r"SetIntensity\(([.0-9]+)f\)", lights)[1])
        self.assertAlmostEqual(cd, .45 * 1.20)
        rgb = re.search(r"SetLightColor\(\{([^}]+)\}", lights)[1]
        r, g, b = [float(x.rstrip("f")) for x in rgb.split(",")]
        self.assertTrue(r > g > b > 0)

        # The walnut lintel is 16 cm high, immediately above the door leaf.
        plan = (HERE.parents[1]/"Blender/Loft/architecture.py").read_text("utf-8")
        self.assertIn("B('Walnut',(735,690,220),(21,102,16))", plan)
        lamp = lights.split("static void BathLantern(", 1)[1]
        self.assertIn("Mount(565.-724.5,450.-690.,222.)", lamp)
        self.assertNotIn("D.Block(", lamp)
        reach = float(re.search(r"Arm=Mount\+FVector\(([.0-9]+),", lamp)[1])
        drop, trim = [float(x) for x in re.findall(r"-FVector\(0\.,0\.,([.0-9]+)\);", lamp)[:2]]
        foot = (565.-724.5+reach, 450.-690., 222.-drop-trim)
        self.assertGreater(foot[2]-.93, 212.)
        self.assertLess(222.+4.4, 228.)
        self.assertIn("WarmSpot(D,Foot,(Centre-Foot).Rotation(),12.f,23.f,3.f)", lamp)
        # Both ends of the moving lever stay inside the soft core of the beam.
        axis = (-155.-foot[0], -211.7-foot[1], 101.-foot[2])
        for angle in (0., math.radians(3.1)):
            for offset in (0., 15.95):
                ray = (axis[0], -204.-offset*math.cos(angle)-foot[1],
                       101.-offset*math.sin(angle)-foot[2])
                self.assertLess(math.hypot(*ray), 145.)
                self.assertGreater(sum(a*b for a,b in zip(axis,ray)),
                                   math.cos(math.radians(12))*math.hypot(*axis)*math.hypot(*ray))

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

"""CPU contract for the generated cabin and the isolated Interchange bake."""
from pathlib import Path
from types import SimpleNamespace
import re
import runpy
import struct
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
BAKE = runpy.run_path(str(HERE/'import_cabin.py'))
READ = runpy.run_path(str(HERE/'build_meshes.py'))['_read']


def texture(doc, mat):
    index = mat['pbrMetallicRoughness']['baseColorTexture']['index']
    return doc['images'][doc['textures'][index]['source']]['name']


class CabinFinish(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc, cls.raw = READ(BAKE['SOURCE'])
        cls.materials = {m['name']:m for m in cls.doc['materials']}

    def vertices(self, key, attr='POSITION'):
        for p in self.doc['meshes'][0]['primitives']:
            if self.doc['materials'][p['material']]['name'] != 'M_Cabin_'+key:
                continue
            acc = self.doc['accessors'][p['attributes'][attr]]
            view = self.doc['bufferViews'][acc['bufferView']]
            start = view.get('byteOffset', 0) + acc.get('byteOffset', 0)
            fmt = '<fff' if attr == 'POSITION' else '<ff'
            end = start + struct.calcsize(fmt)*acc['count']
            data = struct.iter_unpack(fmt, memoryview(self.raw)[start:end])
            if attr == 'POSITION':
                yield from ((100*x,100*y,100*z) for x,z,y in data)
            else:
                yield from data

    def test_instanced_slots_and_grain(self):
        names = set()
        for file in ('WLGComputer.h','WLGCabinDoor.h'):
            source = (HERE/file).read_text('utf-8')
            names.update(re.findall(r'Slot\(TEXT\("(M_Cabin_\w+)"\)\)', source))
        self.assertEqual(names, {'M_Cabin_'+key for key in BAKE['INSTANCED']})
        self.assertTrue(names <= self.materials.keys())
        self.assertEqual({t['name'] for t in self.doc['images']}, BAKE['TEXTURES'])
        for key in ('Oak','Walnut','Rafter'):
            target = 'T_Cabin_Walnut' if key == 'Walnut' else 'T_Cabin_Oak'
            self.assertEqual(texture(self.doc,self.materials['M_Cabin_'+key]), target)
            dimensions = list(zip(*self.vertices(key,'TEXCOORD_0')))
            self.assertEqual(len(dimensions),2)
            for dim in dimensions:
                self.assertGreaterEqual(min(dim), 0.)
                self.assertLessEqual(max(dim), 1.)
                self.assertGreater(max(dim)-min(dim), .8)
        door, _ = READ(BAKE['SOURCE'].with_name('SM_WLG_CabinDoor.glb'))
        for m in door['materials']:
            shared = self.materials[m['name'].replace('M_CabinDoor_', 'M_Cabin_')]
            if 'baseColorTexture' in m['pbrMetallicRoughness']:
                self.assertEqual(texture(door,m), texture(self.doc,shared))

    def test_save_and_recheck_local_usage(self):
        folder = '/Game/Props/Cabin'
        class Instance:
            def get_path_name(self):
                return folder+'/Materials/Test'
        mats = {'M_Cabin_'+k:Instance() for k in BAKE['INSTANCED']}
        flags, saved = set(), []
        editor = SimpleNamespace(
            has_material_usage=lambda m,u: (m,u) in flags,
            set_material_usage_override=lambda m,u,a,b: a and b and flags.add((m,u)))
        lib = SimpleNamespace(save_loaded_asset=lambda m,dirty: saved.append(m) is None)
        ue = SimpleNamespace(MaterialInstanceConstant=Instance,MaterialEditingLibrary=editor,
                             EditorAssetLibrary=lib, MaterialUsage=SimpleNamespace(
                                 MATUSAGE_INSTANCED_STATIC_MESHES='ISM'), log=lambda msg: None)
        prepare = BAKE['prepare_instances']
        prepare(ue,mats,folder)
        prepare(ue,mats,folder)
        self.assertCountEqual(saved, mats.values())
        with self.assertRaisesRegex(RuntimeError,'cabin-local'):
            prepare(ue,mats,folder+'Other')
        flags.clear()
        editor.set_material_usage_override = lambda *args: None
        with self.assertRaisesRegex(RuntimeError,'unavailable'):
            prepare(ue,mats,folder)
        lib.save_loaded_asset = lambda *args: False
        with self.assertRaisesRegex(RuntimeError,'save'):
            prepare(ue,mats,folder)

    def test_glass_and_placement(self):
        pane = self.materials['M_Cabin_Pane']
        self.assertEqual(pane['alphaMode'],'BLEND')
        self.assertTrue(pane['doubleSided'])
        self.assertTrue(0 < pane['pbrMetallicRoughness']['baseColorFactor'][3] < .3)
        for key in ('Mantle','Cinder'):
            ext = self.materials['M_Cabin_'+key]['extensions']
            self.assertGreater(ext['KHR_materials_emissive_strength']['emissiveStrength'], 1)
        glass = list(self.vertices('Pane'))
        flame = list(self.vertices('Mantle'))
        for x,y,z,s in ((-96,-292,58,1),(91,310,74,.76),(-218,54,186,.88),
                        (101,0,204,1),(545,-193,208,1),(545,193,208,1)):
            def heights(points):
                return [(c-z)/s for a,b,c in points if abs(a-x)<8*s and abs(b-y)<8*s
                        and z<c<z+26*s]
            wall, wick = heights(glass), heights(flame)
            self.assertLess(min(wall), min(wick))
            self.assertGreater(max(wall), max(wick))
            self.assertTrue(min(wick) < 15 < max(wick))
        for x,y,h in ((47,323,26),(60,327,21*.86),(118,312,28*1.06)):
            zs = [c for a,b,c in glass if abs(a-x)<5.5 and abs(b-y)<5.5]
            self.assertAlmostEqual(min(zs),74,places=3)
            self.assertAlmostEqual(max(zs),74+h,places=3)
        for key,y in (('Teal',239),('Wine',272)):
            cloth = [(a,b,c) for a,b,c in self.vertices(key)
                     if -230<a<-221 and abs(b-y)<15 and 90<c<190]
            self.assertAlmostEqual(max(c for a,b,c in cloth),187.04,places=2)
            self.assertLess(min(c for a,b,c in cloth),120)
            self.assertGreater(max(b for a,b,c in cloth),y+9)

    def test_computer_chair(self):
        # The old procedural chair had detached finials. Check the actual
        # imported positions, in cm, against the runtime blocking box and CRT.
        code = (HERE/'WLGComputer.h').read_text('utf-8')
        self.assertIn('Seat->SetRelativeLocation({241.,-216.,42.})', code)
        self.assertIn('Seat->SetBoxExtent({22.,23.,42.})', code)
        self.assertNotIn('Part(Ball,Jade,{241.,-218.', code)
        def chair(name):
            return [(x,y,z) for x,y,z in self.vertices(name)
                    if 205 < x < 280 and -254 < y < -175 and -.1 < z < 150]
        wood, oak, caps = map(chair, ('Walnut','Oak','Graphite'))
        points = wood + oak + caps + chair('Teal') + chair('Brass') + chair('Ochre')
        self.assertTrue(all(219 <= x <= 263 and -239 <= y <= -193 and 0 <= z < 97
                            for x,y,z in points))
        for x in (224,258):
            for y in (-234,-198.5):
                sole = [h for a,b,h in caps if abs(a-x)<3 and abs(b-y)<3]
                self.assertAlmostEqual(min(sole), 0, places=3)
                self.assertGreater(max(sole), 1.2)
            # A finial covers the tip of each tilted post.
            for part in (wood,oak):
                self.assertTrue(any(abs(a-x)<2.9 and abs(b+196.1)<2.9 and h>89.8
                                    for a,b,h in part))
        for dx in (-11.6,-5.8,0,5.8,11.6):
            tip = 82+3.25*(1-(dx/17)**2)
            # Sample both sides of each tenon. The decorative bead runs
            # parallel to the upper joint and must not count as a spindle.
            for joint,radius in ((50,1.32),(64,.92),(tip,1.25)):
                y = -198.5+.05*(joint-42)
                ring = [b-y for a,b,h in oak if abs(h-joint)<.1
                        and abs((a-241-dx)**2+(b-y)**2+(h-joint)**2-radius**2)<.01]
                self.assertEqual(len(ring), 14)
                self.assertLess(min(ring), -.8)
                self.assertGreater(max(ring), .8)
                self.assertLess(abs(max(ring)+min(ring)), .01)

    def test_wool_throw_and_fringe(self):
        def cloth(name):
            return [(x,y,z) for x,y,z in self.vertices(name)
                    if 23<x<86 and -316<y<-260 and 3<z<55]
        wool = cloth('Rug')
        self.assertGreater(max(z for x,y,z in wool), 50)
        self.assertLess(min(z for x,y,z in wool), 13)
        self.assertLess(max(y for x,y,z in wool), -265.5)  # bench collision edge
        # Count separated tassels below the band and above the floor.
        tips = sorted(x for x,y,z in cloth('Cream') if z<8)
        self.assertTrue(tips)
        self.assertEqual(1+sum(b-a>1.5 for a,b in zip(tips,tips[1:])), 13)
        self.assertGreater(min(z for x,y,z in cloth('Cream')), 4)

    def test_fire_at_standing_height(self):
        header = (HERE/'WLGCabinFire.h').read_text('utf-8')
        furnace = header[header.index('namespace WLGCabinFurnace'):header.index('// One small dynamic')]
        program = '#include <cmath>\n#include <cassert>\n'+furnace+r"""
int main() {
    using namespace WLGCabinFurnace;
    for (int k=0;k<32;++k) {
        int near=0;
        for (int i=0;i<Count;++i) {
            for (int j=0;j<=Rows;++j) for (int s=-1;s<=1;++s) {
                auto p=Tongue(i,double(j)/Rows,s,k*.127);
                assert(p.X<20. && p.X>-46. && std::abs(p.Y)<29.);
                assert(p.Z>=-6. && p.Z<34.);
            }
            // In local coordinates the eye is at (59,0,106), front lip at X=20.
            auto c=Tongue(i,.35,0,k*.127);
            double t=(20.-c.X)/(59.-c.X);
            if (c.Z+t*(106.-c.Z)<31. && std::abs(c.Y*(1.-t))<14.) ++near;
        }
        assert(near>=2);
    }
}
"""
        with tempfile.TemporaryDirectory() as work:
            src = Path(work)/'fire.cpp'
            exe = Path(work)/'fire.exe'
            src.write_text(program,encoding='utf-8')
            runpy.run_path(str(HERE/'test_hunt.py'))['compile_cpp'](src,exe)
            subprocess.run([exe],cwd=work,check=True)


if __name__ == '__main__':
    unittest.main()

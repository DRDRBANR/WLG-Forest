"""Measure the runtime drapes against the actual flattened GLBs, in UE cm."""
from pathlib import Path
import re
import runpy
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
MESHES = runpy.run_path(str(HERE/'build_meshes.py'))
CODE = (HERE/'WLGLaundry.h').read_text(encoding='utf-8')


class LaundryTest(unittest.TestCase):
    def test_clothes_clear_picked_items(self):
        with tempfile.TemporaryDirectory() as tmp:
            models = MESHES['prepare'](Path(tmp))
            doc, binary = MESHES['_read'](models['Dryer'][0])
        rails = set()
        for prim in doc['meshes'][0]['primitives']:
            acc = doc['accessors'][prim['attributes']['POSITION']]
            view = doc['bufferViews'][acc['bufferView']]
            start = view.get('byteOffset', 0)
            for x,z,y in MESHES['XYZ'].iter_unpack(binary[start:start+view['byteLength']]):
                rails.add(tuple(round(v*100, 2) for v in (x,y,z)))
        rows = re.findall(r'\{\s*([-.,\d ]+),\s*TEXT\("(\w+)"\),\s*TEXT\("(\w+)"\)',CODE)
        self.assertEqual(len(rows),5)
        lo,hi = models['Shirt'][1:3]
        occupied = []
        for coords,folder,dye in rows:
            x,y,z,yaw,depth = map(float,coords.split(','))
            # Both ends of the supporting rail must exist, with the cloth
            # centred on the crown. The braces occupy the outer 12 cm.
            for side in (-1,1):
                self.assertIn((x, side*(59.75 if x == -31.8 else 56.95),z),rails)
            self.assertLess(max(abs(y+lo[1]),abs(y+hi[1])),45.)
            self.assertGreater(z+lo[2],16.)
            span = sorted(x+t*depth*(1 if yaw == 0 else -1) for t in (lo[0],hi[0]))
            occupied.append(span)
        # Compare X intervals with the real front shirt and rotated net.
        front = min(31.8+lo[0],34.7-models['Net'][2][0])
        occupied.sort()
        for (_,right),left in zip(occupied,[a for a,_ in occupied[1:]]+[front]):
            self.assertGreater(left-right,.3)
        self.assertIn((30.8,92.1,116.5), rails)
        center = re.search(r'FVector Center\((.*?)\);',CODE)
        x,y,z = map(float,center[1].split(','))
        self.assertLess(abs(x)+11.6,30.8)
        self.assertGreater(y-1.95,models['Dryer'][2][1])
        self.assertAlmostEqual(z+11.08-.155,116.5,delta=.05)
        for folder,dye in re.findall(r'TEXT\("(\w+)"\),\s*TEXT\("(M_\w+)"\)',CODE):
            path = HERE.parents[1]/'Unreal/Content/WLG_Story/Props'/folder/('SM_WLG_'+folder)/'Materials'
            self.assertTrue((path/(dye+'.uasset')).is_file(),dye)

    def test_matching_cuffs(self):
        stitches = re.findall(r'"([.#]{16})"',CODE)
        self.assertEqual(len(stitches),12)
        self.assertEqual(stitches,re.findall(r'"([.#]{16})"',(HERE/'WLGHands.h').read_text(encoding='utf-8')))


if __name__ == '__main__':
    unittest.main()

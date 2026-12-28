"""GLB checks in the viewer's frame. View towards -X, +Z up and -Y right."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import story_sign as sign
from check import read
from generate import cross, dot, sub
from winter_conifers import check_uv


class SignTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        path = sign.meshes(folder.name)
        doc, models = read(path)
        check_uv(doc,path)
        cls.parts = {slot: (list(struct.iter_unpack('<3f',p)), list(struct.iter_unpack('<3f',n)))
                     for slot,p,n in models['StoryMillSign']}

    def test_scale_and_winding(self):
        self.assertEqual(self.parts.keys(),sign.COLORS.keys())
        width = [y for pts,_ in self.parts.values() for _,_,y in pts]
        self.assertLess(max(width)-min(width),1.55)
        self.assertLess(min(z for _,z,_ in self.parts['TaigaBark'][0]),-.25)
        self.assertGreater(min(z for _,z,_ in self.parts['TaigaSnow'][0]),1.47)
        for key,(points,normals) in self.parts.items():
            for i in range(0,len(points),3):
                a,b,c = points[i:i+3]
                face = cross(sub(b,a),sub(c,a))
                self.assertGreater(dot(face,normals[i]),0,key)

    def test_inscription(self):
        self.assertEqual(sign.TEXT,'к лесопилке')
        ink,normals = self.parts['Whitewash']
        self.assertTrue(all(x > .999 for x,y,z in normals))
        self.assertTrue(all(1.31 < z < 1.49 and x > .118 for x,z,y in ink))
        # Merge overlapping triangle projections along the reading axis. Each
        # letter stays separate. Only the gap after the first letter is a space.
        spans = []
        for start in range(0,len(ink),3):
            xs = [-y for _,_,y in ink[start:start+3]]
            spans.append((min(xs),max(xs)))
        glyphs = []
        for lo,hi in sorted(spans):
            if not glyphs or lo > glyphs[-1][1]:
                glyphs.append([lo,hi])
            else:
                glyphs[-1][1] = max(glyphs[-1][1],hi)
        self.assertEqual(len(glyphs),10)
        gaps = [b[0]-a[1] for a,b in zip(glyphs,glyphs[1:])]
        self.assertGreater(gaps[0],1.6*max(gaps[1:]))
        self.assertGreater(min(gaps),.009)


if __name__ == '__main__':
    unittest.main()

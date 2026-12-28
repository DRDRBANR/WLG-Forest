"""Exercise the same GLBs used by the Story import, in the mill's local frame."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import story_mill
from check import read
from generate import cross, dot, sub

DATA=Path(__file__).resolve().parents[1]/'Data/Boreal'


def triangles(key):
    _,meshes=read(DATA/(key+'.glb'))
    for slot,p,n in meshes[key]:
        points=list(struct.iter_unpack('<3f',p))
        normals=list(struct.iter_unpack('<3f',n))
        for i in range(0,len(points),3):
            a,b,c=points[i:i+3]
            if dot(cross(sub(b,a),sub(c,a)),normals[i])<=0:
                raise AssertionError((key,slot,'inside-out triangle'))
            yield slot,tuple((x,y,z) for x,z,y in (a,b,c))


def overlaps(pts,lower,upper):
    return all(min(v)<hi and max(v)>lo for v,lo,hi in zip(zip(*pts),lower,upper))


class MillTest(unittest.TestCase):
    def test_export_matches_package_sources(self):
        with tempfile.TemporaryDirectory() as folder:
            story_mill.build(folder)
            for key in story_mill.NAMES:
                name=key+'.glb'
                self.assertTrue((Path(folder)/name).read_bytes()==(DATA/name).read_bytes(),key)

    def test_open_bay_and_through_gate(self):
        for slot,face in triangles('StoryMillHall'):
            # No wall, low truss or loose lumber on a two-metre-wide
            # approach. A walking capsule fits through the grille opening.
            self.assertFalse(overlaps(face,(2.86,-1.,.11),(7.7,1.,2.2)),(slot,face))
            self.assertFalse(overlaps(face,(2.30,-.60,.11),(2.86,.60,2.2)),(slot,face))
        gate=[p for _,face in triangles('StoryMillGrille') for p in face]
        self.assertLess(min(p[1] for p in gate),-.8)
        self.assertGreater(max(p[1] for p in gate),.8)
        self.assertGreater(min(p[1] for p in gate)+1.83,.80)

    def test_load_fits_and_lock_is_visible(self):
        for _,face in triangles('StoryMillLogs'):
            for x,y,z in face:
                self.assertLess(abs(y),.27)
                self.assertLess(x+1.83,2.60)
                self.assertLess(z+.67,1.15)
        for _,face in triangles('StoryMillLock'):
            self.assertGreater(min(p[0] for p in face)+2.86,2.80)

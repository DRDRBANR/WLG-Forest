"""Verify the exported geometry and its fit on the actual Story triangles."""
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Tools'))
import boreal
import story_woodland as wood
from check import read
from winter_conifers import check_uv


class ForestFloorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)
        cls.spec = json.loads((ROOT/'Data/Maps/Story.json').read_text(encoding='utf-8-sig'))
        with patch.object(boreal.geo,'OUT'), patch.object(boreal.geo,'rng'):
            cls.doc = boreal.build(cls.spec,cls.folder)
        cls.props = [o for o in cls.doc['objects'] if o['mesh'] in wood.KEYS]

    def test_variant_meshes_and_materials(self):
        wood.meshes(self.folder)
        for key in wood.KEYS:
            with self.subTest(key=key):
                path = self.folder/(key+'.glb')
                doc,meshes = read(path)
                check_uv(doc,path)
                self.assertIn('TaigaSnow',{s for s,p,n in meshes[key]})
                for slot,points,normals in meshes[key]:
                    self.assertIn(slot,wood.COLORS)
                    p = np.frombuffer(points,'<f4').reshape(-1,3,3)
                    n = np.frombuffer(normals,'<f4').reshape(-1,3,3)
                    self.assertLess(np.hypot(p[:,:,0],p[:,:,2]).max(),wood.RADIUS[key[5:-1]])
                    face = np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
                    self.assertTrue(((face*n.mean(axis=1)).sum(axis=1)>0).all())

    def test_spatial_clearance(self):
        self.assertEqual(set(wood.KEYS),{o['mesh'] for o in self.props})
        self.assertTrue(set(wood.LEGACY).isdisjoint(self.doc['counts']))
        occupied = []
        for obj in self.doc['objects']:
            key = obj['mesh']
            if key.startswith(('Pine','Fir','YoungFir')):
                occupied.append([*obj['p'][:2],(.47 if key!='YoungFir' else .79)*obj['s'][0]])
        occupied.extend([*o['xy'],o['clear']] for o in self.spec['story']['props'].values())
        occupied.append([*self.spec['story']['mill_sign']['xy'],2.4])
        xy = np.asarray([o['p'][:2] for o in self.props])
        radius = np.asarray([wood.RADIUS[o['mesh'][5:-1]]*max(o['s'][:2]) for o in self.props])
        for other in np.array_split(np.asarray(occupied),20):
            gaps = np.linalg.norm(xy[:,None]-other[:,:2],axis=2)-radius[:,None]-other[:,2]
            self.assertGreater(gaps.min(),-.001)
        gaps = np.linalg.norm(xy[:,None]-xy,axis=2)-radius[:,None]-radius
        np.fill_diagonal(gaps,np.inf)
        self.assertGreater(gaps.min(),.039)
        for line in self.doc['paths']:
            p = np.asarray(line)[:,:2]
            u,v = p[:-1],np.diff(p,axis=0)
            rel = xy[:,None]-u
            t = (rel*v).sum(axis=2)/(v*v).sum(axis=1)
            dist = np.linalg.norm(rel-np.clip(t,0,1)[:,:,None]*v,axis=2)
            self.assertGreater((dist-radius[:,None]).min(),1.)

    def test_log_and_rock_contact(self):
        # Sample the two triangles of each exported cell independently.
        glb = (self.folder/'Land_Story.glb').read_bytes()
        begin = 28+int.from_bytes(glb[12:16],'little')
        w,h = 2*boreal.W+1,2*boreal.H+1
        land = np.frombuffer(glb,'<f4',count=w*h*3,offset=begin).reshape(h,w,3)[:,:,1]
        def surface(x,y):
            x,y = x+boreal.W,y+boreal.H
            i,j = int(x),int(y)
            a,b = x-i,y-j
            if a+b<=1:
                return land[j,i]*(1-a-b)+land[j,i+1]*a+land[j+1,i]*b
            return land[j+1,i+1]*(a+b-1)+land[j,i+1]*(1-b)+land[j+1,i]*(1-a)
        for obj in self.props:
            key = obj['mesh']
            x,y,z = obj['p']
            s = obj['s'][2]
            self.assertLessEqual(z,surface(x,y)+.0001)
            if key.startswith('StoryBoulder'):
                self.assertAlmostEqual(surface(x,y)-z,.11*s,delta=.0001)
            if key.startswith('StoryFallen'):
                a = math.radians(obj['yaw'])
                span = (1.24 if key.endswith('A') else 1.54)*s
                heights = [surface(x+t*math.cos(a),y+t*math.sin(a))
                           for t in np.linspace(-span,span,65)]
                self.assertLess(z-min(heights),.043*s)
                self.assertLess(max(heights)-z,.215*s)


if __name__=='__main__':
    unittest.main()

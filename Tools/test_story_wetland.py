"""Verify the L_Story reed meshes, shore contact and free duck exits."""
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"Tools"))
import crown
import generate
import story_wetland as wetland


class WetlandTest(unittest.TestCase):
    def setUp(self):
        self.spec = json.loads((ROOT/"Data/Maps/Story.json").read_text(encoding="utf-8"))
        self.lake = self.spec["lake"]
        self.water = self.lake["water"]
        self.pier = self.spec["story"]["props"]["jaeger"]["xy"]

    def shore(self,x,y):
        cx,cy = self.lake["xy"]
        sx,sy = self.lake["scale"]
        return generate.shore((x-cx)/sx+2,(y-cy)/sy-4)

    def ground(self,x,y):
        # A sloping shore, submerged on one side and banked on the other.
        return self.water+4.*(self.shore(x,y)-1.)

    def distance(self,x,y):
        return max(0.,math.dist((x,y),self.pier)-4.9)

    def test_mesh_buffers_and_foliage(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder)
            wetland.meshes(dest)
            for key in wetland.KEYS+wetland.THICKETS:
                path = dest/(key+".glb")
                doc,models = crown.read(path)
                crown.check_uv(doc,path)
                self.assertEqual(list(models),[key])
                self.assertTrue(doc["materials"][1]["doubleSided"])
                if key in wetland.THICKETS:
                    self.assertEqual(tuple(slot for slot,_,_ in models[key]),crown.SLOTS)
                else:
                    self.assertEqual(doc["materials"][1]["name"],"RushGold")
                    self.assertIn("FloeSnow",{slot for slot,_,_ in models[key]})
                xyz = np.vstack([np.frombuffer(p,dtype="<f4").reshape(-1,3)
                                 for _,p,_ in models[key]])
                self.assertLess(xyz[:,1].min(),-.15)
                self.assertGreater(xyz[:,1].max(),.48 if key=="StorySedge" else 1.3)
                for _,p,n in models[key]:
                    a,b,c = np.frombuffer(p,dtype="<f4").reshape(-1,3,3).transpose(1,0,2)
                    normals = np.frombuffer(n,dtype="<f4").reshape(-1,3,3).mean(axis=1)
                    self.assertTrue((np.sum(np.cross(b-a,c-a)*normals,axis=1)>0).all())

    def test_shore_and_cover(self):
        objects = [dict(mesh="FrostReed")]
        ducks = wetland.dress(objects,self.spec,self.ground,self.distance,self.shore)
        self.assertEqual(set(o["mesh"] for o in objects),set(wetland.KEYS+wetland.THICKETS))
        self.assertEqual(len(ducks),3)
        for obj in objects:
            x,y,z = obj["p"]
            self.assertTrue(.89 < self.shore(x,y) < 1.061)
            self.assertGreater(math.dist((x,y),self.pier),5.6)
            dz = max(self.water,self.ground(x,y))-z
            self.assertTrue(.01 < dz < .16)
        for duck in ducks:
            x,y,z = duck["p"]
            self.assertEqual(z,self.water)
            self.assertLess(self.ground(x,y),z-.04)
            # A 43 cm duck has cover to either side and room to walk onto
            # the lake. Check at least 1.8 m of clear ice in that direction.
            a = math.atan2(self.shore(x,y+.1)-self.shore(x,y-.1),
                           self.shore(x+.1,y)-self.shore(x-.1,y))
            cover = [o for o in objects if math.dist((x,y),o["p"][:2]) < 1.35]
            self.assertGreaterEqual(sum(o["mesh"]!="StorySedge" for o in cover),4)
            self.assertIn("StorySedge",[o["mesh"] for o in cover])
            for f in (0.,.45,.9,1.35,1.8):
                p = (x-f*math.cos(a),y-f*math.sin(a))
                self.assertGreater(min(math.dist(p,o["p"][:2]) for o in objects),.78)
        # A pressure ridge and the old reed scatter must not reappear under a duck.
        objects.append(dict(mesh="IceShards",p=ducks[0]["p"][:],yaw=0.,s=[1.,1.,1.]))
        before = objects[:-1]
        self.assertEqual(wetland.dress(objects,self.spec,self.ground,self.distance,self.shore),ducks)
        self.assertEqual(objects,before)

    def test_duck_clearance_under_branches(self):
        doc = json.loads((ROOT/"Data/Boreal/Layout_Story.json").read_text(encoding="utf-8-sig"))
        bushes = [obj for obj in doc["objects"] if obj["mesh"] in wetland.THICKETS]
        models = {}
        for key in wetland.THICKETS:
            g = wetland.thicket(key)
            models[key] = np.array([[p for p,_,_ in tri] for part in g.faces.values() for tri in part])
        def rotation(a):
            c,s = math.cos(a),math.sin(a)
            return np.array([[c,s,0],[-s,c,0],[0,0,1]])
        for duck in doc["duck_hides"]:
            x,y,_ = duck["p"]
            n = math.atan2(self.shore(x,y+.1)-self.shore(x,y-.1),
                           self.shore(x+.1,y)-self.shore(x-.1,y))
            local = [o for o in bushes if math.dist(o["p"],duck["p"]) < 2.]
            self.assertCountEqual([o["mesh"] for o in local], [wetland.THICKETS[0]]+[wetland.THICKETS[1]]*2)
            tris = np.concatenate([(models[o["mesh"]]*o["s"])@rotation(math.radians(o["yaw"]))+
                                   o["p"]-duck["p"] for o in local])@rotation(-n-math.pi)
            # Conservative triangle bounds along the exit, including the pompom.
            lo,hi = tris.min(axis=1),tris.max(axis=1)
            over = (lo[:,1]<.207)&(hi[:,1]>-.207)&(hi[:,0]>-.27)&(lo[:,0]<2.1)
            # Clip branches behind the bird to the back of this volume. A
            # low tip behind the tail may belong to a high branch overhead.
            tips = tris[over]
            self.assertGreater(tips[:,:,2][tips[:,:,0]>=-.27].min(),.45)
            prev = np.roll(tips,1,axis=1)
            crosses = (tips[:,:,0]<-.27)!=(prev[:,:,0]<-.27)
            x,_,z = tips[crosses].T
            dx,_,dz = (prev[crosses]-tips[crosses]).T
            self.assertTrue(np.all(z+dz*(-.27-x)/dx>.45))
            self.assertGreater(np.count_nonzero(over & (hi[:,0]>.4)),100)


if __name__=="__main__":
    unittest.main()

"""Generate into a temporary directory, then exercise the actual snow mesh and DXR export."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Tools"))
sys.path.insert(0, str(ROOT / "Setup/RTX/Integrated/Scene"))
import boreal
import scene_patch


class StoryTerrainTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)
        cls.spec = json.loads((ROOT / "Data/Maps/Story.json").read_text(encoding="utf-8"))
        with patch.object(boreal.geo, "OUT"), patch.object(boreal.geo, "rng"):
            boreal.build(cls.spec, cls.folder)
        cls.layout = cls.folder / "Layout_Story.json"
        cls.land = cls.folder / "Land_Story.glb"
        cls.doc = json.loads(cls.layout.read_text(encoding="utf-8"))
        cls.points = cls.doc["waypoints"]
        (mesh,) = scene_patch.wlg_biome.read_mesh(cls.land)
        cls.z = np.asarray(mesh[1]).reshape(2*boreal.H+1, 2*boreal.W+1, 3)[:, :, 1]

    def test_route_and_stage_order(self):
        names = ("portal dryer chatters jar jaeger sleds south_ridge stream_house raid "
                 "escape fork blizzard lost radio lights home").split()
        sequence = []
        for name in names:
            node = self.points[name]
            path, index = node["path"], node["index"]
            sequence.append((path, index))
            self.assertEqual(self.doc["paths"][path][index], node["p"])
        self.assertEqual(sequence, sorted(set(sequence)))
        self.assertNotIn("old_road", self.doc)
        route = np.array(self.doc["paths"][1])
        self.assertTrue(np.all(np.diff(route[:,0])>0))
        self.assertEqual(np.ptp(route[:,1]),0.)
        self.assertGreater(route[-1,0]-self.points["portal"]["p"][0], 290.)
        self.assertEqual(self.points["home"]["p"], self.doc["props"]["home"]["p"])
        np.testing.assert_allclose(self.doc["start"], np.array(self.points["portal"]["p"])+[0,0,1.4])
        first, last = (self.points[k]["index"] for k in ("sleds", "south_ridge"))
        chute = np.array(self.doc["paths"][0][first:last+1])
        self.assertLessEqual(np.diff(chute[:,2]).max(), .001)
        self.assertGreater(chute[0,2] - chute[-1,2], 12.)
        self.assertGreater(self.spec["lake"]["water"] - chute[-1,2], 12.)

    def test_clear_and_walkable(self):
        ox,oy = self.spec["lake"]["xy"]
        sx,sy = self.spec["lake"]["scale"]
        z = self.z
        gx,gy = np.diff(z, axis=1), np.diff(z, axis=0)
        poles = np.array([o["p"][:2] for o in self.doc["objects"]
                          if o["mesh"].startswith(("Marker", "Fir", "Pine", "YoungFir"))])
        for route in self.doc["paths"]:
            p = np.asarray(route)
            # Check both triangles under the trail, not just its control points.
            pts = np.linspace(p[:-1,:2], p[1:,:2], 13).reshape(-1,2)
            self.assertGreater(min(boreal.base.shore((x-ox)/sx+2, (y-oy)/sy-4) for x,y in pts), 1.08)
            i,j = np.floor(pts + [boreal.W,boreal.H]).astype(int).T
            for g in (np.hypot(gx[j,i],gy[j,i]), np.hypot(gx[j+1,i],gy[j,i+1])):
                self.assertLess(g.max(), .65)
            x,y = (p[:,:2] + [boreal.W,boreal.H]).T
            i,j = np.floor([x,y]).astype(int)
            a,b = x-i,y-j
            h = np.where(a+b<=1, z[j,i]*(1-a-b) + z[j,i+1]*a + z[j+1,i]*b,
                         z[j+1,i+1]*(a+b-1) + z[j,i+1]*(1-b) + z[j+1,i]*(1-a))
            np.testing.assert_allclose(h, p[:,2], atol=.0001)
            u,v = p[:-1,:2], np.diff(p[:,:2], axis=0)
            for batch in np.array_split(poles, 12):
                offset = batch[:,None]-u
                t = np.sum(offset*v,axis=-1) / np.sum(v*v,axis=-1)
                gap = np.linalg.norm(offset - np.clip(t[:,:,None],0,1)*v, axis=-1)
                self.assertTrue((gap > np.where(u[:,0] >= 106, 1., 2.2)).all())

    def test_flat_and_empty_pads(self):
        y,x = np.ogrid[-boreal.H:boreal.H+1, -boreal.W:boreal.W+1]
        objects = self.doc["objects"]
        clutter = np.array([o["p"][:2] for o in objects
                            if o["mesh"].startswith(("Marker", "Fir", "Pine", "YoungFir", "D_"))])
        for name, config in self.spec["story"]["props"].items():
            with self.subTest(stage=name):
                a,b,h = self.doc["props"][name]["p"]
                pad = self.z[np.hypot(x-a,y-b) <= config["pad"]]
                self.assertLess(abs(pad-h).max(), .01)
                self.assertGreater(np.linalg.norm(clutter-[a,b], axis=1).min(), config["clear"])
        for obj in objects:
            if obj["mesh"] == "Marker":
                a,b,_ = obj["p"]
                self.assertLessEqual(a, self.doc["whiteout"]["start"])
            if obj["mesh"] == "D_Fence":
                self.assertLess(np.linalg.norm(np.array(obj["p"][:2])-self.doc["mill"]["xy"]), 15.)
        self.assertNotIn("D_Waypost", self.doc["counts"])
        self.assertEqual(self.doc["counts"]["StoryMillSign"], 1)

    def test_native_tree_alignment(self):
        views = []
        with patch.object(scene_patch.nvforest, "layout_files", return_value=(self.layout,self.land)):
            scene = scene_patch.nvforest.generate(self.folder / "native", bench_views=views)
        camera = json.loads(scene.read_text(encoding="utf-8"))["camera"]
        ice = next(v for v in views if v["name"] == "BlueIce")
        datum = ice["pos"][2] - camera["eye"][1]
        n = scene_patch.placements(self.doc, self.folder, datum)
        table = self.folder / scene_patch.wlg_scatter.FILENAME
        rows = np.loadtxt(table, delimiter=",", skiprows=1)
        trees = [o["p"] for o in self.doc["objects"] if o["mesh"].startswith(("Fir","Pine","YoungFir"))]
        self.assertEqual(n, len(trees))
        np.testing.assert_allclose(rows[:,1:4] + [0,0,datum], trees, atol=1e-6)


if __name__ == "__main__":
    unittest.main()

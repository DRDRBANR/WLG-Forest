"""Check placement against the GLB hierarchy and both snow routes without UE."""
import json
import math
from pathlib import Path
import runpy
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
PROPS = runpy.run_path(str(HERE/"build_props.py"))
MESHES = runpy.run_path(str(HERE/"build_meshes.py"))
STORY = runpy.run_path(str(HERE/"build_story.py"))


def point_in_box(point, piece, bounds, margin):
    x,y,z = [a-b for a,b in zip(point, piece.origin.p)]
    a = math.radians(piece.origin.yaw)
    c,s = math.cos(a),math.sin(a)
    local = (c*x+s*y,c*y-s*x,z)
    return all(lo*size-margin < value < hi*size+margin
               for value,lo,hi,size in zip(local, *bounds, piece.size))


class PropTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = STORY["layout"]()
        cls.parts,cls.lights = PROPS["plan"](cls.doc)
        cls.models = MESHES["catalogue"]()
        cls.sockets = {}
        for key,row in cls.models.items():
            glb,_ = MESHES["_read"](MESHES["SOURCE"] / row["GLB"])
            nodes = glb["nodes"]
            parents = {child:i for i,node in enumerate(nodes) for child in node.get("children",[])}
            for i,node in enumerate(nodes):
                if node["name"].startswith("FX_"):
                    xyz = node["translation"]
                    while i in parents:
                        i = parents[i]
                        xyz = [u+v for u,v in zip(xyz,nodes[i]["translation"])]
                    cls.sockets[key,node["name"]] = xyz[0],xyz[2],xyz[1]

    def test_inventory_and_weather(self):
        self.assertEqual({q.name for q in self.parts}, (set(self.models)-PROPS["RETIRED"]) |
                         {"WalkableCabin", "Cube"})
        self.assertEqual([q.name for q in self.parts if q.solid and q.name != "Cube"], ["WalkableCabin"])
        self.assertGreater(sum(q.name == "EmberViolet" for q in self.parts), 1)
        for obj in self.parts:
            self.assertEqual(obj.merge, obj.name in ("EmberViolet", "Heart"))
            if obj.merge:
                self.assertEqual(obj.stage, "Radio")
        for lamp in self.lights:
            x,y,z = lamp.origin.p
            self.assertFalse(x > self.doc["whiteout"]["start"])
            if z < 0:
                self.assertLess(z+lamp.radius, -45)

    def test_socket_alignment(self):
        for stage, source, target in [
            ("Apartment","Hearth.FX_Receiver","Receiver"),
            ("Apartment","Desk.FX_Cup","Cup"),
            ("Apartment","Jar.FX_Note","Note"),
            ("Dryer","Dryer.FX_Shirt","Shirt"),
            ("Dryer","Dryer.FX_Net","Net.FX_Hang"),
            ("Dryer","Dryer.FX_Radio","Radio.FX_Belt"),
            ("Dryer","Shirt.FX_Pin_L","Peg.FX_Jaw"),
            ("Jaeger","Pier.FX_Keeper","Ranger"),
            ("Jaeger","Ranger.FX_Call","Call"),
            ("Sleds","Duck.FX_Net","DuckNet.FX_Grip"),
            ("SouthRidge","Drift.FX_Mitten","MittenR"),
            ("Escape","FT95_Edit.FX_Duck_Loaded","Duck"),
            ("Escape","LightSled.FX_Pilot","Ember1001"),
            ("Radio","Radio.FX_Antenna","EmberViolet")]:
            def world(name):
                mesh,_,slot = name.partition(".")
                frame = next(q.origin for q in self.parts if q.stage == stage and q.name == mesh)
                return frame.at(*self.sockets[mesh,slot]).p if slot else frame.p
            with self.subTest(stage=stage, source=source, target=target):
                self.assertLess(math.dist(world(source),world(target)), .0001)

    def test_walkable_cabin_anchor(self):
        self.assertFalse(any(q.stage == 'Cards' for q in self.parts+self.lights))
        self.assertFalse(any(q.name.startswith(('Card','Mini')) for q in self.parts))
        cabin, = [q for q in self.parts if q.stage == 'StreamHouse']
        self.assertEqual(cabin.name, 'WalkableCabin')
        anchor = self.doc['props']['stream_house']
        self.assertEqual(cabin.origin, PROPS['Frame'](tuple(anchor['p']),anchor['yaw']))
        # Local +X looks at the road, clear of the porch.
        path = self.doc['waypoints']['stream_house']['p']
        distance = math.dist(path,cabin.origin.p)
        self.assertGreater(distance,6.3)
        self.assertLess(math.dist(path,cabin.origin.at(distance).p),.02)

    def test_trail_and_room_clearance(self):
        with tempfile.TemporaryDirectory() as tmp:
            jobs = MESHES["prepare"](Path(tmp))
        bounds = {k: [[v*.01 for v in side] for side in job[1:3]] for k,job in jobs.items()}
        bounds["Cube"] = [[-.5]*3,[.5]*3]
        # Include the porch as well as the walls in the clearance check.
        bounds["WalkableCabin"] = [(-5.5,-4.6,-.6),(6.3,4.6,6.6)]
        surface = [q for q in self.parts if q.origin.p[2] > 0]
        for trail in self.doc["paths"]:
            for a,b in zip(trail,trail[1:]):
                nearby = [q for q in surface if math.dist(q.origin.p,a) < 14.]
                count = math.ceil(math.dist(a,b)*10)
                for i in range(count):
                    x,y,z = [u+(v-u)*i/count for u,v in zip(a,b)]
                    for item in nearby:
                        if item.stage == "Home" and item.name == "Portal":
                            continue  # The working door spans the very last step.
                        self.assertFalse(point_in_box((x,y,z+.77), item, bounds[item.name], .47), item)
        shell = [q for q in self.parts if q.solid and q.stage == "Apartment"]
        self.assertEqual(len(shell),6)
        for dx,dy,h in ((0,0,-.1),(0,0,3.3),(4.1,0,1.6),(-4.1,0,1.6),(0,4.1,1.6),(0,-4.1,1.6)):
            self.assertTrue(any(point_in_box((dx,dy,-60+h), q, bounds["Cube"], 0) for q in shell))

    def test_entry_sources_and_rack_sightline(self):
        self.assertNotIn("Threshold", {q.stage for q in self.parts + self.lights})
        for stage, names in (("Apartment", {"Hearth", "Portal", "Mat"}),
                             ("Dryer", {"Dryer", "Net", "Radio"})):
            self.assertTrue(names <= {q.name for q in self.parts if q.stage == stage})
        cat, = [q for q in self.parts if q.name == "Cat"]
        self.assertEqual(cat.stage, "Finale")
        self.assertLess(cat.origin.p[2], -45.)

        # The first forest shot and the reverse angle on the closing door
        # must both leave the laundry outside a 110° FOV until the reveal.
        intro = self.doc["waypoints"]["portal"]
        start = PROPS["Frame"](tuple(intro["p"]), intro["yaw"]+63.)
        self.assertLess(math.dist(self.doc["start"], start.at(z=1.4).p), .001)
        eye = start.at(2.4,0.,1.62).p
        dryer = next(q.origin for q in self.parts if q.name == "Dryer")
        for y in (-1.,1.):
            rack = dryer.at(.4,y,.85).p
            angle = math.degrees(math.atan2(rack[1]-eye[1],rack[0]-eye[0]))
            for yaw in (start.yaw, start.yaw+180.):
                self.assertGreater(abs(math.remainder(angle-yaw,360.)),55.)
            self.assertLess(math.dist(rack,eye),8.5)


if __name__ == "__main__":
    unittest.main()

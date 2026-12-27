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
        self.assertEqual({q.name for q in self.parts}, set(self.models) |
                         {"WalkableCabin", "Cube", "PortalFrame", "PortalLeaf"})
        self.assertEqual([q.name for q in self.parts if q.solid and q.name != "Cube"], ["WalkableCabin"])
        self.assertGreater(sum(q.name == "EmberViolet" for q in self.parts), 1)
        for obj in self.parts:
            self.assertEqual(obj.merge, obj.name in ("EmberViolet", "Heart"))
            if obj.merge:
                self.assertEqual(obj.stage, "Radio")
        for lamp in self.lights:
            x,y,z = lamp.origin.p
            self.assertFalse(-79 < x < 82 and y < -26)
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
            ("Jar","MillSign.FX_Ad","Ad"),
            ("Jaeger","Pier.FX_Keeper","Ranger"),
            ("Jaeger","Ranger.FX_Call","Call"),
            ("Sleds","Duck.FX_Net","DuckNet.FX_Grip"),
            ("SouthRidge","Drift.FX_Mitten","MittenR"),
            ("Cards","Table.FX_Plate","Plate"),
            ("Cards","Table.FX_Fork","ForkTool"),
            ("Cards","Plate.FX_Pasta","Pasta"),
            ("Escape","FT95_Edit.FX_Duck_Loaded","Duck"),
            ("Escape","LightSled.FX_Pilot","Ember1001"),
            ("Radio","Radio.FX_Antenna","EmberViolet")]:
            def world(name):
                mesh,_,slot = name.partition(".")
                frame = next(q.origin for q in self.parts if q.stage == stage and q.name == mesh)
                return frame.at(*self.sockets[mesh,slot]).p if slot else frame.p
            with self.subTest(stage=stage, source=source, target=target):
                self.assertLess(math.dist(world(source),world(target)), .0001)

    def test_cup_clears_runner(self):
        # Table.FX_Cup is on wood. The far edge of the cup also touches
        # the 4 mm cloth, whose top matches Table.FX_Plate.
        table,cup = (next(q.origin for q in self.parts if q.stage == "Cards" and q.name == k)
                     for k in ("Table", "Cup"))
        x,y,_ = self.sockets["Table","FX_Cup"]
        z = self.sockets["Table","FX_Plate"][2]
        self.assertLess(math.dist(table.at(x,y,z).p, cup.p), .0001)

    def test_trail_and_room_clearance(self):
        with tempfile.TemporaryDirectory() as tmp:
            jobs = MESHES["prepare"](Path(tmp))
        bounds = {k: [[v*.01 for v in side] for side in job[1:3]] for k,job in jobs.items()}
        bounds["Cube"] = [[-.5]*3,[.5]*3]
        # Include the porch as well as the walls in the clearance check.
        bounds["WalkableCabin"] = [(-5.5,-4.6,-.6),(6.3,4.6,6.6)]
        # The temporary vestibule disappears before either trail is used.
        surface = [q for q in self.parts if q.origin.p[2] > 0 and q.stage != "Threshold"]
        for trail in self.doc["paths"] + [self.doc["old_road"]]:
            for a,b in zip(trail,trail[1:]):
                nearby = [q for q in surface if math.dist(q.origin.p,a) < 14.]
                count = math.ceil(math.dist(a,b)*10)
                for i in range(count):
                    x,y,z = [u+(v-u)*i/count for u,v in zip(a,b)]
                    for item in nearby:
                        self.assertFalse(point_in_box((x,y,z+.77), item, bounds[item.name], .47), item)
        for stage,x in (("Apartment",0),("Cards",40)):
            shell = [q for q in self.parts if q.solid and q.stage == stage]
            self.assertEqual(len(shell),6)
            for dx,dy,h in ((0,0,-.1),(0,0,3.3),(4.1,0,1.6),(-4.1,0,1.6),(0,4.1,1.6),(0,-4.1,1.6)):
                self.assertTrue(any(point_in_box((x+dx,dy,-60+h), q, bounds["Cube"], 0) for q in shell))

    def test_threshold_and_rack_sightline(self):
        pieces = {q.name:q for q in self.parts}
        frame = pieces["PortalFrame"].origin
        self.assertEqual(pieces["PortalLeaf"].origin, frame.at(.059,.496,.028))
        self.assertEqual(pieces["Cat"].stage, "Finale")
        self.assertLess(pieces["Cat"].origin.p[2], -45.)
        self.assertLess(math.dist(self.doc["start"], frame.at(1.55,0,1.4).p), .001)
        walls = [p for p in self.parts if p.stage=="Threshold" and p.solid]
        self.assertEqual(len(walls),5)
        for i in range(-50,156,5):
            point = frame.at(i/100.,0.,.9).p
            for wall in walls:
                self.assertFalse(point_in_box(point,wall,[[-.5]*3,[.5]*3],.32))
        # The whole laundry group starts out of view, even at a 110° FOV.
        for eye in [frame.at(x,0.,1.62).p for x in (1.55,0.,-.45)]:
            for y in (-1.,1.):
                rack = pieces["Dryer"].origin.at(.4,y,.85).p
                angle = math.degrees(math.atan2(rack[1]-eye[1],rack[0]-eye[0]))
                self.assertGreater(abs(math.remainder(angle-frame.yaw-180.,360.)),55.)
                self.assertLess(math.dist(rack,eye),8.5)


if __name__ == "__main__":
    unittest.main()

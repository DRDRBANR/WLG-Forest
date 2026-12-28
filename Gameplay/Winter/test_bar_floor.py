"""Check the opening loft against the actual L_Story snow surface, in cm."""
import json
from pathlib import Path
import re
import runpy
import struct
import unittest

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "Data/Boreal"


def heights(triangle, left, right, bottom, top):
    # The crest behind the bar crosses a corner between grid vertices.
    # Clip each planar triangle to the footprint before taking its extrema.
    for axis, edge, sign in ((0, left, 1), (0, right, -1), (1, bottom, 1), (1, top, -1)):
        clipped = []
        for a, b in zip(triangle, triangle[1:] + triangle[:1]):
            u, v = sign * (a[axis] - edge), sign * (b[axis] - edge)
            if u >= 0:
                clipped.append(a)
            if (u >= 0) != (v >= 0):
                clipped.append(tuple(x + (y - x) * u / (u - v) for x, y in zip(a, b)))
        triangle = clipped
    return [p[2] for p in triangle]


class BarFloor(unittest.TestCase):
    def test_floor_and_sill(self):
        entrance = (HERE / "WLGEntrance.h").read_text(encoding="utf-8")
        portal = (HERE / "WLGEntrySet.h").read_text(encoding="utf-8")
        layout = json.loads((DATA / "Layout_Story.json").read_text(encoding="utf-8-sig"))
        ax, ay, az = layout["waypoints"]["portal"]["p"]
        lift = float(re.search(r"FloorHeight=([\d.]+);", entrance)[1])
        origin = re.search(r"Origin=Anchor\+FVector\(([-\d.]+),([-\d.]+),FloorHeight\)", entrance)
        ox, oy = ax * 100 + float(origin[1]), ay * 100 + float(origin[2])
        self.assertIn("Origin+FVector(-500.,0.,0.),FloorHeight)", entrance)
        # The lower trim on the frame is an engine cube with 100 cm sides.
        trim = re.search(r"Cube,\{0\.,0\.,-\.5\*SillHeight-([\d.]+)\},"
                         r"\{([\d.]+),([\d.]+),\.01\*\(SillHeight\+([\d.]+)\)\},Wood", portal)
        drop, depth, width, extra = map(float, trim.groups())
        self.assertGreaterEqual(100 * width, 110)
        sill = (-500 - 50 * depth, -500 + 50 * depth, -50 * width, 50 * width)

        doc, raw = runpy.run_path(str(HERE / "build_meshes.py"))["_read"](DATA / "Land_Story.glb")
        mesh = doc["meshes"][0]["primitives"][0]

        def view(index):
            part = doc["bufferViews"][doc["accessors"][index]["bufferView"]]
            start = part.get("byteOffset", 0)
            return memoryview(raw)[start:start + part["byteLength"]]

        xyz = view(mesh["attributes"]["POSITION"]).cast("f")
        floor_z, sill_z = [], []
        for i, j, k in struct.iter_unpack("<III", view(mesh["indices"])):
            # Reject distant triangles without building a Python terrain mesh.
            xa, xb, xc = xyz[3*i], xyz[3*j], xyz[3*k]
            if max(xa, xb, xc) * 100 < ox + sill[0] or min(xa, xb, xc) * 100 > ox + 565:
                continue
            # GLB positions are in metres, with Y pointing up.
            tri = [(xyz[3*n]*100 - ox, xyz[3*n+2]*100 - oy, (xyz[3*n+1] - az)*100)
                   for n in (i, j, k)]
            floor_z.extend(heights(tri, -500, 565, -450, 450))
            sill_z.extend(heights(tri, *sill))
        self.assertGreater(lift, max(floor_z), "Snow breaks through the oak floor")
        self.assertLessEqual(-drop - extra / 2, min(sill_z), "Daylight under the threshold")
        self.assertAlmostEqual(extra / 2 - drop, 0, delta=.2)


if __name__ == "__main__":
    unittest.main()

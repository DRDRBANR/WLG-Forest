"""Offline geometry and UE import checks for all four Taiga variants."""
import json
import math
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cluster_mesh as mesh
import wlg_biome as biome


def sections(path, key):
    # Iterate fixed-width GLB records directly. Expanding one mature tree into
    # millions of Python tuples would cost more memory than the whole scene.
    data = memoryview(path.read_bytes())
    tag, version, length, size, kind = struct.unpack_from("<4sIII4s", data)
    if (tag, version, length, kind) != (b"glTF", 2, len(data), b"JSON"):
        raise ValueError("Invalid GLB header")
    doc = json.loads(bytes(data[20:20+size]))
    if doc["nodes"] != [{"name": key, "mesh": 0}] or doc["meshes"][0]["name"] != key:
        raise ValueError("Unexpected node or transform")
    binary = data[28+size:]

    def values(index, fmt):
        accessor = doc["accessors"][index]
        view = doc["bufferViews"][accessor["bufferView"]]
        start, length = view["byteOffset"], view["byteLength"]
        if start % 4 or start+length > len(binary) or length != accessor["count"]*struct.calcsize(fmt):
            raise ValueError("Invalid GLB buffer range")
        return binary[start:start+length]

    for part in doc["meshes"][0]["primitives"]:
        attr = part["attributes"]
        yield (doc["materials"][part["material"]], values(attr["POSITION"], "<3f"),
               values(attr["NORMAL"], "<3f"), values(attr["TEXCOORD_0"], "<2f"),
               values(part["indices"], "<I"))


class ClusterMesh(unittest.TestCase):
    def test_needle_geometry_has_volume(self):
        # A silhouette cut from a texture can have many triangles while still
        # being flat. Each needle here has three faces with a common point,
        # and a triangular base spanning a nonzero volume with that point.
        import whorls
        card = list(biome.read_mesh(mesh.SOURCE/"TaigaYoung.glb"))[1][1:]
        shoots = list(whorls.shoots("TaigaYoung", *card))
        xyz, uv, idx = whorls.sprays("TaigaYoung", *card)
        cursor = needles = 0
        for line, *_ in shoots:
            cursor += 18*(len(line)-1)
            while cursor < len(idx) and idx[cursor+2] == idx[cursor+5] == idx[cursor+8]:
                p, q, tip, _, r, *_ = (xyz[i] for i in idx[cursor:cursor+9])
                normal = whorls.cross(whorls.sub(q,p), whorls.sub(r,p))
                height = whorls.sub(tip,p)
                self.assertGreater(abs(sum(x*y for x,y in zip(normal,height))), 1e-10)
                cursor += 9
                needles += 1
        self.assertEqual(cursor, len(idx))
        self.assertGreater(needles, 30000)

    def test_bad_geometry(self):
        with self.assertRaisesRegex(ValueError, "Invalid"):
            mesh.spray_normals([(0., 0., 0.)], [0, 0, 1])
        with self.assertRaisesRegex(ValueError, "Degenerate"):
            mesh.spray_normals([(0., 0., 0.)], [0, 0, 0])
        with self.assertRaisesRegex(ValueError, "staging"):
            mesh.export(mesh.SOURCE)

    def test_proxy_materials_and_tangents(self):
        with tempfile.TemporaryDirectory() as temp:
            counts = mesh.export(temp, proxy=True)
            self.assertEqual(set(counts), set(mesh.TREES))
            self.assertFalse(list(Path(temp).glob("*.glb")))
            for key, triangles in counts.items():
                path = Path(temp)/"Proxy"/(key+".glb")
                layers = list(sections(path, key))
                expected = mesh.SLOTS + (mesh.DECOR if key == "TaigaFestive" else ())
                self.assertEqual(tuple(m["name"] for m, *_ in layers), expected)
                self.assertEqual(sum(len(x[-1]) // 12 for x in layers), triangles)
                data = path.read_bytes()
                size, = struct.unpack_from("<I", data, 12)
                doc = json.loads(data[20:20+size])
                for layer, part in zip(layers, doc["meshes"][0]["primitives"]):
                    tangent = doc["accessors"][part["attributes"]["TANGENT"]]
                    self.assertEqual(tangent["count"], len(layer[2]) // 12)
                    view = doc["bufferViews"][tangent["bufferView"]]
                    off = 28+size+view["byteOffset"]
                    normals = struct.iter_unpack("<3f", layer[2])
                    vecs = struct.iter_unpack("<4f", data[off:off+view["byteLength"]])
                    for (x,y,z,w), (a,b,c) in zip(vecs, normals):
                        self.assertIn(w, (-1., 1.))
                        self.assertLess(abs(x*a+y*b+z*c), 1e-5)
                        self.assertLess(abs(math.hypot(x,y,z)-1.), 1e-5)

    def test_glb_roundtrip(self):
        with tempfile.TemporaryDirectory() as temp:
            counts = mesh.export(temp)
            self.assertEqual(set(counts), {"TaigaFir", "TaigaPine", "TaigaYoung", "TaigaFestive"})
            self.assertEqual({p.stem for p in Path(temp).glob("*.glb")}, set(counts))
            for key, triangles in counts.items():
                with self.subTest(tree=key):
                    self.check_tree(Path(temp)/(key+".glb"), key, triangles)

    def check_tree(self, path, key, triangles):
        src = mesh.SOURCE/path.name
        expected = mesh.SLOTS + (mesh.DECOR if key == "TaigaFestive" else ())
        layers = list(sections(path, key))
        self.assertEqual(tuple(m["name"] for m, *_ in layers), expected)
        total = 0
        for old, new in zip(biome.read_mesh(src), layers):
            old_mat, old_pos, old_uv, old_idx = old
            mat, pos, ns, uv, ids = new
            self.assertEqual(old_mat["name"], mat["name"])
            self.assertEqual(mat.get("alphaMode", "OPAQUE"), "OPAQUE")
            self.assertEqual(len(ns), len(pos))
            self.assertEqual(len(uv)//8, len(pos)//12)
            self.assertEqual(len(ids) % 12, 0)
            self.assertLess(max(i for i, in struct.iter_unpack("<I", ids)), len(pos)//12)
            self.assertTrue(all(abs(math.hypot(*n) - 1.) < 1e-6 for n in struct.iter_unpack("<3f", ns)))
            total += len(ids)//12
            if mat["name"] == "TaigaNeedle":
                self.assertTrue(mat["doubleSided"])
                self.assertGreater(len(ids)//4, len(old_idx))
                self.assertTrue(all(0 <= u <= 1 and 0 <= v <= 1 for u, v in struct.iter_unpack("<2f", uv)))
                # Metric Y-up extents keep new shoots registered to their source tree.
                for axis in range(3):
                    for extreme in (min, max):
                        self.assertAlmostEqual(extreme(p[axis] for p in struct.iter_unpack("<3f", pos)),
                                               extreme(p[axis] for p in old_pos), delta=1.)
            else:
                self.assertEqual(mat["pbrMetallicRoughness"], old_mat["pbrMetallicRoughness"])
                if mat["name"] == "TaigaSnow":
                    self.assertGreater(len(ids)//4, len(old_idx))
                else:
                    self.assertEqual(len(ids)//4, len(old_idx))
                # Welding matching vertices must preserve original surfaces and UV seams.
                self.assertTrue(all(struct.unpack_from("<3f", pos, 12*i) == old_pos[j]
                                    and struct.unpack_from("<2f", uv, 8*i) == old_uv[j]
                                    for (i,), j in zip(struct.iter_unpack("<I", ids), old_idx)))
        self.assertEqual(total, triangles)


if __name__ == "__main__":
    unittest.main()

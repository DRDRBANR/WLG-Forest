"""Exercise the story importer on every catalogue entry without launching UE."""
from pathlib import Path
import runpy
import struct
import tempfile
import unittest


MODULE = runpy.run_path(str(Path(__file__).with_name("build_meshes.py")))


def stream(doc, payload, index):
    view = doc["bufferViews"][index]
    start = view.get("byteOffset", 0)
    return memoryview(payload)[start:start+view["byteLength"]]


class MeshTest(unittest.TestCase):
    def test_entire_catalogue(self):
        source = MODULE["SOURCE"]
        rows = MODULE["catalogue"]()
        with tempfile.TemporaryDirectory() as temp:
            jobs = MODULE["prepare"](Path(temp))
            self.assertEqual(len(jobs), 62)
            self.assertEqual(sum(job[3] for job in jobs.values()), 480920)
            self.assertEqual(sum(job[4] for job in jobs.values()), 414)
            for key, (path, lo, hi, triangles, slots) in jobs.items():
                with self.subTest(key=key):
                    doc, data = MODULE["_read"](path)
                    original, raw = MODULE["_read"](source / rows[key]["GLB"])
                    self.assertEqual(doc["nodes"], [dict(name=path.stem, mesh=0)])
                    self.assertEqual(len(doc["meshes"]), 1)
                    self.assertNotIn("animations", doc)
                    for kind in ("materials", "images", "textures", "extensionsUsed"):
                        self.assertEqual(doc.get(kind), original.get(kind))
                    for image in doc.get("images", []):
                        view = image["bufferView"]
                        self.assertEqual(stream(doc, data, view), stream(original, raw, view))
                    # Check world-space rest positions by walking upwards,
                    # independently of the packer's traversal from the root.
                    nodes = original["nodes"]
                    parent = {child: i for i, n in enumerate(nodes) for child in n.get("children", [])}
                    translations = {}
                    for i, node in enumerate(nodes):
                        if "mesh" not in node:
                            continue
                        origin = list(node["translation"])
                        while i in parent:
                            i = parent[i]
                            origin = [a+b for a, b in zip(origin, nodes[i]["translation"])]
                        for item in original["meshes"][node["mesh"]]["primitives"]:
                            translations[item["attributes"]["POSITION"]] = origin
                    for prim in doc["meshes"][0]["primitives"]:
                        self.assertLess(prim["material"], slots)
                        attrs = prim["attributes"]
                        pos = attrs["POSITION"]
                        offset = translations.pop(pos)
                        view = doc["accessors"][pos]["bufferView"]
                        new = list(struct.iter_unpack("<3f", stream(doc, data, view)))
                        old = list(struct.iter_unpack("<3f", stream(original, raw, view)))
                        for after, before in zip(new, old):
                            for a, b, d in zip(after, before, offset):
                                self.assertAlmostEqual(a, b+d, delta=1e-6)
                        for name in ("NORMAL", "TANGENT", "TEXCOORD_0", "TEXCOORD_1"):
                            view = doc["accessors"][attrs[name]]["bufferView"]
                            self.assertEqual(stream(doc, data, view), stream(original, raw, view))
                        acc = doc["accessors"][prim["indices"]]
                        indices = stream(doc, data, acc["bufferView"])
                        self.assertEqual(indices, stream(original, raw, acc["bufferView"]))
                        width = {5123: "<H", 5125: "<I"}[acc["componentType"]]
                        self.assertLess(max(struct.iter_unpack(width, indices))[0], len(new))
                    self.assertFalse(translations)
            # FT95 carries the logs in rest pose. No origin recentering.
            self.assertAlmostEqual(jobs["FT95_Edit"][1][2], 0., delta=.01)

    def test_missing_lfs(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "Empty.glb"
            path.write_bytes(b"version https://git-lfs.github.com/spec/v1\n")
            with self.assertRaisesRegex(ValueError, "Git LFS"):
                MODULE["_read"](path)


if __name__ == "__main__":
    unittest.main()

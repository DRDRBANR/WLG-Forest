"""Exercise the story importer on every catalogue entry without launching UE."""
from pathlib import Path
import re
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
    def test_instanced_prologue_materials(self):
        # Match the runtime palette, including the two different M_Brass instances.
        here = Path(__file__).parent
        loft = (here / "WLGLoft.h").read_text(encoding="utf-8")
        palette = loft.split("FPalette P{", 1)[1].split("};", 1)[0]
        palette = re.sub(r'Asset\(TEXT\("(\w+)"\)\)', r'\1', palette)
        expected = set(re.findall(r'Slot\((\w+),TEXT\("(M_\w+)"\)\)', palette))
        laundry = (here / "WLGLaundry.h").read_text(encoding="utf-8")
        expected.update(re.findall(r'Fabric\(TEXT\("(\w+)"\),TEXT\("(M_\w+)"\)\)', laundry))
        actual = {(prop, name) for prop, names in MODULE["INSTANCE_MATERIALS"].items() for name in names}
        self.assertEqual(expected, actual)
        for prop, name in actual:
            path = here.parents[1] / "Unreal/Content/WLG_Story/Props" / prop / f"SM_WLG_{prop}" / "Materials"
            # Offline smoke test. check_story.py verifies the specific flag in Unreal.
            self.assertIn(b"bOverride_UsageFlags", (path / f"{name}.uasset").read_bytes(), (prop, name))

    def test_travelling_sled(self):
        with tempfile.TemporaryDirectory() as temp:
            jobs = MODULE["prepare_sled"](Path(temp))
            self.assertEqual({name: row[3:] for name, row in jobs.items()},
                             {"FT95_Frame": (26394, 12), "FT95_Hare": (6964, 8), "FT95_Key": (424, 1)})
            # Feet at z=0, wind-up shaft through the local origin, along UE Y.
            self.assertAlmostEqual(jobs["FT95_Hare"][1][2], 0., places=4)
            self.assertTrue(all(a < 0 < b for a,b in zip(*jobs["FT95_Key"][1:3])))
            for key, (path, lo, hi, count, slots) in jobs.items():
                doc, data = MODULE["_read"](path)
                primitives = doc["meshes"][0]["primitives"]
                used = {i for p in primitives for i in [*p["attributes"].values(), p["indices"]]}
                self.assertEqual(used, set(range(len(doc["accessors"]))))
                self.assertEqual(sum(doc["accessors"][p["indices"]]["count"] for p in primitives), count*3)
                self.assertEqual({p["material"] for p in primitives}, set(range(slots)))
                self.assertTrue(all(len(stream(doc, data, i)) == v["byteLength"]
                                    for i,v in enumerate(doc["bufferViews"])))
                names = {m["name"] for m in doc["materials"]}
                self.assertEqual("M_Dandelion" in names, key == "FT95_Hare")
                if key == "FT95_Key":
                    self.assertEqual(names, {"M_Brass"})

    def test_entire_catalogue(self):
        source = MODULE["SOURCE"]
        rows = MODULE["catalogue"]()
        with tempfile.TemporaryDirectory() as temp:
            jobs = MODULE["prepare"](Path(temp))
            self.assertEqual(len(jobs), 62)
            self.assertEqual(sum(job[3] for job in jobs.values()), 536226)
            self.assertEqual(sum(job[4] for job in jobs.values()), 415)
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

    def test_portal_hinge_and_materials(self):
        source = MODULE["SOURCE"] / MODULE["catalogue"]()["Portal"]["GLB"]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "Closed.glb"
            _, _, total, _ = MODULE["flatten"](source, path)
            closed, raw = MODULE["_read"](path)
            expected = {p["indices"]: p for p in closed["meshes"][0]["primitives"]}
            jobs = MODULE["prepare_portal"](Path(temp))
            self.assertEqual(set(jobs), {"PortalFrame", "PortalLeaf"})
            self.assertEqual(sum(job[3] for job in jobs.values()), total)
            for name, (path, _, _, _, slots) in jobs.items():
                doc, data = MODULE["_read"](path)
                leaf = name == "PortalLeaf"
                self.assertEqual(slots, 5 if leaf else 3)
                self.assertEqual("M_HmFirTip" in {m["name"] for m in doc["materials"]}, leaf)
                if leaf:
                    self.assertNotIn("images", doc)
                else:
                    self.assertEqual(doc["textures"], closed["textures"])
                    for image in closed["images"]:
                        view = image["bufferView"]
                        self.assertEqual(stream(doc, data, view), stream(closed, raw, view))
                # Returning the leaf to its hinge must reconstruct the whole
                # assembly in glTF coordinates, including the brass handle.
                offset = (.059, .028, .496) if leaf else (0, 0, 0)
                for part in doc["meshes"][0]["primitives"]:
                    original = expected.pop(part["indices"])
                    # Check the matching runtime split on existing .umap files.
                    material = closed["materials"][original["material"]]["name"]
                    pos = closed["accessors"][original["attributes"]["POSITION"]]
                    for y in (pos["min"][1], pos["max"][1]):
                        fixed = material in ("M_HmWalnut", "M_Ash") or (material == "M_Brass" and y < .03)
                        self.assertEqual(fixed, not leaf)
                    self.assertEqual(doc["materials"][part["material"]],
                                     closed["materials"][original["material"]])
                    self.assertEqual(part["attributes"], original["attributes"])
                    view = doc["accessors"][part["attributes"]["POSITION"]]["bufferView"]
                    split = struct.iter_unpack("<3f", stream(doc, data, view))
                    whole = struct.iter_unpack("<3f", stream(closed, raw, view))
                    for a, b in zip(split, whole):
                        for x, y, d in zip(a, b, offset):
                            self.assertAlmostEqual(x+d, y, delta=1e-6)
            self.assertFalse(expected)

    def test_missing_lfs(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "Empty.glb"
            path.write_bytes(b"version https://git-lfs.github.com/spec/v1\n")
            with self.assertRaisesRegex(ValueError, "Git LFS"):
                MODULE["_read"](path)


if __name__ == "__main__":
    unittest.main()

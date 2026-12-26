"""Offline Taiga → SpeedTreeRaw tests. Run python3 -I -B Setup/RTX/tests/test_wlg_biome.py."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import whorls
import wlg_biome as biome

SOURCE = HERE.parents[1]/"Data/Boreal"


class Biome(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)/"WLG-Plants"
        cls.counts = biome.export(SOURCE, cls.folder)

    def test_cache_inputs_and_layout(self):
        names = {p.name for p in biome.source_paths(SOURCE)}
        self.assertIn("whorls.py", names)
        self.assertIn("TaigaBud.png", names)
        self.assertNotIn("NeedleAtlas.png", names)
        self.assertEqual(len(names), len(biome.source_paths(SOURCE)))
        self.assertEqual(len(biome.output_names()), len(set(biome.output_names())))
        self.assertTrue(all(k+s in names for k in biome.PLANTS for s in (".glb", "Tips.glb")))
        self.assertEqual(set(biome.output_names()), {p.name for p in self.folder.iterdir()})
        for png in self.folder.glob("*.png"):
            self.assertIn(png.name, names)
            self.assertEqual(png.read_bytes(), (SOURCE/png.name).read_bytes())
        classes = json.loads((self.folder/"plant_categorization.json").read_bytes())
        self.assertEqual(classes["plant_categories"], {
            "large": ["TaigaFir.xml", "TaigaPine.xml"], "small": ["TaigaYoung_small.xml"]})

    def test_loader_contract(self):
        for key, name in biome.PLANTS.items():
            with self.subTest(plant=key):
                root = ET.parse(self.folder/name)
                self.assertEqual(root.getroot().tag, "SpeedTreeRaw")
                self.assertIsNotNone(root.find("Bones"))
                mats = root.findall("Materials/Material")
                self.assertEqual(mats[0].find('Map[@Name="Normal"]').get("File"), "TaigaTrunk_N.png")
                self.assertEqual(mats[1].get("TwoSided"), "1")
                self.assertEqual(mats[1].find('Map[@Name="Color"]').get("File"), "TaigaBud.png")
                self.assertEqual(mats[3].find('Map[@Name="Color"]').get("File"), "TaigaBud.png")
                meshes = root.findall("Meshes/Mesh")
                refs = root.findall("Objects/Object/LeafReferences")
                self.assertEqual(len(meshes), len(refs))
                self.assertEqual(len(refs), 5)
                totals = []
                for ref, mesh in zip(refs, meshes):
                    self.assertEqual(ref.findtext("MeshID"), mesh.get("ID"))
                    self.assertEqual(ref.findtext("BoneID"), "-1")
                    self.assertIn(ref.get("Material"), {m.get("ID") for m in mats})
                    # Only the trunk may have the identity transform. The sample
                    # takes its player collision radius from that mesh's bounds.
                    self.assertEqual(float(ref.findtext("Z")) == 0., mesh.get("Name") == key+"_Stem")
                    lod = mesh.find('LOD[@Level="0"]')
                    arrays = [lod.findtext("Vertices/"+axis) for axis in ("X","Y","Z","TexcoordU","TexcoordV")]
                    lengths = {s.count(" ")+1 for s in arrays}
                    self.assertEqual(len(lengths), 1)
                    ids = lod.findtext("TriangleIndices").split()
                    self.assertEqual(len(ids) % 3, 0)
                    self.assertLess(max(map(int, ids)), lengths.pop())
                    totals.append(len(ids)//3)
                self.assertEqual(sum(totals), self.counts[key])
                (tips,) = biome.read_mesh(SOURCE/(key+"Tips.glb"))
                self.assertEqual(totals[-1]*3, len(tips[-1]))

    def test_sprays_and_powder_match_unreal(self):
        key = "TaigaYoung"
        _, (_, pos, uv, ids), (_, *snow) = biome.read_mesh(SOURCE/(key+".glb"))
        root = ET.parse(self.folder/biome.PLANTS[key])
        sprays = whorls.sprays(key, pos, uv, ids)
        self.assertGreater(len(sprays[2]), len(ids))
        self.check_layer(root, key+"_TaigaNeedle", sprays)
        powder = whorls.powder(key, pos, uv, ids)
        self.assertTrue(powder[2])
        self.check_layer(root, key+"_TaigaSnow", whorls.extend(tuple(snow), powder))

    def check_layer(self, root, name, layer):
        # Reconstruct a sample of the XML triangles in glTF coordinates,
        # undoing the loader's axis, winding, pivot and V conversions.
        points, coords, triangles = layer
        mesh = root.find(f'Meshes/Mesh[@Name="{name}"]')
        ref = next(r for r in root.findall("Objects/Object/LeafReferences")
                   if r.findtext("MeshID") == mesh.get("ID"))
        pivot = float(ref.findtext("Z"))
        lod = mesh.find('LOD[@Level="0"]')
        indices = list(map(int, lod.findtext("TriangleIndices").split()))
        self.assertEqual(len(indices), len(triangles))
        x, y, z, u, v = [list(map(float, lod.findtext("Vertices/"+axis).split()))
                        for axis in ("X", "Y", "Z", "TexcoordU", "TexcoordV")]
        for face in (0, len(triangles)//6, len(triangles)//3 - 1):
            for source, target in enumerate((0, 2, 1)):
                i = triangles[face*3 + source]
                j = indices[face*3 + target]
                loaded = (x[j], z[j]+pivot, y[j], u[j], 1.-v[j])
                for a, b in zip((*points[i], *coords[i]), loaded):
                    self.assertAlmostEqual(a, b, delta=1e-6)

    def test_missing_lfs_data(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            for source in biome.source_paths(SOURCE):
                if source.parent == SOURCE:
                    (path/source.name).touch()
            (path/"TaigaTrunk.png").write_bytes((SOURCE/"TaigaTrunk.png").read_bytes())
            (path/"TaigaBud.png").write_bytes(b"version https://git-lfs.github.com/spec/v1\n")
            with self.assertRaisesRegex(ValueError, "check Git LFS: .*TaigaBud.png"):
                biome.export(path, path/"WLG-Plants")


if __name__ == "__main__":
    unittest.main()

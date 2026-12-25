"""Offline Taiga → SpeedTreeRaw tests. Run python3 -I -B Setup/RTX/tests/test_wlg_biome.py."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import needle_mesh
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
        self.assertIn("needle_mesh.py", names)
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
                self.assertEqual(mats[1].find('Map[@Name="Color"]').get("File"), "NeedleAtlas.png")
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

    def test_cutouts(self):
        # The sample traces opaque LOD-0 triangles. A full-size alpha card
        # would give a UV area fraction of 1, regardless of its texture.
        pattern = needle_mesh.patterns(SOURCE/"NeedleAtlas.png")
        _, (_, _, uv, indices), _ = biome.read_mesh(SOURCE/"TaigaFir.glb")

        def area(a, b, c):
            return ((b[0]-a[0])*(c[1]-a[1]) - (c[0]-a[0])*(b[1]-a[1]))/2

        masks = {}
        original, cropped = [0.]*4, [0.]*4
        for offset in range(0, len(indices), 3):
            tri = tuple(uv[j] for j in indices[offset:offset+3])
            tile = int(2*tri[0][0]) + 2*int(2*tri[0][1])
            original[tile] += area(*tri)
            if tri not in masks:
                vertices, ids = pattern(tri)
                pieces = [area(*(vertices[j][3:] for j in ids[k:k+3])) for k in range(0,len(ids),3)]
                self.assertTrue(all(piece > 0 for piece in pieces))
                masks[tri] = sum(pieces)
            cropped[tile] += masks[tri]
        for a, b, expected in zip(cropped, original, (.435, .461, .410, .384)):
            self.assertAlmostEqual(a/b * .994**2, expected, delta=.01)

    def test_missing_lfs_data(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"NeedleAtlas.png"
            path.write_bytes(b"version https://git-lfs.github.com/spec/v1\n")
            with self.assertRaisesRegex(ValueError, "RGBA atlas"):
                needle_mesh.patterns(path)


if __name__ == "__main__":
    unittest.main()

"""Check the real GLBs and importer guards without launching Unreal."""
from pathlib import Path
import runpy
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


cast = runpy.run_path(str(Path(__file__).with_name("import_cast.py")))
path_for = cast["object_path"]


class CastTest(unittest.TestCase):
    def test_ranger_seat_hat_and_camp(self):
        read = runpy.run_path(str(Path(__file__).with_name("build_meshes.py")))["_read"]
        doc, data = read(cast["prepare"]("Ranger")[0])
        joints = [doc["nodes"][i]["name"] for i in doc["skins"][0]["joints"]]
        self.assertEqual(len(joints), 70)
        positions = {}

        def place(i, parent):
            node = doc["nodes"][i]
            xyz = [a + 100*b for a, b in zip(parent, node.get("translation", [0]*3))]
            positions[node["name"]] = xyz
            for child in node.get("children", []):
                place(child, xyz)

        place(doc["skins"][0]["skeleton"], [0]*3)
        for side in "lr":
            knee = positions["calf_" + side]
            palm = positions["middle_01_" + side]
            self.assertLess(abs(palm[0] - knee[0]), 3)
            self.assertLess(abs(palm[2] - knee[2]), 4)
            self.assertTrue(8 < palm[1] - knee[1] < 13)
            self.assertGreater(knee[2] - positions["pelvis"][2], 35)

        def rows(part, key, fmt):
            acc = doc["accessors"][part["attributes"][key]]
            view = doc["bufferViews"][acc["bufferView"]]
            start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
            end = start + acc["count"] * struct.calcsize(fmt)
            return struct.iter_unpack(fmt, data[start:end])

        fire = set()
        for part in doc["meshes"][0]["primitives"]:
            slot = doc["materials"][part["material"]]["name"].removeprefix("M_Ranger_")
            if not (slot.startswith("Camp") or slot in ("Beaver", "Twill")):
                continue
            for p, bones, weights in zip(rows(part, "POSITION", "<3f"),
                                         rows(part, "JOINTS_0", "<4H"),
                                         rows(part, "WEIGHTS_0", "<4f")):
                active = {joints[i] for i, w in zip(bones, weights) if w > 0}
                if slot in ("CampFlame", "CampGold", "CampEmber"):
                    fire.update(active - {"root"})
                elif slot.startswith("Camp"):
                    self.assertEqual(active, {"root"})
                elif p[1] > 1.34:
                    self.assertEqual(active, {"head"})
        self.assertEqual(fire, {"hearth_a", "hearth_b", "hearth_c"})

    def test_source_geometry_and_rigs(self):
        for name in cast["CAST"]:
            with self.subTest(name=name):
                path, digest, bounds, slots = cast["prepare"](name)
                self.assertEqual(len(digest), 64)
                self.assertGreater(slots, 1)
                self.assertGreater(bounds[0][1] - bounds[0][0], 38)  # shoulder span
                self.assertGreater(bounds[1][1] - bounds[1][0], 15)  # front to back
                self.assertEqual(path_for(name), f"/Game/WLG_Story/Cast/{name}/{path.stem}/"
                                                 f"SkeletalMeshes/{path.stem}.{path.stem}")

    def test_import_only_into_empty_folders(self):
        build = cast["build"]
        registry = {}
        saved = []

        class Mesh:
            def __init__(self, path):
                self.get_path_name = lambda: path

        def import_tasks(tasks):
            task, = tasks
            name = task.destination_path.rsplit("/", 1)[1]
            self.assertTrue(task.automated)
            self.assertFalse(task.replace_existing)
            self.assertFalse(task.save)
            self.assertNotIn(path_for(name), registry)
            registry[path_for(name)] = Mesh(path_for(name))

        def task():
            obj = SimpleNamespace()
            obj.set_editor_property = lambda key, value: setattr(obj, key, value)
            return obj

        lib = SimpleNamespace(does_asset_exist=registry.__contains__, load_asset=registry.__getitem__,
                              does_directory_exist=lambda folder: False,
                              list_assets=lambda folder, *_: [p for p in registry if p.startswith(folder + "/")],
                              set_metadata_tag=setattr, get_metadata_tag=getattr,
                              save_loaded_assets=lambda assets, force: saved.extend(assets) or True)
        with tempfile.TemporaryDirectory() as temp:
            ue = SimpleNamespace(
                Paths=SimpleNamespace(project_content_dir=lambda: temp, convert_relative_path_to_full=str),
                EditorAssetLibrary=lib, LevelEditorSubsystem=None, get_editor_subsystem=lambda cls: None,
                SkeletalMesh=Mesh, AssetImportTask=task, log=lambda msg: None,
                AssetToolsHelpers=SimpleNamespace(get_asset_tools=lambda: SimpleNamespace(import_asset_tasks=import_tasks)))
            check = Mock()
            prepare = lambda name: (name + ".glb", name, [], 3)
            with patch.dict(sys.modules, unreal=ue), patch.dict(build.__globals__, prepare=prepare, verify=check):
                # A conflict in the second job must not import the first one.
                other = Path(temp) / "WLG_Story/Cast/Irina/Existing.uasset"
                other.parent.mkdir(parents=True)
                other.write_bytes(b"artist")
                with self.assertRaisesRegex(RuntimeError, "preserved"):
                    build()
                self.assertFalse(saved)
                self.assertEqual(other.read_bytes(), b"artist")
                other.unlink()
                build()
                build()
                self.assertEqual(len(saved), 4)
                self.assertEqual([c.kwargs["fresh"] for c in check.call_args_list], [True]*4 + [False]*4)
                setattr(registry[path_for("Juice")], cast["TAG"], "old")
                with self.assertRaisesRegex(RuntimeError, "preserved"):
                    build()
                self.assertEqual(len(saved), 4)
                # Import the camp independently of previously edited characters.
                del registry[path_for("Ranger")]
                build(("Ranger",))
                self.assertEqual([a.get_path_name() for a in saved[4:]], [path_for("Ranger")])
                self.assertEqual(getattr(registry[path_for("Juice")], cast["TAG"]), "old")

    def test_imported_rig_bounds_and_portrait(self):
        ue = Mock()
        ue.MaterialInstanceConstant = Mock
        mat = Mock()
        mat.get_name.return_value = "M_Juice_Portrait"
        mat.get_path_name.return_value = "/Game/WLG_Story/Cast/Juice/Materials/M_Juice_Portrait"
        editor = ue.MaterialEditingLibrary
        editor.get_texture_parameter_names.return_value = ["BaseColor"]
        tex = editor.get_material_instance_texture_parameter_value.return_value
        tex.get_path_name.return_value = "/Game/WLG_Story/Cast/Juice/Textures/Face"
        mesh = Mock()
        mesh.get_path_name.return_value = path_for("Juice")
        box = mesh.get_imported_bounds.return_value
        box.origin = SimpleNamespace(x=0, y=0, z=90)
        box.box_extent = SimpleNamespace(x=42, y=18, z=90)
        component = ue.SkeletalMeshComponent.return_value
        component.get_bone_index.return_value = 1
        component.get_num_materials.return_value = 1
        component.get_material.return_value = mat
        args = ue, "Juice", mesh, [(-42, 42), (-18, 18), (0, 180)], 1
        verify = cast["verify"]
        verify(*args, fresh=True)
        component.get_bone_index.side_effect = lambda key: -1 if key == "pinky_03_r" else 1
        with self.assertRaisesRegex(RuntimeError, "pinky_03_r"):
            verify(*args, fresh=False)
        component.get_bone_index.side_effect = None
        box.box_extent.z = .90
        with self.assertRaisesRegex(RuntimeError, "pivot"):
            verify(*args, fresh=False)
        box.box_extent.z = 90
        tex.get_path_name.return_value = "/Engine/Default"
        with self.assertRaisesRegex(RuntimeError, "portrait"):
            verify(*args, fresh=False)

        # A player with only the old coat and hand slots has no face.
        mesh.get_path_name.return_value = path_for("Player")
        hands, coat = Mock(), Mock()
        hands.get_name.return_value = "M_Player_Hands"
        coat.get_name.return_value = "M_Player_Wine"
        component.get_num_materials.return_value = 2
        component.get_material.side_effect = [hands, coat]
        with self.assertRaisesRegex(RuntimeError, "portrait"):
            verify(ue, "Player", mesh, args[3], 2, fresh=False)


if __name__ == "__main__":
    unittest.main()

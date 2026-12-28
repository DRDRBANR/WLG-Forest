"""Verify the optional, local-only UE mannequin overlay without starting Unreal."""
from pathlib import Path
import json
import re
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "Integrated")]
import native as n
import player_install as player


def read_player():
    path = n.ROOT / "Blender/Cast/SK_WLG_Player.glb"
    with path.open("rb") as stream:
        magic, version, _, size, chunk = struct.unpack("<4sIII4s", stream.read(20))
        if (magic, version, chunk) != (b"glTF", 2, b"JSON"):
            raise ValueError(f"Expected a local GLB, check Git LFS: {path}")
        return json.loads(stream.read(size))


class PlayerInstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.project = root / "TemporalForest"
        self.project.mkdir()
        self.engine = root / "UE-WLG59"
        self.source = self.engine / player.TEMPLATE
        self.target = self.project / player.DEST
        fake_home = patch.object(Path, "home", return_value=root)
        fake_home.start()
        self.addCleanup(fake_home.stop)

    def template(self, source):
        for name in (*player.REQUIRED, "Textures/Manny/test.ubulk", "Anims/Unarmed/Jog/run.uasset",
                     "Anims/Pistol/weapon.uasset", "Anims/Unarmed/Attack/attack.uasset", "Meshes/not_a_package.py"):
            path = source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(bytes.fromhex("c1832a9e") + path.name.encode())

    def test_local_edits_and_missing_sidecars(self):
        self.template(self.source)
        self.assertTrue(player.install(n, self.project, self.engine))
        for name in player.REQUIRED:
            self.assertEqual((self.source / name).read_bytes(), (self.target / name).read_bytes())
        self.assertTrue((self.target / "Anims/Unarmed/Jog/run.uasset").is_file())
        self.assertFalse((self.target / "Anims/Pistol").exists())
        self.assertFalse((self.target / "Anims/Unarmed/Attack").exists())
        self.assertFalse((self.target / "Meshes/not_a_package.py").exists())
        (self.target / player.MESH).write_bytes(b"edited")
        bulk = self.target / "Textures/Manny/test.ubulk"
        bulk.unlink()
        self.assertTrue(player.install(n, self.project, self.engine))
        self.assertEqual((self.target / player.MESH).read_bytes(), b"edited")
        self.assertTrue(bulk.is_file())

    def test_incomplete_engine_and_installed_template(self):
        self.assertFalse(player.install(n, self.project, self.engine))
        self.template(self.source)
        (self.source / player.MESH).write_text("version https://git-lfs.github.com/spec/v1")
        self.assertFalse(player.install(n, self.project, self.engine))
        self.assertFalse(self.target.exists())
        self.template(Path.home() / "Epic Games/UE_5.9" / player.TEMPLATE)
        self.assertTrue(player.install(n, self.project, self.engine))

    def test_failed_stage_never_publishes_mesh(self):
        self.template(self.source)
        with patch.object(player.shutil, "copyfile", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                player.install(n, self.project, self.engine)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_available_ue_template_skeleton_and_dependencies(self):
        engine = n.ROOT.parent / "UE-WLG59"
        if not (engine / player.TEMPLATE / player.MESH).is_file():
            self.skipTest("local UE 5.9 Templates and Feature Packs not installed")
        packages = player._packages(n, engine)
        mesh = packages[player.MESH].read_bytes()
        authored = read_player()
        for joint in authored["skins"][0]["joints"]:
            name = authored["nodes"][joint]["name"]
            if name not in ("jaw", "eye_r", "eye_l"):
                self.assertIn(name.encode() + b"\0", mesh)
        for side in ("l", "r"):
            for finger in ("thumb", "index", "middle", "ring", "pinky"):
                for segment in range(1, 4):
                    self.assertIn(f"{finger}_0{segment}_{side}".encode() + b"\0", mesh)
        for package in packages.values():
            refs = re.findall(rb"/Game/Characters/Mannequins/([A-Za-z0-9_/]+)", package.read_bytes())
            for ref in set(refs):
                self.assertIn(Path(ref.decode() + ".uasset"), packages, package.name)

    def test_driver_axes_and_separate_hands(self):
        doc = read_player()
        slots = {m["name"] for m in doc["materials"]}
        self.assertTrue({"M_Player_Hands", "M_Player_Wine"} <= slots)
        # UE maps GLB (X,Y,Z) to (X,Z,Y), then the component turns -90°.
        # Both shoulder-to-wrist and hip-to-foot chains must agree on left.
        points = {}
        def place(i, parent):
            node = doc["nodes"][i]
            x, y, z = node.get("translation", (0, 0, 0))
            p = tuple(a + b for a, b in zip(parent, (z, -x, y)))
            points[node["name"]] = p
            for child in node.get("children", ()):
                place(child, p)
        place(doc["skins"][0]["skeleton"], (0, 0, 0))
        for side, sign in (("l", -1), ("r", 1)):
            for bone in ("upperarm", "lowerarm", "hand", "middle_01", "thigh", "calf", "foot"):
                self.assertGreater(sign * points[f"{bone}_{side}"][1], 0.)
            self.assertGreater(points[f"ball_{side}"][0], points[f"foot_{side}"][0])


if __name__ == "__main__":
    unittest.main()

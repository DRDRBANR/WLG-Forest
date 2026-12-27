"""Cross-check the encounter's C++ references against the actual GLB files in the checkout."""
import json
from pathlib import Path
import re
import struct
import unittest

HERE = Path(__file__).resolve().parent
MODELS = HERE.parents[1] / "Blender/BlueHour"
CATALOG = {m["id"]: m for m in json.loads((MODELS / "Manifest.json").read_text(encoding="utf-8"))}
HEADER = (HERE / "JarEncounter.h").read_text(encoding="utf-8")


def glb(path):
    data = (MODELS / path).read_bytes()
    if data[:4] != b"glTF":
        raise ValueError(f"{path}: GLB missing. Run git lfs pull.")
    length = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20+length]), data[28+length:]


class Bindings(unittest.TestCase):
    def test_sockets(self):
        bindings = set(re.findall(r'"(\w+)\.(FX_\w+)"', HEADER))
        self.assertGreaterEqual(len(bindings), 9)
        for key, name in sorted(bindings):
            with self.subTest(model=key, socket=name):
                asset = CATALOG[key]
                socket = next(s for s in asset["sockets"] if s["id"] == name)
                nodes = glb(asset["path"])[0]["nodes"]
                idx = next(i for i, node in enumerate(nodes) if node["name"] == name)
                self.assertIn(idx, next(node for node in nodes if node["name"] == socket["parent"])["children"])
                # The manifest already uses UE's handedness. glTF Y is up, Z points right in this export.
                x, up, right = nodes[idx].get("translation", [0, 0, 0])
                for a, b in zip([100*x, 100*right, 100*up], socket["xyz_cm"]):
                    self.assertAlmostEqual(a, b, delta=0.001)
                if asset["sk"]:
                    sk = glb(asset["sk"])[0]
                    self.assertIn(socket["parent"], {sk["nodes"][i]["name"] for i in sk["skins"][0]["joints"]})

    def test_lid_keyframes(self):
        marks = dict(re.findall(r"\b(Open|Through|Closed)\s*=\s*([\d.]+)", HEADER))
        self.assertEqual(len(marks), 3)
        for file, clip in (("path", "A_Jar"), ("sk", "A_SK_Jar")):
            doc, buf = glb(CATALOG["Jar"][file])
            anim = next(a for a in doc["animations"] if a["name"] == clip)
            channel = next(c for c in anim["channels"] if c["target"]["path"] == "rotation"
                           and doc["nodes"][c["target"]["node"]]["name"] == "Lid")
            accessor = doc["accessors"][anim["samplers"][channel["sampler"]]["input"]]
            view = doc["bufferViews"][accessor["bufferView"]]
            self.assertEqual((accessor["componentType"], accessor["type"]), (5126, "SCALAR"))
            start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
            times = [struct.unpack_from("<f", buf, start+i*view.get("byteStride", 4))[0]
                     for i in range(accessor["count"])]
            for value in marks.values():
                self.assertLess(min(abs(t-float(value)) for t in times), 1e-6)
            self.assertAlmostEqual(max(times), float(marks["Closed"]), places=6)


if __name__ == "__main__":
    unittest.main()

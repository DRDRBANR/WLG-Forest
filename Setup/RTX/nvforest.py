"""Export WLG terrain to the separate nvpro-samples/dx12_forest_ray_tracing renderer."""
import argparse
from datetime import datetime
import importlib.util
import json
import math
from pathlib import Path
import struct
import zlib

ROOT = Path(__file__).resolve().parents[2]


def terrain_code():
    spec = importlib.util.spec_from_file_location("wlg_terrain", ROOT / "Tools/generate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def height_exr(width, height, rows):
    # OpenEXR v2, increasing Y, uncompressed planar BGR float scanlines.
    def attribute(name, kind, payload):
        return name + b"\0" + kind + b"\0" + struct.pack("<I", len(payload)) + payload

    bounds = struct.pack("<iiii", 0, 0, width - 1, height - 1)
    channels = b"".join(k + b"\0" + struct.pack("<iB3xii", 2, 0, 1, 1) for k in (b"B", b"G", b"R"))
    header = b"".join((
        struct.pack("<II", 20000630, 2),
        attribute(b"channels", b"chlist", channels + b"\0"),
        attribute(b"compression", b"compression", b"\0"),
        attribute(b"dataWindow", b"box2i", bounds),
        attribute(b"displayWindow", b"box2i", bounds),
        attribute(b"lineOrder", b"lineOrder", b"\0"),
        attribute(b"pixelAspectRatio", b"float", struct.pack("<f", 1.0)),
        attribute(b"screenWindowCenter", b"v2f", struct.pack("<ff", 0.0, 0.0)),
        attribute(b"screenWindowWidth", b"float", struct.pack("<f", 1.0)), b"\0"))
    first = len(header) + 8 * height
    table = b"".join(struct.pack("<Q", first + y * (8 + 12 * width)) for y in range(height))
    data = b"".join(struct.pack("<iI", y, width * 12) + struct.pack(f"<{width}f", *row) * 3
                    for y, row in enumerate(rows))
    return header + table + data


def png(width, height, bpp, data):
    def chunk(tag, body):
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))

    pitch = width * bpp
    if len(data) != height * pitch:
        raise ValueError("Invalid raster length")
    filtered = b"".join(b"\0" + data[i:i+pitch] for i in range(0, len(data), pitch))
    hdr = struct.pack(">IIBBBBB", width, height, 8, {1: 0, 3: 2}[bpp], 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", hdr) + chunk(b"IDAT", zlib.compress(filtered)) + chunk(b"IEND", b"")


def generate(out, biome=None):
    if biome is not None:
        biome = biome.resolve(strict=True)
        if not biome.is_dir() or not any(p.suffix.lower() == ".xml" for p in biome.rglob("*")):
            raise ValueError("Choose a local SpeedTree XML biome directory.")
    world = json.loads((ROOT / "Data/placements.json").read_text(encoding="utf-8-sig"))
    g = terrain_code()
    w, h = world["size"]
    if (w, h) != (g.W * 2, g.H * 2) or world["seed"] != g.SEED:
        raise ValueError("Terrain generator does not match the scene.")
    # WLG (x,y,z) -> sample (x,z,y). Grid row 0 is the negative Y boundary.
    heights, rgb, attr, forest = [], bytearray(), bytearray(), bytearray(w * h)
    for tree in world["objects"]:
        if tree["mesh"].startswith(("Fir", "Pine")):
            tx, ty, _ = tree["p"]
            cx, cy = tx + g.W, ty + g.H
            for j in range(max(0, int(cy) - 3), min(h, int(cy) + 4)):
                for i in range(max(0, int(cx) - 3), min(w, int(cx) + 4)):
                    if math.hypot(i + 0.5 - cx, j + 0.5 - cy) < 2.45:
                        forest[j*w+i] = 255
    for j in range(h):
        y = j + 0.5 - g.H
        row = []
        for i in range(w):
            x = i + 0.5 - g.W
            row.append(g.ground(x, y))
            shore, route = g.shore(x, y), g.dist(x, y)
            lake, path = shore < 0.962, route < 1.78
            if (shore < 1.065 or route < 4.2 or
                    min(math.dist((x, y), p) for p in (g.C, g.M)) < 12):
                forest[j*w+i] = 0
            snow = not (lake or path or forest[j*w+i])
            attr.extend((255 * lake, 255 * path, 255 * snow))
            surface = "Ice" if lake else "Rime" if shore < 1.035 else "PackedSnow" if path else "Powder"
            rgb.extend(bytes.fromhex(g.COLORS[surface]))
        heights.append(row)

    # Explicit density mask keeps the opening around both landmarks and the trail.
    maps = {"height": {"file": "Height.exr", "format": "exr"}, "albedo": "Snow.png",
            "attributes": [{"file": "Zones.png", "channelOrder": "rgba", "threshold": 0.5,
                            "channels": {"r": "water", "g": "trail", "b": "snow"}}],
            "highVegetationDensityMap": "Canopy.png"}
    view = next(v for v in world["views"] if v["name"] == "BlueIce")
    base = min(map(min, heights))
    def xyz(p):
        return [p[0], round(p[2] - base, 4), p[1]]
    config = {"terrain": {"geometry": {"terrainsizex": w, "terrainsizey": h, "maps": maps}},
              "camera": {"eye": xyz(view["pos"]), "ctr": xyz(view["target"]), "up": [0, 1, 0], "fov": 63},
              "cachePath": "Cache", "maxPlantsPerHectareLarge": 650,
              "maxPlantsPerHectareMedium": 95, "maxPlantsPerHectareSmall": 145,
              "maxPlantsPerHectareGroundCover": 215, "forestPtlasMaxInstanceCountPercentage": 75}
    if biome:
        config["biome"] = str(biome)
    out.mkdir(parents=True, exist_ok=False)
    (out / "Cache").mkdir()
    (out / "Height.exr").write_bytes(height_exr(w, h, heights))
    (out / "Snow.png").write_bytes(png(w, h, 3, rgb))
    (out / "Zones.png").write_bytes(png(w, h, 3, attr))
    (out / "Canopy.png").write_bytes(png(w, h, 1, forest))
    scene = out / "WLG.nvforest"
    scene.write_text(json.dumps(config, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("NVIDIA standalone scene:", scene)
    print(f"{w} x {h} m, elevations {base:.2f} to {max(map(max, heights)):.2f} m.")
    if not biome:
        print("Supply --biome with a SpeedTree XML directory when launching the NVIDIA renderer.")
    return scene


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("biome", type=Path, nargs="?", help="local NVIDIA sample biome folder with SpeedTree XML")
    args = p.parse_args()
    generate(ROOT / "Local/RTX/Scenes" / datetime.now().strftime("%Y%m%d-%H%M%S-%f"), args.biome)

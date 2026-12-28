"""Export WLG terrain to the separate nvpro-samples/dx12_forest_ray_tracing renderer."""
import argparse
from datetime import datetime
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import struct
import sys
import zlib

ROOT = Path(__file__).resolve().parents[2]
# Build-NVForest.cmd runs this script using Python -I.
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wlg_biome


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


def layout_files():
    """Only fall back to the old scene when the new layout is absent."""
    layout = ROOT / "Data/Boreal/Layout.json"
    selected = os.environ.get("WLG_MAP")
    if selected:
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,23}", selected):
            raise ValueError("Invalid WLG_MAP.")
        layout = layout.with_name(f"Layout_{selected}.json")
        if not layout.is_file():
            raise ValueError("Missing selected layout: " + selected)
    if not layout.exists():
        return (ROOT / "Data/placements.json",)
    name = json.loads(layout.read_text(encoding="utf-8-sig"))["level"]
    if (selected and selected != name) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,23}", name):
        raise ValueError("Invalid Boreal level name.")
    return layout, layout.with_name(f"Land_{name}.glb")


def read_land(path, w, h):
    # The GLB is an ordered (w+1) x (h+1) lattice of (x, elevation, y).
    (part,) = wlg_biome.read_mesh(path)
    positions = part[1]
    if len(positions) != (w + 1) * (h + 1):
        raise ValueError(f"Expected a {w+1} x {h+1} terrain grid: {path}")
    values = []
    for k, (x, z, y) in enumerate(positions):
        j, i = divmod(k, w + 1)
        if abs(x - (i - w/2)) > .001 or abs(y - (j - h/2)) > .001 or not math.isfinite(x+y+z):
            raise ValueError(f"Invalid grid coordinates at vertex {k} in {path}")
        values.append(z)
    # Each one-metre cell consists of two triangles sharing this diagonal.
    return [[.5 * (values[j*(w+1)+i+1] + values[(j+1)*(w+1)+i])
             for i in range(w)] for j in range(h)]


def trail_map(paths, w, h):
    """Minimum trail distance, capped outside the vegetation buffer."""
    distance = [25.] * (w*h)
    for line in paths:
        for (x, y, _), (xx, yy, _) in zip(line, line[1:]):
            dx, dy = xx-x, yy-y
            norm = dx*dx + dy*dy
            if norm < 1.e-6:
                continue
            left, right = max(0, int(min(x,xx)+w/2)-5), min(w, int(max(x,xx)+w/2)+6)
            for j in range(max(0, int(min(y,yy)+h/2)-5), min(h, int(max(y,yy)+h/2)+6)):
                b = j+.5-h/2-y
                for i in range(left,right):
                    a = i+.5-w/2-x
                    f = min(1., max(0., (a*dx+b*dy)/norm))
                    k = j*w+i
                    distance[k] = min(distance[k], (a-f*dx)**2 + (b-f*dy)**2)
    return list(map(math.sqrt, distance))


def boreal_views(world, shore):
    # Keep the camera on a cleared path when moving either building or the lake.
    outward = world["paths"][0]
    cx, cy = world["lake"]["xy"]
    water = world["lake"]["water"]
    bank = min((p for path in world["paths"] for p in path), key=lambda p: shore(*p[:2]))

    def eye(p):
        return [p[0], p[1], p[2]+1.65]

    return [
        {"name": "Porch", "pos": eye(outward[0]), "target": eye(outward[min(4,len(outward)-1)])},
        {"name": "BlueIce", "pos": eye(bank), "target": [cx, cy, water+1.6]},
        {"name": "Mill", "pos": eye(outward[-1]), "target": eye(outward[max(0,len(outward)-5)])},
    ]


def generate(out, biome=None, *, bench_views=None):
    if biome is not None:
        biome = biome.resolve(strict=True)
        if not biome.is_dir() or not any(p.suffix.lower() == ".xml" for p in biome.rglob("*")):
            raise ValueError("Choose a local SpeedTree XML biome directory.")
    manifest, *land = layout_files()
    world = json.loads(manifest.read_text(encoding="utf-8-sig"))
    g = terrain_code()
    w, h = g.W * 2, g.H * 2
    if land:
        terrain = read_land(land[0], w, h)
        trails = trail_map(world["paths"], w, h)
        landmarks = [world[k]["xy"] for k in ("cabin", "mill")]
        lake = world["lake"]
        ox, oy = lake["xy"]
        sx, sy = lake["scale"]
        water = lake["water"]
        if not (sx > 0 and sy > 0 and math.isfinite(water)):
            raise ValueError("Invalid lake scale or waterline.")

        def shoreline(x, y):
            return g.shore((x-ox)/sx + 2, (y-oy)/sy - 4)

        views = boreal_views(world, shoreline)
    else:
        if tuple(world["size"]) != (w, h) or world["seed"] != g.SEED:
            raise ValueError("Terrain generator does not match the scene.")
        landmarks = (g.C, g.M)
        views = world["views"]
    if bench_views is not None:
        bench_views.extend(views)
    shore_limit, path_limit, house_limit = (1.085, 3.65, 12.5) if land else (1.065, 4.2, 12.)
    # WLG (x,y,z) -> sample (x,z,y). Grid row 0 is the negative Y boundary.
    heights, rgb, attr, forest = [], bytearray(), bytearray(), bytearray(w * h)
    adult_count = 0
    for tree in world["objects"]:
        if tree["mesh"] not in wlg_biome.SPECIES:
            continue
        adult_count += 1
        tx, ty, _ = tree["p"]
        cx, cy = tx + g.W, ty + g.H
        radius = 2.3 + .8*tree["s"][0] if land else 2.45
        reach = math.ceil(radius)
        for j in range(max(0, int(cy)-reach), min(h, int(cy)+reach+1)):
            for i in range(max(0, int(cx)-reach), min(w, int(cx)+reach+1)):
                d = math.hypot(i+.5-cx, j+.5-cy)
                if d < radius:
                    # Overlapping crowns increase occupancy, never beyond 100%.
                    weight = round(255*(1-(d/radius)**2)) if land else 255
                    forest[j*w+i] = min(255, forest[j*w+i] + weight)
    for j in range(h):
        y = j + 0.5 - g.H
        row = []
        for i in range(w):
            x = i + 0.5 - g.W
            if land:
                shore, route = shoreline(x,y), trails[j*w+i]
                ice = shore <= 1. and terrain[j][i] <= water
                row.append(water if ice else terrain[j][i])
            else:
                shore, route = g.shore(x, y), g.dist(x, y)
                ice = shore < .962
                row.append(g.ground(x,y))
            # The last control line guides the swarm, not a lane in the snow.
            if land and "whiteout" in world and x >= world["whiteout"]["start"]:
                route = 25.
            path = route < 1.78 and not ice
            if (shore < shore_limit or route < path_limit or
                    min(math.dist((x, y), p) for p in landmarks) < house_limit):
                forest[j*w+i] = 0
            snow = not (ice or path or forest[j*w+i])
            attr.extend((255 * ice, 255 * path, 255 * snow))
            surface = "Ice" if ice else "Rime" if shore < 1.035 else "PackedSnow" if path else "Powder"
            rgb.extend(bytes.fromhex(g.COLORS[surface]))
        heights.append(row)

    # Explicit density mask keeps the opening around both landmarks and the trail.
    maps = {"height": {"file": "Height.exr", "format": "exr"}, "albedo": "Snow.png",
            "attributes": [{"file": "Zones.png", "channelOrder": "rgba", "threshold": 0.5,
                            "channels": {"r": "water", "g": "trail", "b": "snow"}}],
            "highVegetationDensityMap": "Canopy.png",
            "mediumVegetationDensityMap": "Canopy.png",
            "lowVegetationDensityMap": "Canopy.png"}
    view = next(v for v in views if v["name"] == "BlueIce")
    large, small = 650, 145
    if land:
        # Stock scatter counts eligible square metres. Grayscale weights
        # contribute to the sampling CDF, not the hectare denominator.
        area = sum(value > 0 for value in forest)
        young = sum(o["mesh"] in ("YoungFir","D_Sapling") for o in world["objects"])
        large = (adult_count + .5) * 10000 / area if area and adult_count else 0
        small = (young + .5) * 10000 / area if area and young else 0
        print(f'{world["level"]}: {adult_count} mature conifers; {large} per masked hectare.')
    base = min(map(min, heights))
    def xyz(p):
        return [p[0], round(p[2] - base, 4), p[1]]
    config = {"terrain": {"geometry": {"terrainsizex": w, "terrainsizey": h, "maps": maps}},
              "camera": {"eye": xyz(view["pos"]), "ctr": xyz(view["target"]), "up": [0, 1, 0], "fov": 63},
              "cachePath": "Cache", "maxPlantsPerHectareLarge": large,
              "maxPlantsPerHectareMedium": 95, "maxPlantsPerHectareSmall": small,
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

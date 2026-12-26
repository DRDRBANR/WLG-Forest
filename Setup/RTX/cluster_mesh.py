"""Build opaque Taiga meshes for Unreal with the same sprays as the NVIDIA exporter.

Run python3 -I -B Setup/RTX/cluster_mesh.py <staging-directory>. Ordinary
Boreal assets remain unchanged. Bind TaigaBud RGB to TaigaNeedle in UE.
The three *Tips meshes are instanced separately. The porch tree includes its
own PorchTips primitive, baubles and light sockets.
"""
import argparse
from array import array
from itertools import chain
import json
import math
import random
from pathlib import Path
import struct
import sys
import tempfile

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE))

import whorls
import wlg_biome as biome

SOURCE = HERE.parents[1] / "Data" / "Boreal"
TREES = (*biome.PLANTS, "TaigaFestive")
SLOTS = ("TaigaBark", "TaigaNeedle", "TaigaSnow")
DECOR = ("Lamp", "Cranberry", "Gilt", "PineNeedles", "PorchTips")


def normals(path):
    """Read crown.py's artist normals, including separate sides of folded blades."""
    raw = path.read_bytes()
    size, = struct.unpack_from("<I", raw, 12)
    doc = json.loads(raw[20:20+size])
    data = memoryview(raw)[28+size:]
    for part in doc["meshes"][0]["primitives"]:
        accessor = doc["accessors"][part["attributes"]["NORMAL"]]
        view = doc["bufferViews"][accessor["bufferView"]]
        nbytes = 12 * accessor["count"]
        start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
        if (accessor["type"] != "VEC3" or accessor["componentType"] != 5126
                or view.get("byteStride", 12) != 12 or nbytes > view["byteLength"]
                or start < 0 or start+nbytes > len(data)):
            raise ValueError(f"Invalid Taiga NORMAL stream in {path}")
        yield list(struct.iter_unpack("<fff", data[start:start+nbytes]))


def spray_normals(pos, ids):
    """Area-weighted normals. Seams and individual blades have independent indices."""
    count = len(pos)
    if not ids or len(ids) % 3 or min(ids) < 0 or max(ids) >= count:
        raise ValueError("Invalid Taiga spray triangles")
    nx, ny, nz = (array("d", [0.]) * count for _ in range(3))
    for k in range(0, len(ids), 3):
        corners = ids[k:k+3]
        a, b, c = (pos[j] for j in corners)
        x, y, z = b[0]-a[0], b[1]-a[1], b[2]-a[2]
        u, v, w = c[0]-a[0], c[1]-a[1], c[2]-a[2]
        dx, dy, dz = y*w-z*v, z*u-x*w, x*v-y*u
        if not (dx or dy or dz):
            raise ValueError("Degenerate spray triangle")
        for j in corners:
            nx[j] += dx
            ny[j] += dy
            nz[j] += dz
    return zip(nx, ny, nz)


def proxy_sprays(key, source):
    """Replace each spiny shoot by one closed, tapered volume on the same axis."""
    from whorls import add, arc, frame, sample, shoots, sub, unit
    rng = random.Random(5*whorls.SEED[key]).uniform
    radius = .045 if key == "TaigaPine" else .034 if key == "TaigaFir" else .024
    points, uv, ids = [], [], []
    sides = 3 if key == "TaigaFestive" else 4
    for line, tile, leader, secondary in shoots(key, *source):
        extent = arc(line)
        start = .38 if leader else 0.
        base, _ = sample(line, start)
        tip, forward = sample(line, 1.)
        width = min(extent*.42, radius * rng(.80, 1.15))
        tip = add(tip, forward, .69*width)
        x, y = frame(unit(sub(tip, base)))
        phase = rng(0., math.tau)
        tone = rng(.19, .37)
        k = len(points)
        points.extend((base, tip))
        uv.extend(((tone, .04), (tone+.31, .96)))
        # A second ring follows the bend of longer or more exposed shoots.
        rings = (.44,) if secondary and extent < .145 else (.27, .73)
        for j, t in enumerate(rings):
            center, _ = sample(line, start+(1.-start)*t)
            ring = len(points)
            for i in range(sides):
                angle = phase+math.tau*i/sides
                w = width*rng(.74, 1.18)*(1.-.33*t)
                points.append(add(add(center, x, w*math.cos(angle)), y, w*math.sin(angle)))
                uv.append((tone+.19*i/sides, .16+.65*t))
                a, b = ring+i, ring+(i+1)%sides
                if j:
                    ids.extend((a-sides, b-sides, b, a-sides, b, a))
                else:
                    ids.extend((k, b, a))
                if j == len(rings)-1:
                    ids.extend((k+1, a, b))
    return points, uv, ids


def proxy_snow(extra):
    """Keep the original ends and four equatorial vertices of each snow pillow."""
    source, _, triangles = extra
    # whorls.powder uses seven rings of eight vertices plus two poles.
    if len(source) % 58 or len(triangles)*58 != len(source)*112*3:
        raise ValueError("Unexpected powder layout")
    points, uv, ids = [], [], []
    for i in range(0, len(source), 58):
        k = len(points)
        # The lower cap immediately follows the first ring in whorls.powder.
        points.extend(source[i+a] for a in (8, 57, 25, 31, 29, 27))
        uv.extend(((.5, .04), (.5, .96), (.1, .5), (.3, .5), (.5, .5), (.7, .5)))
        for j in range(4):
            a, b = k+2+j, k+2+(j+1)%4
            ids.extend((k, b, a, k+1, a, b))
    return points, uv, ids


def tangents(xyz, normals_out, uv, indices):
    """Export a finite orthogonal tangent basis for the unreduced proxy LOD."""
    xyz = list(struct.iter_unpack("<3f", xyz))
    uv = list(struct.iter_unpack("<2f", uv))
    ts = [(0., 0., 0.)]*len(xyz)
    bs = [(0., 0., 0.)]*len(xyz)
    sub, add, unit, cross = whorls.sub, whorls.add, whorls.unit, whorls.cross
    for a, b, c in struct.iter_unpack("<3I", indices):
        p, q = sub(xyz[b], xyz[a]), sub(xyz[c], xyz[a])
        u, v = uv[a]
        du, dv = uv[b][0]-u, uv[b][1]-v
        eu, ev = uv[c][0]-u, uv[c][1]-v
        det = du*ev-eu*dv
        if abs(det) < 1e-8 or not math.hypot(*cross(p, q)):
            raise ValueError("Degenerate proxy UV or triangle")
        t = unit(tuple((ev*x-dv*y)/det for x,y in zip(p,q)))
        h = unit(tuple((du*y-eu*x)/det for x,y in zip(p,q)))
        for i in (a, b, c):
            ts[i], bs[i] = add(ts[i], t, 1.), add(bs[i], h, 1.)
    result = bytearray()
    for n, t, b in zip(struct.iter_unpack("<3f", normals_out), ts, bs):
        # Opposite sides of a closed ring can cancel at the poles.
        h = cross(n, t)
        t = unit(cross(h, n)) if math.hypot(*h) > 1e-6 else whorls.frame(n)[0]
        sign = -1. if sum(x*y for x,y in zip(cross(n,t), b)) < 0 else 1.
        result += struct.pack("<4f", *t, sign)
    return result


def parts(source, proxy=False):
    # Stay in Y-up, metres, ordinary glTF winding and UVs throughout.
    # Only the XML route needs an additional transform for NVIDIA's reader.
    key = source.stem
    base = list(biome.read_mesh(source))
    if tuple(mat["name"] for mat, *_ in base) != SLOTS + (DECOR if key == "TaigaFestive" else ()):
        raise ValueError(f"Unexpected Taiga slots in {source}")
    needle_input = base[1][1:]
    for (mat, pos, uv, ids), ns in zip(base, normals(source)):
        if len(ns) != len(pos):
            raise ValueError(f"Mismatched normal count in {source}")
        if mat["name"] == "TaigaNeedle":
            pos, uv, ids = proxy_sprays(key, needle_input) if proxy else whorls.sprays(key, pos, uv, ids)
            ns = spray_normals(pos, ids)
        elif mat["name"] == "TaigaSnow":
            extra = whorls.powder(key, *needle_input)
            if proxy:
                extra = proxy_snow(extra)
            if extra[2]:
                ns = chain(ns, spray_normals(extra[0], extra[2]))
                pos, uv, ids = whorls.extend((pos, uv, ids), extra)
        yield mat, pos, ns, uv, ids


def streams(pos, ns, uv, ids):
    """Weld matching float32 corners, retaining UV seams and blade edges."""
    if len(uv) != len(pos):
        raise ValueError("Mismatched crown attributes")
    points, normals_out, texels = bytearray(), bytearray(), bytearray()
    remap, lookup = [], {}
    pack = struct.Struct("<8f").pack
    lower, upper = [math.inf]*3, [-math.inf]*3
    for p, n, tex in zip(pos, ns, uv):
        length = math.hypot(*n)
        if not (0. < length < math.inf and all(map(math.isfinite, (*p, *tex)))):
            raise ValueError("Invalid crown vertex")
        v = pack(*p, n[0]/length, n[1]/length, n[2]/length, *tex)
        idx = lookup.get(v)
        if idx is None:
            idx = lookup[v] = len(lookup)
            points += v[:12]
            normals_out += v[12:24]
            texels += v[24:]
            for axis, value in enumerate(struct.unpack_from("<3f", v)):
                if value < lower[axis]:
                    lower[axis] = value
                if value > upper[axis]:
                    upper[axis] = value
        remap.append(idx)
    del lookup
    if len(remap) != len(pos):
        raise ValueError("Mismatched crown normals")
    indices = array("I", (remap[i] for i in ids))
    if sys.byteorder != "little":
        indices.byteswap()
    return points, normals_out, texels, memoryview(indices).cast("B"), lower, upper


def encode(source, target, proxy=False):
    blob, views, accessors, materials, layers = bytearray(), [], [], [], []

    def store(buf, kind, **bounds):
        indexes = kind == "SCALAR"
        stride = {"SCALAR": 4, "VEC2": 8, "VEC3": 12, "VEC4": 16}[kind]
        views.append(dict(buffer=0, byteOffset=len(blob), byteLength=len(buf),
                          target=34963 if indexes else 34962))
        accessors.append(dict(bufferView=len(views)-1, type=kind, count=len(buf)//stride,
                              componentType=5125 if indexes else 5126, **bounds))
        blob.extend(buf)
        return len(accessors)-1

    total = 0
    for mat, pos, ns, uv, ids in parts(source, proxy):
        xyz, normal, st, indices, lo, hi = streams(pos, ns, uv, ids)
        attributes = dict(POSITION=store(xyz, "VEC3", min=lo, max=hi),
                          NORMAL=store(normal, "VEC3"), TEXCOORD_0=store(st, "VEC2"))
        if proxy:
            attributes["TANGENT"] = store(tangents(xyz, normal, st, indices), "VEC4")
        layers.append(dict(attributes=attributes, mode=4, material=len(materials),
                           indices=store(indices, "SCALAR")))
        if mat["name"] in ("TaigaNeedle", "TaigaSnow", "PorchTips"):
            mat.update(doubleSided=True, alphaMode="OPAQUE")
        materials.append(mat)
        total += len(ids)//3
    name = source.stem
    doc = dict(asset=dict(version="2.0", generator="WLG Taiga Geometry"), scene=0,
               scenes=[dict(nodes=[0])], nodes=[dict(name=name, mesh=0)],
               meshes=[dict(name=name, primitives=layers)], materials=materials,
               buffers=[dict(byteLength=len(blob))], bufferViews=views, accessors=accessors)
    meta = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode()
    meta += b" " * (-len(meta) % 4)
    with target.open("wb") as stream:
        stream.write(struct.pack("<4sIII4s", b"glTF", 2, 28+len(meta)+len(blob), len(meta), b"JSON"))
        stream.write(meta)
        stream.write(struct.pack("<I4s", len(blob), b"BIN\0"))
        stream.write(blob)
    return total


def export(folder, boreal=SOURCE, proxy=False):
    folder, boreal = Path(folder).resolve(), Path(boreal).resolve()
    if proxy:
        folder = (folder/"Proxy").resolve()
    if folder in (SOURCE.resolve(), boreal):
        raise ValueError("Use a staging directory outside the source folder.")
    folder.mkdir(parents=True, exist_ok=True)
    counts = {}
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        for key in TREES:
            file = key+".glb"
            counts[key] = encode(boreal/file, Path(temp)/file, proxy)
        for key in counts:
            file = key+".glb"
            (Path(temp)/file).replace(folder/file)
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--proxy", action="store_true", help="Only generate the Proxy/ fallback GLBs")
    args = parser.parse_args()
    print(export(args.folder, proxy=args.proxy))

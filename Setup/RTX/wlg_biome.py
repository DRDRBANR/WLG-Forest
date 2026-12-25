"""Export our indexed glTF conifers to the static plant subset of SpeedTreeRaw.

Matches nvpro-samples/dx12_forest_ray_tracing 86e32b7, forest_loader_speedtree_xml.cpp.
Each material primitive is a rigid <Object>. NVIDIA rebuilds normals from topology,
creates a skeleton root, and classifies plant sizes by XML filename.
"""
import json
import math
from pathlib import Path
import struct
import xml.etree.ElementTree as ET

SPECIES = ("FirA", "FirB", "PineA", "PineB", "FirDistant", "PineDistant")


def number(f):
    if not math.isfinite(f):
        raise ValueError("Non-finite plant component")
    return format(f, ".9g")


def read_mesh(source):
    raw = source.read_bytes()
    sig, version, length, size, kind = struct.unpack_from("<4sIII4s", raw)
    if (sig, version, length, kind) != (b"glTF", 2, len(raw), b"JSON"):
        raise ValueError(f"Bad GLB/LFS placeholder: {source}")
    doc = json.loads(raw[20:20+size])
    bsize, kind = struct.unpack_from("<I4s", raw, 20+size)
    data = memoryview(raw)[28+size:]
    if bsize != len(data) or kind != b"BIN\0" or len(doc["meshes"]) != 1:
        raise ValueError(f"Expected a WLG single-mesh GLB: {source}")

    def get(index, kind):
        a = doc["accessors"][index]
        view = doc["bufferViews"][a["bufferView"]]
        fmt, typ = {"SCALAR": ("<I", 5125), "VEC3": ("<fff", 5126), "VEC2": ("<ff", 5126)}[kind]
        if (a["type"], a["componentType"]) != (kind, typ) or "byteStride" in view:
            raise ValueError(f"Unsupported layout: {source}")
        start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        end = start + a["count"] * struct.calcsize(fmt)
        if end > len(data) or start < 0:
            raise ValueError("Accessor out of bounds")
        return list(struct.iter_unpack(fmt, data[start:end]))

    for part in doc["meshes"][0]["primitives"]:
        attributes = part["attributes"]
        xyz = get(attributes["POSITION"], "VEC3")
        uv = get(attributes["TEXCOORD_0"], "VEC2")
        ids = [row[0] for row in get(part["indices"], "SCALAR")]
        if not ids or len(ids) % 3 or max(ids) >= len(xyz) or len(uv) != len(xyz) or part.get("mode", 4) != 4:
            raise ValueError(f"Invalid indexed triangles: {source}")
        yield doc["materials"][part["material"]], xyz, uv, ids


def encode(source, target):
    root = ET.Element("SpeedTreeRaw")
    materials = ET.SubElement(root, "Materials")
    ET.SubElement(root, "Bones")  # BoneID -1 resolves to the loader's synthetic root.
    objs = ET.SubElement(root, "Objects")
    total = 0
    for i, (mat, pos, uv, ids) in enumerate(read_mesh(source)):
        name = mat["name"]
        pbr = mat["pbrMetallicRoughness"]
        needles = name in ("TwInner", "TwFir", "TwPine", "TwSilver")
        material = ET.SubElement(materials, "Material", ID=str(i),
                                 Name=name + ("Needle" if needles else ""), TwoSided="0")
        def color_map(label, values):
            ET.SubElement(material, "Map", Name=label, **{
                "Color"+k: number(v) for k, v in zip("RGB", values)})
        color_map("Color", pbr["baseColorFactor"][:3])
        color_map("Specular", [(1.0-pbr["roughnessFactor"])**2]*3)
        color_map("Gloss", [pbr.get("metallicFactor", 0.0)]*3)
        obj = ET.SubElement(objs, "Object")
        pts = ET.SubElement(obj, "Points")
        # Undo the WLG GLB writer's reflection and winding change; NVIDIA swaps
        # plant Y/Z after deriving normals, and converts V to 1-V on import.
        unique = dict.fromkeys(pos)
        lut = {p: n for n, p in enumerate(unique)}
        for name_axis, axis in zip("XYZ", (0, 2, 1)):
            ET.SubElement(pts, name_axis).text = " ".join(number(p[axis]) for p in unique)
        verts = ET.SubElement(obj, "Vertices")
        ET.SubElement(verts, "BoneID").text = "-1 " * len(uv)
        ET.SubElement(verts, "GeometryType").text = "0 " * len(uv)
        ET.SubElement(verts, "TexcoordU").text = " ".join(number(u) for u, v in uv)
        ET.SubElement(verts, "TexcoordV").text = " ".join(number(1-v) for u, v in uv)
        tris = ET.SubElement(obj, "Triangles", Material=str(i))
        ids[1::3], ids[2::3] = ids[2::3], ids[1::3]
        ET.SubElement(tris, "PointIndices").text = " ".join(str(lut[pos[j]]) for j in ids)
        ET.SubElement(tris, "VertexIndices").text = " ".join(map(str, ids))
        total += len(ids)//3
    if not total:
        raise ValueError("Empty tree")
    ET.ElementTree(root).write(target, encoding="utf-8", xml_declaration=True)
    return total


def export(meshes, folder):
    files = [Path(meshes)/("Tw_"+name+".glb") for name in SPECIES]
    if not all(p.is_file() for p in files):
        raise ValueError(f"Install all six Tw_*.glb conifers in {meshes} first.")
    folder.mkdir()
    result = {}
    for src in files:
        dest = folder/(src.stem+".xml")
        result[src.stem] = encode(src, dest)
    print("WLG biome:", len(result), "plants,", sum(result.values()), "source triangles.")
    return result

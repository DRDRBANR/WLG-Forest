"""Export WLG's Taiga GLBs to nvpro-samples/dx12_forest_ray_tracing 86e32b7.

The sample bakes its own LODs. Keep hero branches and modeled needles, build
geometry for masked sprays, and bind the local textures by relative name.
"""
from collections import defaultdict
import json
import math
from pathlib import Path
import shutil
import struct
import xml.etree.ElementTree as ET

import needle_mesh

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


# SPECIES describes placement labels, which are distinct from source meshes.
PLANTS = {"TaigaFir": "TaigaFir.xml", "TaigaPine": "TaigaPine.xml",
          "TaigaYoung": "TaigaYoung_small.xml"}
TEXTURES = {"TaigaBark": "TaigaTrunk.png", "TaigaNeedle": "NeedleAtlas.png",
            "TaigaNeedleTips": "TaigaBud.png"}
NORMAL = "TaigaTrunk_N.png"


def source_paths(boreal):
    folder = Path(boreal)
    return [Path(needle_mesh.__file__).resolve(),
            *(folder/(key+suffix) for key in PLANTS for suffix in (".glb", "Tips.glb")),
            *(folder/f for f in (*TEXTURES.values(), NORMAL))]


def output_names():
    return (*PLANTS.values(), *TEXTURES.values(), NORMAL, "plant_categorization.json")


def split_trunk(pos, ids):
    """The main stem is the connected bark component containing the leader."""
    links = defaultdict(set)
    for i in range(0, len(ids), 3):
        triangle = [pos[k] for k in ids[i:i+3]]
        for p in triangle:
            links[p].update(triangle)
    stem, todo = set(), {max(links, key=lambda p: p[1])}
    while todo:
        p = todo.pop()
        stem.add(p)
        todo.update(links[p]-stem)
    trunk, branches = [], []
    for i in range(0, len(ids), 3):
        layer = trunk if pos[ids[i]] in stem else branches
        layer.extend(ids[i:i+3])
    if not branches or min(p[1] for p in stem) >= 0:
        raise ValueError("Expected a separate continuous Taiga trunk extending below ground.")
    return trunk, branches


def material(parent, index, name, pbr):
    needle = "Needle" in name
    mat = ET.SubElement(parent, "Material", ID=str(index), Name=name, TwoSided=str(int(needle)))

    def rgb(label, values, **attrs):
        ET.SubElement(mat, "Map", Name=label, **attrs,
                      **{"Color"+axis: number(v) for axis, v in zip("RGB", values)})

    if name in TEXTURES:
        # The imported PBR factor multiplies the sampled color. Do not tint
        # the bark or the powder on the foliage with the GLB fallback color.
        rgb("Color", (1., 1., 1.), File=TEXTURES[name])
    else:
        rgb("Color", pbr["baseColorFactor"][:3])
    if name == "TaigaBark":
        ET.SubElement(mat, "Map", Name="Normal", File=NORMAL)
    rgb("Specular", [(1.0-pbr["roughnessFactor"])**2]*3)
    rgb("Gloss", [pbr.get("metallicFactor", 0.0)]*3)


def layer(meshes, objects, key, slot, kind, pos, uv, ids):
    """A nonzero local pivot classifies non-trunk layers as foliage in the sample.

    input_player.cpp uses every identity-transform eBranch at level zero to
    infer trunk collision. Giving all layers an identity transform creates
    invisible walls as wide as the outermost branch.
    """
    lookup, indices = {}, []
    for j in ids:
        indices.append(lookup.setdefault((pos[j], uv[j]), len(lookup)))
    if not indices:
        raise ValueError(f"No triangles for {key} {kind}")
    vertices = list(lookup)
    del lookup
    pivot = 0. if kind == "Stem" else sum(p[1] for p, _ in vertices)/len(vertices)
    mesh_id = str(len(meshes))
    mesh = ET.SubElement(meshes, "Mesh", ID=mesh_id, Name=key+"_"+kind)
    lod = ET.SubElement(mesh, "LOD", Level="0")
    verts = ET.SubElement(lod, "Vertices")
    # glTF stores (x,z,y) relative to WLG. NVIDIA swaps Y and Z after deriving
    # normals and flips V on import. Undo the GLB winding swap as well.
    for name, axis in zip("XYZ", (0, 2, 1)):
        origin = pivot if axis == 1 else 0.
        ET.SubElement(verts, name).text = " ".join(number(p[axis]-origin) for p, _ in vertices)
    ET.SubElement(verts, "TexcoordU").text = " ".join(number(st[0]) for _, st in vertices)
    ET.SubElement(verts, "TexcoordV").text = " ".join(number(1.-st[1]) for _, st in vertices)
    indices[1::3], indices[2::3] = indices[2::3], indices[1::3]
    ET.SubElement(lod, "TriangleIndices").text = " ".join(map(str, indices))

    obj = ET.SubElement(objects, "Object")
    ref = ET.SubElement(obj, "LeafReferences", Material=str(slot))
    # Bone -1 is the synthetic root. One shared transform per layer rather
    # than a separate PTLAS instance per twig or per individual needle.
    for name, value in (("MeshID", mesh_id), ("BoneID", "-1"), ("X", "0"), ("Y", "0"),
                        ("Z", number(pivot)), ("Scale", "1"), ("RotAxisX", "0"),
                        ("RotAxisY", "0"), ("RotAxisZ", "1"), ("RotAngle", "0")):
        ET.SubElement(ref, name).text = value
    return len(indices)//3


def encode(source, target, pattern):
    root = ET.Element("SpeedTreeRaw")
    materials = ET.SubElement(root, "Materials")
    meshes = ET.SubElement(root, "Meshes")
    ET.SubElement(root, "Bones")
    objects = ET.SubElement(root, "Objects")
    key = source.stem
    total = 0
    slots = set()
    for mat, pos, uv, ids in read_mesh(source):
        name = mat["name"]
        if name in slots or name not in ("TaigaBark", "TaigaNeedle", "TaigaSnow"):
            raise ValueError(f"Unexpected material {name} in {source}")
        slot = len(slots)
        slots.add(name)
        material(materials, slot, name, mat["pbrMetallicRoughness"])
        if name == "TaigaBark":
            stem, ids = split_trunk(pos, ids)
            total += layer(meshes, objects, key, slot, "Stem", pos, uv, stem)
        elif name == "TaigaNeedle":
            pos, uv, ids = needle_mesh.cutouts(pos, uv, ids, pattern)
        total += layer(meshes, objects, key, slot, name, pos, uv, ids)
    if len(slots) != 3:
        raise ValueError(f"Incomplete Taiga tree: {source}")
    (tips,) = read_mesh(source.with_name(key+"Tips.glb"))
    material(materials, len(slots), "TaigaNeedleTips", tips[0]["pbrMetallicRoughness"])
    total += layer(meshes, objects, key, len(slots), "Tips", *tips[1:])
    ET.ElementTree(root).write(target, encoding="utf-8", xml_declaration=True)
    return total


def export(boreal, folder):
    boreal = Path(boreal)
    for src in source_paths(boreal):
        if not src.is_file():
            raise ValueError(f"Missing Taiga input {src}. Run Connect to fetch the complete project.")
    folder.mkdir()
    for name in (*TEXTURES.values(), NORMAL):
        source = boreal/name
        with source.open("rb") as stream:
            if stream.read(8) != b"\x89PNG\r\n\x1a\n":
                raise ValueError(f"Expected PNG, check Git LFS: {source}")
        shutil.copyfile(source, folder/name)
    pattern = needle_mesh.patterns(folder/TEXTURES["TaigaNeedle"])
    counts = {key: encode(boreal/(key+".glb"), folder/filename, pattern)
              for key, filename in PLANTS.items()}
    categories = {"large": [PLANTS["TaigaFir"], PLANTS["TaigaPine"]],
                  "small": [PLANTS["TaigaYoung"]]}
    (folder/"plant_categorization.json").write_text(
        json.dumps({"plant_categories": categories}, indent=2)+"\n", encoding="utf-8")
    print("WLG biome:", len(counts), "plants,", sum(counts.values()), "source triangles.")
    return counts

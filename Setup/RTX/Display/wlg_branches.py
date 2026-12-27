"""Experimental NVIDIA SpeedTree export. Only the pinned Taiga adults have
verified component boundaries. Preserve the ordinary exporter for Young.
"""
import hashlib
import json
import math
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

import whorls
import wlg_biome as b

_DIGESTS = {
    "TaigaFir": ("021d16475e52009debe739b6b580a174c24d4ae0ad8253a256755d48cebc90b1",
                 "ceff60252bc87d262458b4685dc357b699edbaf2150dbcfd1532c0ac8c5fdc83"),
    "TaigaPine": ("8f5e98265471d59259e9eb3f0a998b1ea0a1d8d18b8b25d1765466964d13dda8",
                  "c7d8eb0090c4ca2d6166694905f1ca09f0b3ec19137f6b91d914dc6a8aedcd01"),
}
_COUNT = 3
# crown.tree: a 3-step folded leader, crossed fan, five twigs on either side.
_FAN = 36 + 12 + 2 * (2 * (24 + 12) + 3 * 12)
_WOOD = 3 * 5 * 6


def _bone(bones, ident, parent, start, end):
    attrs = {label + axis: b.number(p[j]) for label, p in (("Start", start), ("End", end))
             for axis, j in zip("XYZ", (0, 2, 1))}
    ET.SubElement(bones, "Bone", ID=str(ident), ParentID=str(parent), **attrs)


def _encode(source, target):
    key = source.stem
    tips = source.with_name(key + "Tips.glb")
    if tuple(hashlib.sha256(p.read_bytes()).hexdigest() for p in (source, tips)) != _DIGESTS[key]:
        raise ValueError(f"{key} geometry changed. Use the standard exporter.")
    bark, fans, snow = b.read_mesh(source)
    (detail,) = b.read_mesh(tips)
    root = ET.Element("SpeedTreeRaw")
    materials, meshes, bones, objects = (ET.SubElement(root, tag)
                                         for tag in ("Materials", "Meshes", "Bones", "Objects"))
    for slot, data in enumerate((bark, fans, snow, detail)):
        name = data[0]["name"] if slot < 3 else "TaigaNeedleTips"
        b.material(materials, slot, name, data[0]["pbrMetallicRoughness"])

    def emit(slot, kind, owner, p, uv, ids):
        if not ids:
            return 0
        count = b.layer(meshes, objects, key, slot, kind, p, uv, ids)
        if owner >= 0:
            objects[-1].find("LeafReferences/BoneID").text = str(2 * owner)
            meshes[-1].set("Name", key + "_" + kind + "_" + str(owner))
        return count

    p, uv, ids = bark[1:]
    stem, wood = b.split_trunk(p, ids)
    total = emit(0, "Stem", -1, p, uv, stem)
    # Buttresses and broken stubs precede the complete primary branches.
    stubs = 6 if key == "TaigaFir" else 17
    first = 7 * 6 * 3 * 6 + stubs * 5 * 2 * 6 + (stubs + 2) // 3 * 18
    total += emit(0, "TaigaBark", -1, p, uv, wood[:first] + wood[first + _COUNT*_WOOD:])
    leaders, tips_by_owner = [], []
    for i in range(_COUNT):
        axes = list(whorls.axes(fans[1], fans[2], fans[3][_FAN*i:_FAN*(i+1)]))
        if len(axes) != 11 or len(axes[0][0]) != 4:
            raise ValueError("Unexpected crown layout")
        line = axes[0][0]
        leaders.append(line)
        tips_by_owner.extend((axis[-1], i) for axis, *_ in axes)
        wood_ids = wood[first+i*_WOOD:first+(i+1)*_WOOD]
        if math.dist(p[wood_ids[0]], line[0]) > .1 or math.dist(p[wood_ids[-2]], line[-1]) > .02:
            raise ValueError("Branch root/tip mismatch")
        _bone(bones, 2*i, -1, line[0], line[-1])
        # computeBoneShaftEnds uses child origins, not the XML End fields.
        _bone(bones, 2*i+1, 2*i, line[-1], whorls.add(line[-1], whorls.sub(line[-1],line[-2]), .1))
        total += emit(0, "TaigaBark", i, p, uv, wood_ids)

    # Replaying short prefixes keeps the RNG sequence identical to the full
    # export. Each contiguous range holds whole shoots including all needles.
    for slot, kind, generate in ((1, "TaigaNeedle", whorls.sprays), (2, "TaigaSnow", whorls.powder)):
        cuts = [(0, 0)]
        for i in range(1, _COUNT+1):
            partial = generate(key, fans[1], fans[2], fans[3][:_FAN*i])
            cuts.append((len(partial[0]), len(partial[2])))
            del partial
        p, uv, ids = generate(key, *fans[1:])
        cuts.append((len(p), len(ids)))
        for i, ((lo, a), (hi, z)) in enumerate(zip(cuts, cuts[1:])):
            local = [j-lo for j in ids[a:z]]
            if local and (min(local) != 0 or max(local) != hi-lo-1):
                raise ValueError("Shoot crosses a bone boundary")
            owner = i if i < _COUNT else -1
            total += emit(slot, kind, owner, p[lo:hi], uv[lo:hi], local)
            del local
        del p, uv, ids

    # crown.frost writes a 5x5 pillow; taiga_detail.tips writes a distinct
    # paired spine followed by its folded blades. Never split either object.
    for slot, kind, (_, p, uv, ids) in ((2, "Frost", snow), (3, "Tips", detail)):
        groups = {-1: [], **{i: [] for i in range(_COUNT)}}
        if slot == 2:
            breaks = list(range(0, len(ids), 96))
        else:
            breaks = [j for j in range(0, len(ids), 6) if uv[ids[j]][1] < .05]
        if not breaks or breaks[0] != 0:
            raise ValueError("Unrecognised detail strips")
        for a, z in zip(breaks, breaks[1:] + [len(ids)]):
            if slot == 2:
                center = tuple(sum(row)/96 for row in zip(*(p[k] for k in ids[a:z])))
                dist, owner = min((math.dist(center, whorls.sample(line, j/50)[0]), i)
                                  for i, line in enumerate(leaders) for j in range(5, 46))
                if dist > .16:
                    owner = -1
            else:
                dist, owner = min((math.dist(p[ids[a+1]], tip), i) for tip, i in tips_by_owner)
                if dist > .031:
                    owner = -1
            groups[owner].extend(ids[a:z])
        for owner, part in groups.items():
            total += emit(slot, kind, owner, p, uv, part)
    ET.ElementTree(root).write(target, encoding="utf-8", xml_declaration=True)
    return total


def export(boreal: Path, folder: Path):
    boreal, folder = Path(boreal), Path(folder)
    folder.mkdir()
    for name in b.IMAGES:
        src = boreal / name
        with src.open("rb") as f:
            if f.read(8) != b"\x89PNG\r\n\x1a\n":
                raise ValueError(f"Bad texture: {src}")
        shutil.copyfile(src, folder / name)
    counts = {}
    for key, filename in b.PLANTS.items():
        encode = _encode if key in _DIGESTS else b.encode
        counts[key] = encode(boreal / (key+".glb"), folder / filename)
    categories = {"large": [b.PLANTS[k] for k in _DIGESTS], "small": [b.PLANTS["TaigaYoung"]]}
    (folder/"plant_categorization.json").write_text(
        json.dumps({"plant_categories": categories}, indent=2)+"\n", encoding="utf-8")
    return counts

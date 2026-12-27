"""Optional Native biome. Keep the original shoots, powder, bark and terminal buds.

Thin whole three-sided needles in-place, independently on every woody shoot.
The source GLBs, stock whorls generator and normal scene cache stay untouched.
"""
import hashlib
import json
import math
from pathlib import Path
import shutil
import tempfile
import xml.etree.ElementTree as ET

import whorls
import wlg_biome as b


def _compact(key, shoots, geometry):
    """Consume the private arrays returned by whorls.sprays, never the input mesh."""
    points, uv, ids = geometry
    little = key == "TaigaYoung"
    v = t = dst_v = dst_t = 0
    for line, _, _, secondary in shoots:
        # A triangular stem has one shared ring per control point.
        nv, nt = 3 * len(line), 18 * (len(line) - 1)
        if v + nv > len(points) or t + nt > len(ids):
            raise ValueError(f"{key}: incomplete shoot")
        stem = ids[t:t+nt]
        if min(stem) != v or max(stem) != v + nv - 1:
            raise ValueError(f"{key}: unexpected stem indices")
        points[dst_v:dst_v+nv] = points[v:v+nv]
        uv[dst_v:dst_v+nv] = uv[v:v+nv]
        ids[dst_t:dst_t+nt] = [i - v + dst_v for i in stem]
        dst_v += nv
        dst_t += nt
        v += nv
        t += nt

        # Detect complete blades by their shared apex instead of copying the
        # generator's density formula. The next stem begins with (v,v+1,v+4).
        first = v
        while t < len(ids) and ids[t:t+3] == [v, v+1, v+3]:
            if ids[t+3:t+9] != [v+1, v+2, v+3, v+2, v, v+3]:
                raise ValueError(f"{key}: unexpected needle indices")
            t += 9
            v += 4
        count = (v-first) // 4
        if count < 5 or v > len(points) or v > len(uv):
            raise ValueError(f"{key}: incomplete needle block")
        keep = count if little else max(5, round(count * (.62 if secondary else .78)))
        for i in range(keep):
            # One blade from the midpoint of each equal-length interval. This
            # keeps the spiral populated all the way to the end of the shoot.
            src = first + 4 * (((2*i+1) * count) // (2*keep))
            a, c, ridge, apex = points[src:src+4]
            radius = .5 * math.dist(a, c)
            if not (radius > 0):
                raise ValueError(f"{key}: zero-width needle")
            center = whorls.add(a, whorls.sub(c, a), .5)
            # Projected blade area is approximately linear in base width.
            # Give only thin sapling blades a small boost; preserve their count.
            gain = min(1.20 if little else 1.58, max(count / keep, .0019 / radius))
            base = [whorls.add(center, whorls.sub(p, center), gain) for p in (a, c, ridge)]
            points[dst_v:dst_v+4] = [*base, apex]
            uv[dst_v:dst_v+4] = uv[src:src+4]
            k = dst_v
            ids[dst_t:dst_t+9] = [k,k+1,k+3, k+1,k+2,k+3, k+2,k,k+3]
            dst_v += 4
            dst_t += 9
    if (v, v, t) != (len(points), len(uv), len(ids)) or not v:
        raise ValueError(f"{key}: unrecognised whorls topology")
    del points[dst_v:], uv[dst_v:], ids[dst_t:]
    return points, uv, ids


def sprays(key, *fans):
    return _compact(key, whorls.shoots(key, *fans), whorls.sprays(key, *fans))


def _encode(source, target):
    key = source.stem
    bark, fans, snow = b.read_mesh(source)
    if [m[0]["name"] for m in (bark, fans, snow)] != ["TaigaBark", "TaigaNeedle", "TaigaSnow"]:
        raise ValueError(f"{key}: unexpected material slots")
    (tips,) = b.read_mesh(source.with_name(key + "Tips.glb"))
    root = ET.Element("SpeedTreeRaw")
    materials, meshes, _, objects = (ET.SubElement(root, tag)
                                    for tag in ("Materials", "Meshes", "Bones", "Objects"))
    for slot, data in enumerate((bark, fans, snow, tips)):
        name = data[0]["name"] if slot < 3 else "TaigaNeedleTips"
        b.material(materials, slot, name, data[0]["pbrMetallicRoughness"])
    stem, wood = b.split_trunk(bark[1], bark[3])
    total = b.layer(meshes, objects, key, 0, "Stem", bark[1], bark[2], stem)
    total += b.layer(meshes, objects, key, 0, "TaigaBark", bark[1], bark[2], wood)
    total += b.layer(meshes, objects, key, 1, "TaigaNeedle", *sprays(key, *fans[1:]))
    powder = whorls.extend(snow[1:], whorls.powder(key, *fans[1:]))
    total += b.layer(meshes, objects, key, 2, "TaigaSnow", *powder)
    total += b.layer(meshes, objects, key, 3, "Tips", *tips[1:])
    ET.ElementTree(root).write(target, encoding="utf-8", xml_declaration=True)
    return total


def export(meshes, output):
    meshes, output = Path(meshes), Path(output)
    output.mkdir()
    for name in b.IMAGES:
        src = meshes / name
        with src.open("rb") as f:
            if f.read(8) != b"\x89PNG\r\n\x1a\n":
                raise ValueError(f"Bad texture: {src}. Check Git LFS.")
        shutil.copyfile(src, output / name)
    counts = {key: _encode(meshes / (key + ".glb"), output / name) for key, name in b.PLANTS.items()}
    categories = {"large": [b.PLANTS["TaigaFir"], b.PLANTS["TaigaPine"]],
                  "small": [b.PLANTS["TaigaYoung"]]}
    (output / "plant_categorization.json").write_text(
        json.dumps({"plant_categories": categories}, indent=2) + "\n", encoding="utf-8")
    return counts


_MAP = ("WLG.nvforest", "Height.exr", "Zones.png", "Canopy.png", "Snow.png", "WLG-Positions.csv")
_STAMP = ".wlg-light.json"


def _file(n, root, name):
    p = n.preview.local_file(n.preview.checked(root), Path(name))
    n.require(p.is_file(), f"Отсутствует файл леса: {p}")
    return p


def _key(n, source):
    # display.validate_scene already verified the full native scene. The bridge
    # binds its inputs, terrain, tree positions and PTLAS budget to this export.
    inputs = [_file(n, source, "WLG-Bridge.json")]
    for path in (Path(whorls.__file__), Path(b.__file__), Path(__file__)):
        inputs.append(_file(n, path.parent, path.name))
    meshes = n.preview.checked(n.nvidia_forest.MESHES)
    generator = Path(whorls.__file__).resolve()
    for path in b.source_paths(meshes):
        if path != generator:
            inputs.append(_file(n, meshes, path.relative_to(meshes)))
    hashes = {p.name: n.sha(p) for p in inputs}
    return hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()


def _inventory(n, root, original):
    # Cache contains mutable NVIDIA data. Reject redirects inside it without
    # hashing the potentially multi-gigabyte GPU bake on every launch.
    cache = n.preview.checked(root / "Cache")
    plants = n.preview.checked(root / "WLG-Plants")
    n.require(cache.is_dir() and plants.is_dir(), f"Неполная папка леса: {root}")
    todo = [cache]
    while todo:
        for item in todo.pop().iterdir():
            if n.preview.checked(item).is_dir():
                todo.append(item)
            else:
                n.require(item.is_file() and item.stat().st_nlink == 1, f"Необычный файл кэша: {item}")
    n.require({p.name for p in plants.iterdir()} == set(b.output_names()),
              f"Изменён состав WLG-Plants: {plants}")
    digests = {}
    for name in (*_MAP, *("WLG-Plants/" + k for k in b.output_names())):
        path = _file(n, root, name)
        n.require(path.stat().st_nlink == 1, f"Общий файл леса: {path}")
        digests[name] = n.sha(path)
        if name in _MAP:
            n.require(digests[name] == original.get(name), f"Изменён файл карты: {path}")
    return digests


def cached(n, scene) -> Path:
    """Create one immutable light biome per verified map and set of Taiga sources."""
    scene = Path(scene)
    source = n.preview.checked(scene.parent)
    base = n.preview.checked(source.parent)
    n.require(scene.name == "WLG.nvforest" and ".." not in scene.parts, "Неизвестный путь сцены.")
    data = n.preview.read_json(_file(n, source, scene.name))
    n.require(isinstance(data, dict) and data.get("biome") == "WLG-Plants" and data.get("cachePath") == "Cache",
              "Неизвестный формат леса.")
    digest = _key(n, source)
    bridge = n.preview.read_json(_file(n, source, "WLG-Bridge.json"))
    n.require(isinstance(bridge, dict) and isinstance(bridge.get("digests"), dict), "Нет описи исходного леса.")
    original = bridge["digests"]
    dest = n.preview.checked(base / ("WLG-Light-" + digest[:20]))
    if not dest.exists():
        print("Подготовка облегчённой хвои. При повторном запуске экспорт не потребуется.")
        with tempfile.TemporaryDirectory(dir=base, prefix=".light-") as tmp:
            stage = Path(tmp) / "stage"
            stage.mkdir()
            (stage / "Cache").mkdir()
            for name in _MAP:
                shutil.copyfile(_file(n, source, name), stage / name)
            counts = export(n.nvidia_forest.MESHES, stage / "WLG-Plants")
            files = _inventory(n, stage, original)
            n.require(_key(n, source) == digest, "Исходники леса изменились во время экспорта.")
            (stage / _STAMP).write_text(json.dumps({"source": digest, "digests": files},
                                                    sort_keys=True, indent=2), encoding="utf-8")
            if not n.preview.checked(dest).exists():
                stage.rename(dest)
                print("Треугольников в трёх исходных моделях:", sum(counts.values()))
                return dest / scene.name
    stamp = _file(n, dest, _STAMP)
    n.require(stamp.stat().st_nlink == 1, f"Общая опись леса: {stamp}")
    manifest = n.preview.read_json(stamp)
    n.require(manifest == {"source": digest, "digests": _inventory(n, dest, original)},
              f"Изменена опись или содержимое облегчённого леса. Переместите в сторону папку {dest}")
    print("Повторное использование проверенного леса:", dest.name)
    return dest / scene.name

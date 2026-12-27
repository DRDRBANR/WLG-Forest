"""Bake winter crowns for the Native biome. The GLBs and UE fallback stay intact."""
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import tempfile
import xml.etree.ElementTree as ET

import whorls
import wlg_biome as b


# Exact LF file digest used by the previous exporter. Only the unchanged
# legacy geometry path can address an existing pre-winter GPU bake.
_LEGACY_SHA = "249ab5c5f2b988b4b05d4e2ee3a20e7f9e116cfb02104aec9543e1a13968840f"


def _compact(key, shoots, geometry, *, legacy=False):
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
        if legacy:
            keep = count if little else max(5, round(count * (.62 if secondary else .78)))
        else:
            keep = max(5, round(count * (.86 if little else .53 if secondary else .66)))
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
            if legacy:
                gain = min(1.20 if little else 1.58, max(count / keep, .0019 / radius))
            else:
                gain = min(1.35 if little else 1.90, max(count / keep, .0022 / radius))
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


def sprays(key, *fans, legacy=False):
    return _compact(key, whorls.shoots(key, *fans), whorls.sprays(key, *fans), legacy=legacy)


def _strips(uv, ids, starts):
    """Split crown.py UV strips. A vertex shared across limbs cannot rotate twice."""
    cuts = [i for i in range(0, len(ids), 6) if starts(*uv[ids[i]])] + [len(ids)]
    groups = [ids[a:z] for a, z in zip(cuts, cuts[1:])]
    if cuts[0] or sum(len(set(group)) for group in groups) != len(set(ids)):
        raise ValueError("Unexpected shared crown strips")
    return groups


def _rotation(key, line, tile):
    """Pitch a whole bough under its load and vary its azimuth about the socket."""
    ox, oy, oz = line[0]
    dx, _, dz = whorls.sub(line[-1], line[0])
    radius = math.hypot(dx, dz)
    ux, uz = dx/radius, dz/radius
    az = math.atan2(dz, dx)
    period = .39 if key == "TaigaYoung" else 1.79 if key == "TaigaPine" else 1.51
    tier = math.sin(oy*(math.tau/period) + .64*math.sin(3.*az))
    # Preserve some clear air below low limbs. The deep, heavily laden tiers
    # alternate with lighter, more upright sprays.
    pitch = (.032 + tile*.047 + .107*tier)*min(1., .62*oy/radius)
    twist = .133*math.sin(3.*az+oy*1.1+.4*tile)
    c, s = math.cos(pitch), math.sin(pitch)
    a, b = math.cos(twist), math.sin(twist)

    def rotate(points, ids):
        for i in set(ids):
            x, y, z = whorls.sub(points[i], line[0])
            r = x*ux + z*uz
            shift = (c-1.)*r + s*y
            x, z = x+ux*shift, z+uz*shift
            points[i] = (ox+a*x-b*z, oy+c*y-s*r, oz+b*x+a*z)
    return rotate


def _winter_crown(key, bark, wood, fans, snow, tips):
    """Pose the skeleton *before* growing needles. Rigid transforms preserve
    every attachment along a segment, including between its control points.
    See Tools/crown.py for the ordering of folded leaders and lateral strips.
    """
    axes = _strips(fans[2], fans[3], lambda u, v: abs(2*u%1-.003) < 1e-4 and abs(2*v%1-.997) < 1e-4)
    leaders, buds = [], []
    # The last three strips form the upright terminal bud, fixed to the stem.
    rotate = None
    for ids in axes[:-3]:
        line, _, tile, folded = next(whorls.axes(fans[1], fans[2], ids))
        if folded and (key == "TaigaYoung" or len(line) == 4):
            rotate = _rotation(key, line, tile)
            leaders.append((line, rotate))
        if rotate is None:
            raise ValueError(f"{key}: missing folded leader")
        buds.append((line[-1], rotate))
        rotate(fans[1], ids)

    # Keep stem, roots and dead stubs unchanged. Each live rib follows its
    # leader in the same order, but may have a different number of segments.
    ribs = _strips(bark[2], wood, lambda u, v: u == v == 0.)
    if not leaders or len(ribs) < len(leaders):
        raise ValueError(f"{key}: missing live ribs")
    for (line, rotate), ids in zip(leaders, ribs[-len(leaders):]):
        if math.dist(bark[1][ids[0]], line[0]) > .10 or math.dist(bark[1][ids[-2]], line[-1]) > .02:
            raise ValueError(f"{key}: leader and wood differ")
        rotate(bark[1], ids)

    # Existing broad drifts are centred on the inner half of distinct leaders.
    probes = [(whorls.sample(line, j/20)[0], rotate)
              for line, rotate in leaders for j in range(3, 16)]
    used = set()
    for ids in _strips(snow[2], snow[3], lambda u, v: u == 0. and v == 1.):
        center = tuple(sum(row)/len(ids) for row in zip(*(snow[1][i] for i in ids)))
        anchor, rotate = min(probes, key=lambda pair: math.dist(center, pair[0]))
        if math.dist(anchor, center) > .16 or rotate in used:
            raise ValueError(f"{key}: misplaced snow")
        used.add(rotate)
        rotate(snow[1], ids)

    # taiga_detail.tips writes a spine ending 5–30 mm beyond each selected bud.
    for ids in _strips(tips[2], tips[3], lambda u, v: v < .05):
        end = tips[1][ids[1]]
        anchor, rotate = min(buds, key=lambda pair: math.dist(end, pair[0]))
        if math.dist(anchor, end) > .031:
            raise ValueError(f"{key}: detached bud")
        rotate(tips[1], ids)


def _snow(key, *fans):
    """Short, rounded drifts supported by shoots. Always leave the tips free."""
    points, uv, ids = [], [], []
    rng = random.Random(3*whorls.SEED[key]).uniform
    little = key == "TaigaYoung"
    pine = key == "TaigaPine"
    chance = (.10, .31, .62, .88) if pine else (.05, .22, .52, .81)
    max_width = .047 if little else .092 if pine else .077
    # Cross sections stay vertical. Their bottom edge wraps the supporting
    # shoot and the top rises above the longer pine needles.
    section = ((1., .14), (.72, .81), (0., 1.14), (-.72, .81),
               (-1., .14), (-.72, -.09), (0., -.17), (.72, -.09))
    n = len(section)
    for line, tile, leader, _ in whorls.shoots(key, *fans):
        length = whorls.arc(line)
        if length < (.084 if little else .14) or leader or rng(0., 1.) > chance[tile]:
            continue
        chord = whorls.sub(line[-1], line[0])
        if abs(chord[1]) > .72*math.hypot(*chord):
            continue
        # The fixed lateral axis prevents adjacent rings rolling into each other
        # around a bend. Reject folded axes instead of inverting faces.
        side = whorls.unit(whorls.cross(chord, whorls.UP))
        if any((b[0]-a[0])*chord[0]+(b[2]-a[2])*chord[2] <= 0.
               for a, b in zip(line, line[1:])):
            continue
        width = min(max_width, length*(.267 if pine else .235))*rng(.71, 1.14)
        start, end = rng(.02, .16), rng(.72, .94)
        profile = (.24, rng(.77, 1.05), rng(.60, .98), rng(.6, 1.), .21)
        bias = rng(-.27, .27)
        previous = None
        for j, size in enumerate(profile):
            t = j/(len(profile)-1)
            p, _ = whorls.sample(line, start+(end-start)*(.045+.91*t))
            r = width*size
            center = whorls.add(p, side, r*(bias+rng(-.12, .12)))
            k = len(points)
            for i, (u, v) in enumerate(section):
                q = whorls.add(center, side, r*u*rng(.89, 1.1))
                points.append(whorls.add(q, whorls.UP, r*v*rng(.86, 1.13)))
                uv.append(((i+.25)/n, .12+.76*t))
                if previous is not None:
                    u1 = (i+1)%n
                    ids.extend((previous+i, k+u1, previous+u1, previous+i, k+i, k+u1))
            # The first end cap inserts an extra vertex between rings.
            previous = k
            if j == 0 or j == len(profile)-1:
                cap = len(points)
                points.append(whorls.sample(line, end if j else start)[0])
                uv.append((.5, .982 if j else .018))
                for i in range(n):
                    a, b = k+i, k+(i+1)%n
                    ids.extend((cap, b, a) if j else (cap, a, b))
    return points, uv, ids


def _encode(source, target, *, legacy=False):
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

    if not legacy:
        _winter_crown(key, bark, wood, fans, snow, tips)
    total += b.layer(meshes, objects, key, 0, "TaigaBark", bark[1], bark[2], wood)
    total += b.layer(meshes, objects, key, 1, "TaigaNeedle", *sprays(key, *fans[1:], legacy=legacy))
    powder = whorls.powder if legacy else _snow
    total += b.layer(meshes, objects, key, 2, "TaigaSnow", *whorls.extend(snow[1:], powder(key, *fans[1:])))
    total += b.layer(meshes, objects, key, 3, "Tips", *tips[1:])
    ET.ElementTree(root).write(target, encoding="utf-8", xml_declaration=True)
    return total


def export(meshes, output, *, legacy=False):
    meshes, output = Path(meshes), Path(output)
    output.mkdir()
    for name in b.IMAGES:
        src = meshes / name
        with src.open("rb") as f:
            if f.read(8) != b"\x89PNG\r\n\x1a\n":
                raise ValueError(f"Bad texture: {src}. Check Git LFS.")
        shutil.copyfile(src, output / name)
    counts = {key: _encode(meshes / (key + ".glb"), output / name, legacy=legacy)
              for key, name in b.PLANTS.items()}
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


def _key(n, source, *, legacy=False):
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
    if legacy:
        hashes[Path(__file__).name] = _LEGACY_SHA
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


def cached(n, scene, *, legacy=False) -> Path:
    """Create one immutable light biome per verified map and set of Taiga sources."""
    scene = Path(scene)
    source = n.preview.checked(scene.parent)
    base = n.preview.checked(source.parent)
    n.require(scene.name == "WLG.nvforest" and ".." not in scene.parts, "Неизвестный путь сцены.")
    data = n.preview.read_json(_file(n, source, scene.name))
    n.require(isinstance(data, dict) and data.get("biome") == "WLG-Plants" and data.get("cachePath") == "Cache",
              "Неизвестный формат леса.")
    digest = _key(n, source, legacy=legacy)
    bridge = n.preview.read_json(_file(n, source, "WLG-Bridge.json"))
    n.require(isinstance(bridge, dict) and isinstance(bridge.get("digests"), dict), "Нет описи исходного леса.")
    original = bridge["digests"]
    dest = n.preview.checked(base / ("WLG-Light-" + digest[:20]))
    if not dest.exists():
        print("Подготовка облегчённой хвои." if legacy else "Подготовка зимних крон со снегом.",
              "При повторном запуске экспорт не потребуется.")
        with tempfile.TemporaryDirectory(dir=base, prefix=".light-") as tmp:
            stage = Path(tmp) / "stage"
            stage.mkdir()
            (stage / "Cache").mkdir()
            for name in _MAP:
                shutil.copyfile(_file(n, source, name), stage / name)
            counts = export(n.nvidia_forest.MESHES, stage / "WLG-Plants", legacy=legacy)
            files = _inventory(n, stage, original)
            n.require(_key(n, source, legacy=legacy) == digest, "Исходники леса изменились во время экспорта.")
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

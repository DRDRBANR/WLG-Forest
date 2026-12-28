"""Install new story packages beside an existing editable Temporal project."""
import json
import math
import os
from pathlib import Path
import re
import shutil
import tempfile

MAP = "/Game/WLG_Dusk/Maps/L_Story"
PACKAGE = "WLG_Dusk/Maps/L_Story.umap"
INDEX = "Gameplay/Winter/StoryAssets.json"
STATE = ".wlg-story-install.json"


def packages(content):
    """The overlay contains no original maps, shared materials or editor scripts."""
    dusk = content / "WLG_Dusk"
    yield content / PACKAGE
    for theme in ("WindSnow", "Frozen", "Night"):
        yield dusk / "Materials" / f"M_{theme}_Story.uasset"
    for folder in (content / "WLG_Story", dusk / "Imports/Land_Story", dusk / "Imports/Snow_Story"):
        for path in folder.rglob("*"):
            if path.suffix in (".uasset", ".ubulk", ".uexp"):
                yield path


def install(n, project):
    sources = n.preview.local_file(n.ROOT, Path("Unreal/Content"))
    target = n.preview.checked(project / "Content")
    state = n.preview.checked(project / STATE)
    incoming = n.preview.read_json(n.preview.local_file(n.ROOT, Path(INDEX)))
    old = n.preview.read_json(state) if state.exists() else {}
    names = {path.relative_to(sources).as_posix() for path in packages(sources)}
    n.require(PACKAGE in incoming and names == set(incoming), "Неполная карта Story. Проверьте git pull и git lfs pull.")
    pending = []
    for name in sorted(names, key=lambda x: (x == PACKAGE, x)):
        src = n.preview.local_file(sources, Path(name))
        dst = n.preview.local_file(target, Path(name))
        if dst.is_file() and old.get(name) == incoming[name]:
            continue  # Local editor edits own this revision.
        n.require(src.is_file() and n.sha(src) == incoming[name],
                  f"Не загружен пакет Story, проверьте git lfs pull: {name}")
        if dst.exists():
            n.require(dst.is_file(), f"Ожидался файл карты: {dst}")
            digest = n.sha(dst)
            if digest == incoming[name]:
                continue
            n.require(digest == old.get(name), f"Есть локальная правка Story, сохраните копию: {dst}")
        pending.append((src, dst))
    # Do all consistency checks first. Each file publishes atomically, map last.
    # An interruption can be resumed because identical packages are accepted.
    for src, dst in pending:
        dst.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target, prefix=".wlg-") as tmp:
            ready = Path(tmp) / "asset"
            shutil.copyfile(src, ready)
            ready.replace(dst)
    if old != incoming:
        n.engine_patch.write(state, json.dumps(incoming, sort_keys=True).encode())
    print(f"L_Story: пакетов {len(incoming)}, обновлено {len(pending)}.")


def swarm_route(layout):
    """Export the two authored road segments only as far as the blizzard."""
    points = []
    end = layout["waypoints"]["blizzard"]
    for i, path in enumerate(layout["paths"]):
        if i > end["path"]:
            break
        count = end["index"] + 1 if i == end["path"] else len(path)
        if not 0 < count <= len(path):
            raise ValueError("Invalid Story road endpoint")
        for point in path[:count]:
            if len(point) != 3 or not all(math.isfinite(x) for x in point):
                raise ValueError("Invalid Story road sample")
            if not points or point != points[-1]:
                points.append(point)
    if len(points) < 2 or points[0] != layout["waypoints"]["portal"]["p"] or points[-1] != end["p"]:
        raise ValueError("Story road does not connect portal and blizzard")
    return "".join("X=%.3f Y=%.3f Z=%.3f\n" % tuple(x * 100 for x in p)
                   for p in points).encode("ascii")


def install_swarm_route(n, project):
    layout = n.preview.read_json(n.ROOT / "Data/Boreal/Layout_Story.json")
    data = swarm_route(layout)
    # Match the lamp positions in build_landscape.py. The engine sorts them
    # by spline distance and rejects markers on other paths.
    for obj in layout["objects"]:
        if obj["mesh"] != "Marker":
            continue
        x, y, z = obj["p"]
        if not all(math.isfinite(v) for v in (x, y, z)):
            raise ValueError("Invalid Story lantern")
        data += ("Lamp X=%.3f Y=%.3f Z=%.3f\n" % (x*100,y*100,z*100+216)).encode("ascii")
    path = n.preview.local_file(project, Path("Saved/WLG/SwarmRoute.txt"))
    if not path.exists() or path.read_bytes() != data:
        path.parent.mkdir(parents=True, exist_ok=True)
        n.engine_patch.write(path, data)
    return layout


def activate(n, project, original, *, raster=False):
    install(n, project)
    layout = install_swarm_route(n, project)
    if raster:
        return MAP, original, None
    scenes = n.preview.checked(project / "Scenes")
    baseline = n.preview.read_json(n.preview.checked(original.with_name("WLG-Bridge.json")))
    prev = os.environ.get("WLG_MAP")
    try:
        os.environ["WLG_MAP"] = "Story"
        # Separate fingerprint, tree positions, terrain datum and RTX bake cache.
        for p in scenes.glob("Story-*"):
            n.preview.checked(p)
            for child in ("Cache", "WLG-Plants", "WLG-Bridge.json"):
                n.preview.checked(p / child)
        selected = n.scene_patch.export(scenes, baseline["budget"])
    finally:
        if prev is None:
            os.environ.pop("WLG_MAP", None)
        else:
            os.environ["WLG_MAP"] = prev
    n.require(selected.parent.parent == scenes and selected.name == "WLG.nvforest"
              and re.fullmatch("Story-[0-9a-f]{20}", selected.parent.name), "Некорректный путь леса Story.")
    meta = n.preview.read_json(n.preview.checked(selected.with_name("WLG-Bridge.json")))
    count = sum(o["mesh"].startswith(("Fir", "Pine")) or o["mesh"] == "YoungFir" for o in layout["objects"])
    n.require(meta["level"] == layout["level"] == "Story" and meta["trees"] == count > 0
              and math.isfinite(meta["y0"]) and meta["budget"] == baseline["budget"],
              "Деревья и рельеф Story не совпадают.")
    print(f"Лес NVIDIA для Story: {count} деревьев, PTLAS {meta['budget']}%.")
    return MAP, selected, meta

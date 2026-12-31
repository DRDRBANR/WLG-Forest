"""Import the five mill parts and the lamp post into an isolated LoftQA copy."""
from pathlib import Path
import json
import runpy
import shutil
import struct

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FOREST = Path("WLG_Story/Forest")
DUSK = Path("WLG_Dusk")
MARKER = DUSK / "Imports/Tw_Marker/Tw_Marker"
POST = MARKER / "StaticMeshes/Tw_Marker.uasset"
YARD = ("StoryMillHall", "StoryMillGrille", "StoryMillLock", "StoryMillLogs", "StoryPiles")
SLOTS = ("Cedar", "Iron", "TwSnow", "CedarFurrow", "Brass", "Velvet", "TwSilver", "TwFir", "Holly", "Lamp")
MATERIALS = ("Window", "TaigaBark", "TaigaNeedle", "TaigaSnow", "TaigaTips")
TEXTURES = ("TaigaTrunk", "TaigaTrunk_N", "NeedleAtlas", "TaigaBud", "T_Sastrugi_N")
SCRATCH = "/Game/WLG_YardScratch"


def seeds():
    # Keep package names intact. M_Granite stops meshes() creating an
    # unrelated forest-wide surface. The original L_Story map is never loaded.
    yield FOREST / "M_Granite.uasset"
    for key in MATERIALS:
        yield DUSK / "Materials" / f"M_{key}.uasset"
    for key in TEXTURES:
        yield DUSK / "Imports" / key / f"{key}.uasset"
    for key in SLOTS:
        yield MARKER / "Materials" / f"{key}.uasset"
    yield POST


def sources():
    yield Path(__file__).resolve()
    yield HERE / "build_landscape.py"
    yield HERE / "story_surfaces.py"
    yield ROOT / "Data/Dusk/Tw_Marker.glb"
    for key in YARD:
        yield ROOT / "Data/Boreal" / f"{key}.glb"
    for rel in seeds():
        yield ROOT / "Unreal/Content" / rel


def _stage(stage):
    project = stage.resolve()
    if (project.parent != ROOT / "Local" or not project.name.startswith("WLG-Loft-")
            or not (project / "LoftQA.uproject").is_file()
            or (project / "Content").resolve() != project / "Content"):
        raise RuntimeError("Only a new isolated WLG-Loft-*/LoftQA.uproject may be used")
    return project / "Content"


def seed(stage):
    content = _stage(stage)
    for rel in seeds():
        source, target = ROOT / "Unreal/Content" / rel, content / rel
        if target.resolve() != target or target.exists():
            raise FileExistsError(target)
        with source.open("rb") as reader:
            if reader.read(4) != b"\xc1\x83\x2a\x9e":
                raise ValueError(f"Missing Unreal package or Git LFS checkout: {source}")
            reader.seek(0)
            target.parent.mkdir(exist_ok=True, parents=True)
            with target.open("xb") as writer:
                shutil.copyfileobj(reader, writer)


def imported(stage):
    """Only these six meshes and the mill-local materials are installed."""
    content = _stage(stage)
    for key in YARD:
        folder = FOREST / key
        path = folder / key / "StaticMeshes" / f"{key}.uasset"
        if not (content / path).is_file():
            raise FileNotFoundError(path)
        for obj in sorted((content / folder).rglob("*.uasset")):
            yield obj.relative_to(content)
    yield POST


def _package(rel):
    return "/Game/" + rel.with_suffix("").as_posix()


def _inspect(source):
    with source.open("rb") as f:
        magic, version, length, size, kind = struct.unpack("<4s4I", f.read(20))
        if (magic, version, length, kind) != (b"glTF", 2, source.stat().st_size, 0x4E4F534A):
            raise ValueError(f"Expected GLB with embedded geometry: {source}")
        doc = json.loads(f.read(size))
    mesh, = doc["meshes"]
    if doc.get("images") or len(doc["nodes"]) != 1 or doc["nodes"][0].get("mesh") != 0:
        raise ValueError(f"Expected a single flattened prop: {source}")
    count = sum(doc["accessors"][p["indices"]]["count"] for p in mesh["primitives"]) // 3
    return count, {mat["name"] for mat in doc["materials"]}


def _slots(mesh):
    result = {}
    for i, slot in enumerate(mesh.static_materials):
        name = str(slot.material_slot_name)
        material = mesh.get_material(i)
        if name in result or not material:
            raise RuntimeError(f"Bad slot {name} on {mesh.get_name()}")
        result[name] = material
    return result


def _check(mesh, rel, source, nanite=False):
    expected, slots = _inspect(source)
    if mesh.get_path_name() != _package(rel) + "." + rel.stem or set(_slots(mesh)) != slots:
        raise RuntimeError(f"Unexpected staged mesh path or material slots: {rel}")
    # Nanite can expose the fallback triangle count. Check its fresh input
    # with Nanite off and its saved output with the original setting intact.
    actual = mesh.get_num_triangles(0)
    if actual <= 0 or (not nanite and not .95 * expected <= actual <= expected):
        raise RuntimeError(f"Unexpected triangle count {actual}/{expected} on {rel}")
    return actual


def _post(ue, editor):
    lib = ue.EditorAssetLibrary
    dest = lib.load_asset(_package(POST))
    if not isinstance(dest, ue.StaticMesh):
        raise RuntimeError("Missing staging copy of Tw_Marker")
    slots = _slots(dest)
    if set(slots) != set(SLOTS):
        raise RuntimeError("Check existing marker slots before changing the lamp post")
    def state():
        return ([(key, mat.get_path_name()) for key, mat in _slots(dest).items()],
                editor.get_nanite_settings(dest).get_editor_property("enabled"),
                editor.get_simple_collision_count(dest), editor.get_convex_collision_count(dest),
                dest.get_editor_property("body_setup").get_editor_property("collision_trace_flag"))
    before = state()
    source = ROOT / "Data/Dusk/Tw_Marker.glb"
    task = ue.AssetImportTask()
    for field, value in dict(filename=str(source), destination_path=SCRATCH,
                             automated=True, replace_existing=False, save=True).items():
        task.set_editor_property(field, value)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    fresh = lib.load_asset(SCRATCH + "/Tw_Marker/StaticMeshes/Tw_Marker")
    if not isinstance(fresh, ue.StaticMesh):
        raise RuntimeError("Missing freshly imported marker")
    settings = editor.get_nanite_settings(fresh)
    if settings.get_editor_property("enabled"):
        settings.set_editor_property("enabled", False)
        editor.set_nanite_settings(fresh, settings, True)
    _check(fresh, Path("WLG_YardScratch/Tw_Marker/StaticMeshes/Tw_Marker.uasset"), source)
    # Reuse the exact original material interfaces by slot name before
    # copying geometry. Preserve slot order and thus all map/ISM overrides,
    # including M_Lantern on Lamp. BodySetup and Nanite belong to dest.
    for i, slot in enumerate(fresh.static_materials):
        fresh.set_material(i, slots[str(slot.material_slot_name)])
    if editor.set_lod_from_static_mesh(dest, 0, fresh, 0, True) != 0:
        raise RuntimeError("Could not transfer Tw_Marker LOD0")
    triangles = _check(dest, POST, source, nanite=before[1])
    if before != state() or not lib.save_loaded_asset(dest, False) or before != state():
        raise RuntimeError("Tw_Marker slots, Nanite or simple collision changed during staging")
    ue.log(f"WLG_YARD marker triangles={triangles} slots={len(slots)} nanite={before[1]} collision={before[2:4]}")


def build():
    import unreal as ue
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    _stage(project)
    lib = ue.EditorAssetLibrary
    editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    if not editor:
        raise RuntimeError("The StaticMeshEditor subsystem is required")
    for folder in [SCRATCH] + ["/Game/WLG_Story/Forest/" + key for key in YARD]:
        if lib.does_directory_exist(folder) and lib.list_assets(folder, True, False):
            raise RuntimeError("Only a clean staging project may be used: " + folder)
    for rel in seeds():
        if not lib.does_asset_exist(_package(rel)):
            raise RuntimeError("Missing staged package: " + str(rel))
    landscape = runpy.run_path(str(HERE / "build_landscape.py"), run_name="yard_landscape")
    data = ROOT / "Data/Boreal"
    meshes = landscape["meshes"](data, {"counts": {"Mill": 1, "StoryPiles": 1}})
    if set(meshes) != set(YARD):
        raise RuntimeError("Unexpected mill assets")
    for key, mesh in meshes.items():
        path = FOREST / key / key / "StaticMeshes" / f"{key}.uasset"
        _check(mesh, path, data / f"{key}.glb")
        if editor.get_nanite_settings(mesh).get_editor_property("enabled"):
            raise RuntimeError("Expected full mill geometry on DX11: " + key)
        if editor.get_simple_collision_count(mesh) or editor.get_convex_collision_count(mesh):
            raise RuntimeError("Unexpected hull across the yard: " + key)
    _post(ue, editor)
    ue.log("WLG_YARD ready")

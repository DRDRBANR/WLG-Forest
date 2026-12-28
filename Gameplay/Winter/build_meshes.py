"""Flatten the BlueHour rest poses and import one static mesh per story prop.

The original GLBs (including the independent Skeletal versions) stay untouched.
The packing step works in plain Python. Only the import step requires UE.
"""
import csv
import json
from pathlib import Path
import struct


SOURCE = Path(__file__).resolve().parents[2] / "Blender" / "BlueHour"
DEST = "/Game/WLG_Story/Props"
XYZ = struct.Struct("<3f")

# These materials also cover instanced basic shapes created only during Play.
# The importer sees ordinary static meshes and cannot infer that usage.
INSTANCE_MATERIALS = {
    "Hearth": ("M_Ash", "M_HmWalnut", "M_Graphite", "M_Grip", "M_Brass", "M_Ivory",
               "M_HmBalsam", "M_HmTile", "M_HmBrick", "M_HmCinder", "M_HmHot", "M_Amber"),
    "Desk": ("M_HmGame", "M_Nickel"),
    "Jar": ("M_Jar_SodaLime",),
    "MittenR": ("M_WinterKnit", "M_Linen"),
    "Cat": ("M_Fa_Ink",),
    "Shirt": ("M_Brass",),
}


def check_instance_materials(*, bake=False):
    """Validate the saved usage flags, optionally setting them in the staging project."""
    import unreal as ue

    if bake:
        import runpy
        runpy.run_path(str(Path(__file__).with_name("build_story.py")))["staging"]()
    lib = ue.EditorAssetLibrary
    editor = ue.MaterialEditingLibrary
    usage = ue.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES
    for prop, names in INSTANCE_MATERIALS.items():
        for name in names:
            path = f"{DEST}/{prop}/SM_WLG_{prop}/Materials/{name}"
            mat = lib.load_asset(path)
            if not isinstance(mat, ue.MaterialInstanceConstant):
                raise RuntimeError(f"Expected Interchange material instance: {path}")
            if bake and not editor.has_material_usage(mat, usage):
                # Never change the shared glTF parent or unrelated props.
                editor.set_material_usage_override(mat, usage, True, True)
                if not lib.save_loaded_asset(mat, False):
                    raise RuntimeError(f"Failed to save instanced material: {path}")
            if not editor.has_material_usage(mat, usage):
                raise RuntimeError(f"Missing instanced static mesh usage: {path}")


def catalogue():
    with (SOURCE / "Models.tsv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    keys = [Path(row["GLB"]).stem for row in rows]
    if not keys or len(set(k.casefold() for k in keys)) != len(keys):
        raise ValueError("Empty or ambiguous prop catalogue")
    return dict(zip(keys, rows))


def _read(path):
    raw = path.read_bytes()
    if raw[:4] != b"glTF":
        raise ValueError(f"{path}: expected GLB data. Fetch Blender/BlueHour with Git LFS.")
    version, length, size, kind = struct.unpack_from("<3I4s", raw, 4)
    if version != 2 or length != len(raw) or kind != b"JSON":
        raise ValueError(f"{path}: malformed GLB header")
    doc = json.loads(raw[20:20+size])
    length, kind = struct.unpack_from("<I4s", raw, 20+size)
    if kind != b"BIN\0" or length != len(raw)-28-size or len(doc["buffers"]) != 1:
        raise ValueError(f"{path}: expected one embedded binary chunk")
    return doc, bytearray(raw[28+size:])


def _write(path, doc, binary):
    meta = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode()
    meta += b" " * (-len(meta) % 4)
    with path.open("wb") as stream:
        stream.write(struct.pack("<4s3I4s", b"glTF", 2, 28+len(meta)+len(binary), len(meta), b"JSON"))
        stream.write(meta)
        stream.write(struct.pack("<I4s", len(binary), b"BIN\0"))
        stream.write(binary)


def _translate(accessor, views, binary, offset):
    # BlueHour writes one contiguous VEC3 stream per primitive. Normals, both
    # sets of UVs and tangent handedness are unchanged by a translation.
    view = views[accessor["bufferView"]]
    size = XYZ.size * accessor["count"]
    if (accessor["componentType"] != 5126 or accessor["type"] != "VEC3" or
            accessor.get("byteOffset", 0) or "sparse" in accessor or
            view.get("byteStride", XYZ.size) != XYZ.size or view["byteLength"] != size):
        raise ValueError("Unexpected BlueHour position format")
    start = view.get("byteOffset", 0)
    dx, dy, dz = offset
    for pos in range(start, start + size, XYZ.size):
        x, y, z = XYZ.unpack_from(binary, pos)
        XYZ.pack_into(binary, pos, x+dx, y+dy, z+dz)
    axes = tuple(zip(*XYZ.iter_unpack(memoryview(binary)[start:start+size])))
    accessor["min"] = [min(values) for values in axes]
    accessor["max"] = [max(values) for values in axes]


def flatten(source, output, *, portal_part=None, sled_part=None):
    """Bake the authored hierarchy, keeping material slots, images and pivot."""
    doc, binary = _read(source)
    if "skins" in doc or "scenes" not in doc:
        raise ValueError(f"Expected an assembly from Models.tsv: {source}")
    nodes, accessors, views = doc["nodes"], doc["accessors"], doc["bufferViews"]
    primitives = []
    seen, positions = set(), set()
    if portal_part:
        # UE uses XYZ = glTF XZY. The leaf attaches to the frame at this
        # hinge in the original closed pose, in centimetres (5.9, 49.6, 2.8).
        hinges = [n for n in nodes if n["name"] == "Door"]
        if (portal_part not in ("PortalLeaf", "PortalFrame") or len(hinges) != 1 or
                hinges[0].get("translation") != [.059, .028, .496]):
            raise ValueError(f"{source}: check the portal hinge before importing")

    if sled_part:
        pivots = {"FT95": [.588, .439, .242], "WindKey": [0., .06, .045]}
        for key, pos in pivots.items():
            joint, = [node for node in nodes if node["name"] == key]
            if any(abs(a-b) > 1e-6 for a,b in zip(joint["translation"],pos)):
                raise ValueError(f"{source}: changed sled pivot {key}")

    def visit(index, parent, leaf=False):
        node = nodes[index]
        # Reject changes to the exporter contract rather than partially baking
        # a rig or double-translating a shared mesh.
        if index in seen or set(node) - {"name", "mesh", "children", "translation"}:
            raise ValueError(f"{source}: unsupported rest transform on {node['name']}")
        seen.add(index)
        here = tuple(a+b for a, b in zip(parent, node.get("translation", (0, 0, 0))))
        if portal_part and node["name"] == "Door":
            # Keep Handle and all other descendants relative to Door.
            here, leaf = (0, 0, 0), True
        use = not portal_part or leaf == (portal_part == "PortalLeaf")
        if sled_part:
            part = {"FT95": "FT95_Hare", "WindKey": "FT95_Key"}.get(node["name"], "FT95_Frame")
            use = part == sled_part
            if part != "FT95_Frame":
                here = (0, 0, 0)
        if "mesh" in node and use:
            for primitive in doc["meshes"][node["mesh"]]["primitives"]:
                pos = primitive["attributes"]["POSITION"]
                if pos in positions or primitive.get("mode", 4) != 4 or "targets" in primitive:
                    raise ValueError(f"{source}: expected independent triangle lists")
                positions.add(pos)
                _translate(accessors[pos], views, binary, here)
                primitives.append(primitive)
        for child in node.get("children", ()):
            visit(child, here, leaf)

    for root in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        visit(root, (0, 0, 0))
    if len(seen) != len(nodes) or not primitives:
        raise ValueError(f"Incomplete assembly in {source}")
    if portal_part or sled_part:
        used = sorted({p["material"] for p in primitives})
        doc["materials"] = [doc["materials"][i] for i in used]
        for p in primitives:
            p["material"] = used.index(p["material"])
        # The ash texture belongs to the frame only.
        if not any("baseColorTexture" in m["pbrMetallicRoughness"] for m in doc["materials"]):
            for key in ("textures", "images", "samplers"):
                doc.pop(key, None)
    # Interchange groups the primitives by material index and converts
    # glTF metres to UE centimetres (X, Z, Y). Keep the original root at 0.
    doc.update(scene=0, scenes=[dict(nodes=[0])], nodes=[dict(name=output.stem, mesh=0)],
               meshes=[dict(name=output.stem, primitives=primitives)])
    doc.pop("animations", None)
    if sled_part:
        # Keep each piece independent. Discard unused vertex streams and images.
        selected, blocks, packed = [], [], bytearray()
        def copy_view(item):
            view = views[item["bufferView"]].copy()
            offset = view.get("byteOffset", 0)
            item["bufferView"] = len(blocks)
            view["byteOffset"] = len(packed)
            packed.extend(binary[offset:offset+view["byteLength"]])
            packed.extend(bytes(-len(packed) % 4))
            blocks.append(view)
        for image in doc.get("images", []):
            copy_view(image)
        for primitive in primitives:
            for table, key in [(primitive, "indices"), *((primitive["attributes"], k) for k in primitive["attributes"])]:
                acc = accessors[table[key]].copy()
                table[key] = len(selected)
                copy_view(acc)
                selected.append(acc)
        positions = [p["attributes"]["POSITION"] for p in primitives]
        doc["accessors"] = accessors = selected
        doc["bufferViews"] = views = blocks
        binary = packed
    # Animation curves follow all mesh and image data in the BlueHour export.
    end = max(max(p["indices"], *p["attributes"].values()) for p in primitives) + 1
    del accessors[end:]
    last = max(entry["bufferView"] for entry in accessors + doc.get("images", []))
    del views[last+1:]
    length = max(view.get("byteOffset", 0)+view["byteLength"] for view in views)
    del binary[(length+3) & ~3:]
    doc["buffers"][0]["byteLength"] = len(binary)
    _write(output, doc, binary)
    lo = [100 * min(accessors[p]["min"][axis] for p in positions) for axis in (0, 2, 1)]
    hi = [100 * max(accessors[p]["max"][axis] for p in positions) for axis in (0, 2, 1)]
    triangles = sum(accessors[p["indices"]]["count"] for p in primitives) // 3
    return lo, hi, triangles, len(doc["materials"])


def prepare(directory):
    """Validate all inputs before adding the first Unreal asset."""
    directory.mkdir(exist_ok=True, parents=True)
    result = {}
    for key, row in catalogue().items():
        path = directory / f"SM_WLG_{key}.glb"
        lo, hi, triangles, slots = flatten(SOURCE / row["GLB"], path)
        dimensions = [float(v) for v in row["Размер X × Y × Z, см"].split("×")]
        if (triangles != int(row["Треугольники"]) or slots != int(row["Материалы"]) or
                any(abs(b-a-size) > .01 for a, b, size in zip(lo, hi, dimensions))):
            raise ValueError(f"{key}: static pose disagrees with Blender/BlueHour/Models.tsv")
        result[key] = path, lo, hi, triangles, slots
    return result


def prepare_sled(directory):
    """Preserve the parked prop and export three rigid parts for the travelling sled."""
    directory.mkdir(exist_ok=True, parents=True)
    row = catalogue()["FT95_Edit"]
    result = {}
    for key in ("FT95_Frame", "FT95_Hare", "FT95_Key"):
        path = directory / f"SM_WLG_{key}.glb"
        result[key] = (path, *flatten(SOURCE / row["GLB"], path, sled_part=key))
    if sum(job[3] for job in result.values()) != int(row["Треугольники"]):
        raise ValueError("Incomplete FT95 split")
    return result


def prepare_portal(directory):
    """Split only the working portal. Retain the intact original for existing maps."""
    directory.mkdir(exist_ok=True, parents=True)
    row = catalogue()["Portal"]
    result = {}
    for key in ("PortalFrame", "PortalLeaf"):
        path = directory / f"SM_WLG_{key}.glb"
        result[key] = (path, *flatten(SOURCE / row["GLB"], path, portal_part=key))
    if sum(job[3] for job in result.values()) != int(row["Треугольники"]):
        raise ValueError("The portal pieces must cover the entire closed door")
    return result


def build():
    import unreal as ue

    lib = ue.EditorAssetLibrary
    if lib.does_directory_exist(DEST) and lib.list_assets(DEST, True, False):
        raise RuntimeError(f"Story props already exist in staging: {DEST}")
    root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir()))
    meshes = _import(prepare(root / "WLG_Story" / "Props"))
    check_instance_materials(bake=True)
    meshes.update(build_portal())
    meshes.update(build_sled())
    return meshes


def build_sled():
    """Split the moving sled and retain the original FT95_Edit material paths."""
    import unreal as ue

    lib = ue.EditorAssetLibrary
    root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir()))
    jobs = prepare_sled(root / "WLG_Story" / "Props")
    palette = {}
    names = {}
    for key, (source, *_) in jobs.items():
        folder = DEST + "/" + key
        if lib.does_directory_exist(folder) and lib.list_assets(folder, True, False):
            raise RuntimeError(f"Sled part already exists in staging: {folder}")
        doc, _ = _read(source)
        names[key] = sorted(m["name"] for m in doc["materials"])
        for name in names[key]:
            if name not in palette:
                path = f"{DEST}/FT95_Edit/SM_WLG_FT95_Edit/Materials/{name}"
                palette[name] = lib.load_asset(path)
                if not palette[name]:
                    raise RuntimeError(f"Missing original sled material: {path}")
    meshes = _import(jobs)
    for key, mesh in meshes.items():
        slots = [mesh.get_material(i).get_name() for i in range(len(mesh.static_materials))]
        if sorted(slots) != names[key]:
            raise RuntimeError(f"Unexpected sled slots for {key}: {slots}")
        for i, name in enumerate(slots):
            mesh.set_material(i, palette[name])
        if not lib.save_loaded_asset(mesh, False):
            raise RuntimeError(f"Failed to save {key}")
        for i, name in enumerate(slots):
            if mesh.get_material(i).get_path_name() != palette[name].get_path_name():
                raise RuntimeError(f"Failed to link {key} to {name}")
    return meshes


def build_portal():
    """Import just the two additional meshes into a staging copy."""
    import unreal as ue

    lib = ue.EditorAssetLibrary
    root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir()))
    jobs = prepare_portal(root / "WLG_Story" / "Props")
    for key in jobs:
        folder = DEST + "/" + key
        if lib.does_directory_exist(folder) and lib.list_assets(folder, True, False):
            raise RuntimeError(f"Portal part already exists in staging: {folder}")
    return _import(jobs)


def _import(jobs):
    import unreal as ue

    lib = ue.EditorAssetLibrary
    tools = ue.AssetToolsHelpers.get_asset_tools()
    editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    meshes = {}
    for key, (path, lo, hi, triangles, slots) in jobs.items():
        # Per-prop folders isolate materials with the same name but different
        # parameters. Interchange handles the original embedded PBR textures.
        folder = DEST + "/" + key
        task = ue.AssetImportTask()
        for field, value in dict(filename=str(path), destination_path=folder,
                                 automated=True, replace_existing=False, save=True).items():
            task.set_editor_property(field, value)
        tools.import_asset_tasks([task])
        assets = [lib.load_asset(name) for name in lib.list_assets(folder, True, False)]
        found = [a for a in assets if isinstance(a, ue.StaticMesh)]
        if len(found) != 1:
            raise RuntimeError(f"Expected one static mesh in {folder}, got {len(found)}")
        mesh = found[0]
        # UE 5.9 enables Nanite on import; get_num_triangles(0) then reports
        # its reduced fallback. Keep the same full rest pose on DX11 and DX12,
        # including tiny props with translucent and emissive sections.
        nanite = editor.get_nanite_settings(mesh)
        if nanite.get_editor_property("enabled"):
            nanite.set_editor_property("enabled", False)
            editor.set_nanite_settings(mesh, nanite, True)
            if not lib.save_loaded_asset(mesh, False):
                raise RuntimeError(f"Failed to save full geometry for {key}")
        bounds = mesh.get_bounds()
        for axis, lower, upper in zip("xyz", lo, hi):
            center = getattr(bounds.origin, axis)
            half = getattr(bounds.box_extent, axis)
            if max(abs(center-half-lower), abs(center+half-upper)) > .1:
                raise RuntimeError(f"{key}: incorrect pivot or size on {axis}")
        if len(mesh.static_materials) != slots or any(not mesh.get_material(i) for i in range(slots)):
            raise RuntimeError(f"{key}: missing materials after import")
        # Static mesh builds can cull degenerate triangles on very small props.
        actual = mesh.get_num_triangles(0)
        if actual < .95 * triangles or actual > triangles:
            raise RuntimeError(f"{key}: unexpected LOD0 size ({actual} of {triangles} triangles)")
        meshes[key] = mesh
        ue.log(f"WLG Story {key}: {actual}/{triangles} triangles, {slots} materials")
    return meshes

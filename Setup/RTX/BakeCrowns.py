"""Bake the four WLG cluster meshes inside a disposable UE 5.9 preview.

Put the new GLBs in ClusterMeshes/ and their light versions in ClusterMeshes/Proxy/.
Only transfer the named
destination packages with ue_clas.pack. The temporary imports stay local.
"""
import json
from pathlib import Path
import struct
import uuid

import unreal as ue


CROWNS = ("TaigaFir", "TaigaPine", "TaigaYoung", "TaigaFestive")
COMMON = ("TaigaBark", "TaigaNeedle", "TaigaSnow")
ORNAMENTS = ("Lamp", "Cranberry", "Gilt", "PineNeedles")
BASE = "/Game/WLG_Dusk/"
API = ue.MaterialEditingLibrary
LIB = ue.EditorAssetLibrary
NANITE = ue.MaterialUsage.MATUSAGE_NANITE


def require(ok, why):
    if not ok:
        raise RuntimeError("WLG Nanite: " + why)


def load(path, cls):
    obj = LIB.load_asset(path)
    require(isinstance(obj, cls), "Missing or unexpected asset " + path)
    return obj


def save(obj):
    require(LIB.save_loaded_asset(obj, False), "Cannot save " + obj.get_path_name())


def geometric_needles(mat):
    """The openings between shoots are now geometric. Use the tip texture's UVs."""
    bud = load(BASE + "Imports/TaigaBud/TaigaBud", ue.Texture2D)
    require(bud.get_editor_property("srgb"), "Expected the TaigaBud colour texture")
    API.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("dithered_lod_transition", False)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)

    def node(cls, x, y, **props):
        expr = API.create_material_expression(mat, cls, x, y)
        require(expr, "Cannot create " + cls.__name__)
        for name, value in props.items():
            expr.set_editor_property(name, value)
        return expr

    def connect(expr, pin, port):
        require(API.connect_material_property(expr, pin, port), "Cannot connect " + str(port))

    mp = ue.MaterialProperty
    base = node(ue.MaterialExpressionTextureSample, -780, -240, texture=bud)
    tint = node(ue.MaterialExpressionMultiply, -330, 205, const_b=.22)
    require(API.connect_material_expressions(base, "RGB", tint, "A"), "Cannot set needle tint")
    connect(base, "RGB", mp.MP_BASE_COLOR)
    connect(tint, "", mp.MP_SUBSURFACE_COLOR)
    connect(node(ue.MaterialExpressionConstant, -320, 0, r=.84), "", mp.MP_ROUGHNESS)
    connect(node(ue.MaterialExpressionConstant, -320, -95, r=.13), "", mp.MP_SPECULAR)
    API.set_base_material_usage(mat, ue.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
    API.recompile_material(mat)
    require(mat.get_editor_property("blend_mode") == ue.BlendMode.BLEND_OPAQUE
            and mat.get_editor_property("two_sided"), "Needle material failed")


def prepare_materials():
    # Keep the original material paths, including the component overrides on
    # the porch tree, lamps and house. Other maps use the same assignments.
    names = (*COMMON, "TaigaTips", "Window", "Lantern", "Bulb")
    paths = [BASE + "Materials/M_" + name for name in names]
    paths.append("/Game/WLG_Prototype/Common/M_WarmGlass")
    for path in paths:
        mat = load(path, ue.Material)
        if path.endswith("/M_TaigaNeedle"):
            geometric_needles(mat)
        API.set_base_material_usage(mat, NANITE, True)
        require(API.has_material_usage(mat, NANITE), "Cannot enable Nanite on " + path)
        save(mat)

    # These are WLG's own instances. Never edit the shared Interchange parent.
    changed = []
    for name in ORNAMENTS:
        path = BASE + "Imports/TaigaFestive/TaigaFestive/Materials/" + name
        mat = load(path, ue.MaterialInstanceConstant)
        if not API.has_material_usage(mat, NANITE):
            API.set_material_usage_override(mat, NANITE, True, True)
        require(API.has_material_usage(mat, NANITE), "Cannot enable Nanite on " + path)
        if API.has_material_usage_override(mat, NANITE):
            save(mat)
            changed.append(name)
    return changed


def incoming(path, slots):
    """Catch missing LFS data, wrong species and material reordering before importing."""
    with path.open("rb") as f:
        ident, version, size, length, kind = struct.unpack("<4sIII4s", f.read(20))
        require((ident, version, size, kind) == (b"glTF", 2, path.stat().st_size, b"JSON")
                and length < size, "Invalid GLB " + path.name)
        doc = json.loads(f.read(length))
    require(len(doc["meshes"]) == 1 and doc["meshes"][0]["name"] == path.stem
            and doc["asset"].get("generator") == "WLG Taiga Geometry",
            "Run cluster_mesh.py to generate " + path.name)
    parts = doc["meshes"][0]["primitives"]
    require(tuple(doc["materials"][p["material"]]["name"] for p in parts) == slots,
            "Incorrect material slots on " + path.name)
    counts = [doc["accessors"][p["indices"]]["count"] for p in parts]
    require(all(x > 0 and x % 3 == 0 for x in counts), "Invalid indices on " + path.name)
    return sum(counts) // 3


def import_source(path, folder):
    task = ue.AssetImportTask()
    for name, value in dict(filename=str(path), destination_path=folder, automated=True,
                            replace_existing=False, save=True).items():
        task.set_editor_property(name, value)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    meshes = [a for a in task.get_objects() if isinstance(a, ue.StaticMesh)]
    require(len(meshes) == 1 and meshes[0].get_path_name().startswith(folder + "/"),
            "Expected one newly imported mesh for " + path.name)
    return meshes[0]


def bake_tree(editor, key, path, proxy, slots, expected, low, folder):
    mesh = load(BASE + f"Imports/{key}/{key}/StaticMeshes/{key}", ue.StaticMesh)
    require(editor.get_lod_count(mesh) in (1, 2), "Unexpected source " + key)
    original = [mesh.get_material(i) for i in range(len(slots))]
    src = import_source(proxy, folder + "/" + key)
    for model in (src, mesh):
        require(tuple(str(s.material_slot_name) for s in model.static_materials) == slots,
                "Unexpected slots on " + model.get_path_name())
    for i, mat in enumerate(original):
        require(mat and API.has_material_usage(mat, NANITE), f"Invalid material {key}/{i}")
        src.set_material(i, mat)

    # Remove the old masked card LOD. Nanite will build the entire hierarchy
    # from the new geometry, with a separate simplified ray-tracing proxy.
    if editor.get_lod_count(mesh) > 1:
        require(editor.remove_lods(mesh), "Cannot remove card LOD on " + key)
    settings = editor.get_nanite_settings(mesh)
    settings.set_editor_property("enabled", True)
    settings.set_editor_property("shape_preservation", ue.NaniteShapePreservation.PRESERVE_AREA)
    settings.set_editor_property("explicit_tangents", False)
    settings.set_editor_property("position_precision", 5)  # 2^-5 cm per step
    settings.set_editor_property("keep_percent_triangles", 1.0)
    settings.set_editor_property("trim_relative_error", 0.0)
    settings.set_editor_property("fallback_target", ue.NaniteFallbackTarget.PERCENT_TRIANGLES)
    settings.set_editor_property("fallback_percent_triangles", 1.0)
    settings.set_editor_property("fallback_relative_error", 0.0)
    mesh.set_editor_property("support_ray_tracing", True)
    # SetLodFromStaticMesh commits the mesh description and triggers its rebuild.
    editor.set_nanite_settings(mesh, settings, False)
    require(editor.set_lod_from_static_mesh(mesh, 0, src, 0, True) == 0,
            "Cannot transfer branch geometry to " + key)
    require(mesh.get_num_triangles(0) == low, "Unexpected proxy size on " + key)
    require(editor.import_nanite_hi_res_mesh(mesh, str(path), False),
            "Cannot import the high resolution mesh for " + key)
    count = mesh.get_num_nanite_triangles()
    require(mesh.has_valid_nanite_data() and mesh.get_editor_property("support_ray_tracing")
            and count == expected and mesh.get_num_triangles(0) == low,
            f"Missing or incomplete clusters on {key} ({count} of {expected})")
    require(editor.get_lod_count(mesh) == 1 and len(mesh.static_materials) == len(slots),
            "Wrong LOD or additional material slot on " + key)
    for i, mat in enumerate(original):
        require(editor.get_lod_material_slot(mesh, 0, i) == i and mesh.get_material(i) == mat
                and editor.is_section_visible_in_ray_tracing_enabled(mesh, 0, i)
                and editor.is_section_cast_shadow_enabled(mesh, 0, i),
                f"Material or RT section {key}/{i}")
    save(mesh)
    ue.log(f"WLG Nanite {key}: {count} triangles, fallback {mesh.get_num_triangles(0)}")
    return count


def bake():
    root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    require((root/".wlg-local-first-person").is_file() and (root/".wlg-bake-crowns").is_file(),
            "Use the dedicated staging project.")
    require(ue.SystemLibrary.get_console_variable_int_value("r.Nanite.ProjectEnabled") == 1,
            "Enable Nanite and restart before baking.")
    jobs = {}
    for key in CROWNS:
        path = root/"ClusterMeshes"/(key + ".glb")
        slots = COMMON + (*ORNAMENTS, "PorchTips") if key == "TaigaFestive" else COMMON
        proxy = path.parent / "Proxy" / path.name
        high, low = incoming(path, slots), incoming(proxy, slots)
        require(0 < low < high, "Check the two meshes for " + key)
        jobs[key] = (path, proxy, slots, high, low)
    report = root/"WLG-Crowns.json"
    report.write_text("{}\n", encoding="utf-8")
    changes = prepare_materials()
    (root/"WLG-Crown-MIC.json").write_text(json.dumps(changes)+"\n", encoding="utf-8")
    editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    folder = "/Game/WLG_ClusterSource_" + uuid.uuid4().hex[:12]
    results = {key: bake_tree(editor, key, *job, folder) for key, job in jobs.items()}
    report.write_text(json.dumps(results, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    bake()

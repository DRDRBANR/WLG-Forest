"""In the local WLG editor, outside Play, use Tools > Execute Python Script.

Import the skinned characters without rebuilding L_Story. Re-running verifies
the previous import, including any local artist edits, without reimporting.
"""
import hashlib
import runpy
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCE = ROOT / "Blender/Cast"
DEST = "/Game/WLG_Story/Cast"
TAG = "WLG_CastSourceSHA256"
CAST = ("Juice", "Irina", "Player", "Ranger")
RANGER_CAMP = {"M_Ranger_Beaver", "M_Ranger_Twill", "M_Ranger_CampFlame",
               "M_Ranger_CampMoss", "M_Ranger_CampBark"}
REQUIRED = {"root", "pelvis", "spine_01", "head", "hand_l", "hand_r"} | {
    f"{finger}_{i:02}_{side}" for side in "lr" for i in (1, 2, 3)
    for finger in ("thumb", "index", "middle", "ring", "pinky")
}


def object_path(name):
    key = f"SK_WLG_{name}"
    return f"{DEST}/{name}/{key}/SkeletalMeshes/{key}.{key}"


def prepare(name):
    path = SOURCE / f"SK_WLG_{name}.glb"
    read = runpy.run_path(str(HERE / "build_meshes.py"))["_read"]
    doc, data = read(path)
    if len(doc["meshes"]) != 1 or len(doc.get("skins", [])) != 1:
        raise ValueError(f"{path}: expected one skinned character")
    bones = [doc["nodes"][i]["name"] for i in doc["skins"][0]["joints"]]
    if len(set(bones)) != len(bones) or REQUIRED.difference(bones):
        raise ValueError(f"{path}: duplicate or missing bones {sorted(REQUIRED.difference(bones))}")
    parts = doc["meshes"][0]["primitives"]
    if any(not {"WEIGHTS_0", "JOINTS_0", "TEXCOORD_0"} <= p["attributes"].keys() for p in parts):
        raise ValueError(f"{path}: missing skin or UVs")
    materials = {m["name"]: m for m in (doc["materials"][p["material"]] for p in parts)}
    if name == "Player" and not {"M_Player_Hands", "M_Player_Wine"} <= materials.keys():
        raise ValueError(f"{path}: missing skin or knit slot")
    if name == "Ranger":
        if not RANGER_CAMP <= materials.keys():
            raise ValueError(f"{path}: missing watch cap or camp material")
        if not {"hearth_a", "hearth_b", "hearth_c"} <= set(bones):
            raise ValueError(f"{path}: missing hearth joints")
    portrait = materials.get(f"M_{name}_Portrait", {}).get("pbrMetallicRoughness", {}).get("baseColorTexture")
    if not portrait:
        raise ValueError(f"{path}: missing portrait texture")
    image = doc["images"][doc["textures"][portrait["index"]]["source"]]
    start = doc["bufferViews"][image["bufferView"]].get("byteOffset", 0)
    if data[start:start+8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path}: expected embedded PNG portrait")
    coords = [doc["accessors"][part["attributes"]["POSITION"]] for part in parts]
    # Interchange GLTFCore ConvertVec3: (X, Y, Z) metres -> (X, Z, Y) cm.
    bounds = [(100 * min(c["min"][i] for c in coords), 100 * max(c["max"][i] for c in coords))
              for i in (0, 2, 1)]
    floor, top = bounds[2]
    if abs(floor) > 2 or not 150 < top < 215:
        raise ValueError(f"{path}: unexpected height or foot pivot {bounds[2]} cm")
    return path, hashlib.sha256(path.read_bytes()).hexdigest(), bounds, len(materials)


def verify(ue, name, mesh, bounds, slots, *, fresh):
    if mesh.get_path_name() != object_path(name) or not mesh.get_editor_property("skeleton"):
        raise RuntimeError(f"{name}: expected skeletal mesh at {object_path(name)}")
    component = ue.SkeletalMeshComponent()
    component.set_skeletal_mesh_asset(mesh)
    missing = sorted(key for key in REQUIRED if component.get_bone_index(key) < 0)
    if missing:
        raise RuntimeError(f"{name}: missing bones {missing}")
    box = mesh.get_imported_bounds()
    for axis, (lower, upper) in zip("xyz", bounds):
        center = getattr(box.origin, axis)
        half = getattr(box.box_extent, axis)
        if max(abs(center-half-lower), abs(center+half-upper)) > 1:
            raise RuntimeError(f"{name}: incorrect size or pivot on {axis}")
    materials = [component.get_material(i) for i in range(component.get_num_materials())]
    if len(materials) != slots or not all(materials):
        raise RuntimeError(f"{name}: incomplete materials")
    editor = ue.MaterialEditingLibrary
    usage = ue.MaterialUsage.MATUSAGE_SKELETAL_MESH
    folder = f"{DEST}/{name}/"
    portrait = False
    for mat in materials:
        # Never change common Interchange parents or other characters' materials.
        if not editor.has_material_usage(mat, usage):
            if fresh and isinstance(mat, ue.MaterialInstanceConstant) and mat.get_path_name().startswith(folder):
                editor.set_material_usage_override(mat, usage, True, True)
            if not editor.has_material_usage(mat, usage):
                raise RuntimeError(f"{mat.get_path_name()}: missing skeletal mesh usage")
        if "Portrait" in mat.get_name():
            # The shader may still be compiling. Read the bound instance parameter.
            if isinstance(mat, ue.MaterialInstanceConstant):
                textures = (editor.get_material_instance_texture_parameter_value(mat, key)
                            for key in editor.get_texture_parameter_names(mat))
            else:
                textures = editor.get_material_used_textures(mat)
            portrait = any(t and t.get_path_name().startswith(folder) for t in textures)
    if name == "Player":
        for key in ("M_Player_Hands", "M_Player_Wine"):
            if not any(key in mat.get_name() for mat in materials):
                raise RuntimeError(f"Missing material {key}")
    if not portrait:
        raise RuntimeError(f"{name}: missing portrait texture on the character")
    ue.log(f"WLG_CAST {mesh.get_path_name()} bones={component.get_num_bones()} materials={slots} "
           f"height={2 * box.box_extent.z:.1f} cm")


def build(names=CAST):
    import unreal as ue

    lib = ue.EditorAssetLibrary
    content = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_content_dir())).resolve()
    # This tree is enumerated by story_install and pinned in StoryAssets.json.
    if content == (ROOT / "Unreal/Content").resolve():
        raise RuntimeError("Open the working project with Open-WLG-Editor.cmd, not Unreal/WLGForest.uproject")
    editor = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    if editor and editor.is_in_play_in_editor():
        raise RuntimeError("Stop Play before importing the characters")
    jobs = {name: prepare(name) for name in names}
    pending = []
    for name, (_, digest, bounds, slots) in jobs.items():
        folder = f"{DEST}/{name}"
        if lib.does_asset_exist(object_path(name)):
            mesh = lib.load_asset(object_path(name))
            if not isinstance(mesh, ue.SkeletalMesh) or lib.get_metadata_tag(mesh, TAG) != digest:
                raise RuntimeError(f"{name}: different or untracked import, local assets preserved in {folder}")
            verify(ue, name, mesh, bounds, slots, fresh=False)
        elif ((lib.does_directory_exist(folder) and lib.list_assets(folder, True, False))
              or any((content / folder.removeprefix("/Game/")).rglob("*.uasset"))):
            raise RuntimeError(f"{name}: incomplete or unrelated assets preserved in {folder}")
        else:
            pending.append(name)

    for name in pending:
        path, digest, bounds, slots = jobs[name]
        folder = f"{DEST}/{name}"
        task = ue.AssetImportTask()
        for field, value in dict(filename=str(path), destination_path=folder, automated=True,
                                 replace_existing=False, save=False).items():
            task.set_editor_property(field, value)
        ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        assets = [lib.load_asset(p) for p in lib.list_assets(folder, True, False)]
        meshes = [a for a in assets if isinstance(a, ue.SkeletalMesh)]
        if len(meshes) != 1 or not all(a and a.get_path_name().startswith(folder + "/") for a in assets):
            raise RuntimeError(f"{name}: expected one skeletal mesh and its dependencies in {folder}")
        mesh = meshes[0]
        if mesh.get_path_name() != object_path(name):
            # Some Interchange presets skip the per-file/type subfolders.
            target = object_path(name).split(".")[0]
            if lib.does_asset_exist(target) or not lib.rename_loaded_asset(mesh, target):
                raise RuntimeError(f"{name}: unable to place new mesh at {target}")
        verify(ue, name, mesh, bounds, slots, fresh=True)
        lib.set_metadata_tag(mesh, TAG, digest)
        if not lib.save_loaded_assets(assets, False):
            raise RuntimeError(f"{name}: failed to save assets in {folder}")
    ue.log(f"WLG_CAST ready: imported {len(pending)}, checked {len(jobs)}")


if __name__ == "__main__":
    build()

"""Import the two animated Chatterers 07 casts in an empty Story bake project."""
from pathlib import Path

import unreal as ue


SOURCE = Path(__file__).resolve().parents[2] / "Design/Exports/LS_Chatters/Art/Chatterers_07/GLB"
DEST = "/Game/WLG_Story/Chatter07"


def build():
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    if not (project / "WLGStoryBake.uproject").is_file():
        raise RuntimeError("Import Chatterers only into a disposable WLGStoryBake project")
    lib = ue.EditorAssetLibrary
    if lib.does_directory_exist(DEST):
        raise RuntimeError("Chatter07 already exists in staging")
    for kind in ("Ember1001", "EmberGold"):
        stem = "SK_" + kind
        source = SOURCE / (stem + ".glb")
        if not source.is_file() or source.read_bytes()[:4] != b"glTF":
            raise ValueError(f"Missing Git LFS model {source}")
        folder = DEST + "/" + kind
        task = ue.AssetImportTask()
        for key, value in dict(filename=str(source), destination_path=folder,
                               automated=True, replace_existing=False, save=False).items():
            task.set_editor_property(key, value)
        ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        assets = [lib.load_asset(p) for p in lib.list_assets(folder, True, False)]
        path = f"{folder}/{stem}/SkeletalMeshes/{stem}"
        mesh = lib.load_asset(path)
        if not isinstance(mesh, ue.SkeletalMesh):
            raise RuntimeError("Missing animated mesh " + stem)
        component = ue.SkeletalMeshComponent()
        component.set_skeletal_mesh_asset(mesh)
        for bone in ("FX_Contact_L", "FX_Contact_R", "FX_Glow"):
            if component.get_bone_index(bone) < 0:
                raise RuntimeError(f"Missing {bone} in {stem}")
        for motion in ("Hover", "Tow", "Gesture", "Guide"):
            clip = lib.load_asset(f"{path}{motion}_{kind}")
            if not isinstance(clip, ue.AnimSequence) or clip.get_play_length() <= 0:
                raise RuntimeError(f"Missing {motion} animation for {stem}")
        mel = ue.MaterialEditingLibrary
        usage = ue.MaterialUsage.MATUSAGE_SKELETAL_MESH
        for index in range(component.get_num_materials()):
            material = component.get_material(index)
            if isinstance(material, ue.MaterialInstanceConstant):
                mel.set_material_usage_override(material, usage, True, True)
            else:
                mel.set_base_material_usage(material, usage, True)
        if not lib.save_loaded_assets(assets, False):
            raise RuntimeError("Cannot save " + stem)
        ue.log(f"WLG_CHATTER07 {stem} saved {len(assets)} assets")

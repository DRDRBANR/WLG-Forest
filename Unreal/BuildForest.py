"""Build a new WLG scene in UE 5.9. Never replace an existing saved map.

Run via File > Execute Python Script inside WLGForest or with the dedicated
Build-World launcher. The editor must have no unsaved changes.
"""
import json
import math
from pathlib import Path
import re
from collections import defaultdict

import unreal as ue


DATA = Path(__file__).resolve().parents[1] / "Data"
DEST = "/Game/WLG_Prototype"
MAP = DEST + "/Maps/L_WinterForest"
ROOT = DATA.parent / "Unreal"
SAVING = ue.EditorLoadingAndSavingUtils
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
LIB = ue.EditorAssetLibrary
ZERO = ue.Vector(0, 0, 0)


def vec(values, factor=1.0):
    x, y, z = (float(n) * factor for n in values)
    if not all(map(math.isfinite, (x, y, z))):
        raise ValueError("Invalid coordinates in placements.json")
    return ue.Vector(x, y, z)


def prepare():
    if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve() != ROOT.resolve():
        raise RuntimeError("Run BuildForest.py in the matching WLGForest.uproject only.")
    if LIB.does_asset_exist(MAP) or (ROOT / "Content/WLG_Prototype/Maps/L_WinterForest.umap").exists():
        raise RuntimeError("WLG: map already exists. Open L_WinterForest. No changes made.")
    if SAVING.get_dirty_map_packages():
        raise RuntimeError("WLG: save the open level first, then run again.")
    src = json.loads((DATA / "placements.json").read_text(encoding="utf-8-sig"))
    for layer in ("details", "festive"):
        src["objects"].extend(json.loads((DATA / (layer+".json")).read_text(encoding="utf-8"))["objects"])
    grouped = defaultdict(list)
    for row in src["objects"]:
        key = row["mesh"]
        if not re.fullmatch(r"[a-zA-Z0-9_]+", key):
            raise ValueError("Invalid asset name: " + repr(key))
        grouped[key].append((vec(row["p"], 100), ue.Rotator(yaw=float(row["yaw"])),
                             vec(row["s"])))
    if len(grouped["Ground"]) != 1:
        raise ValueError("Expected exactly one Ground")
    return grouped, vec(src["start"], 100), float(src["start_yaw"])


def ground_collision(mesh, fresh):
    notice = ("WLG: check Ground in Static Mesh Editor > Collision > "
              "Collision Complexity > Use Complex Collision As Simple. Save this asset.")
    try:
        body = mesh.get_editor_property("body_setup")
        flag = ue.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
        if body.get_editor_property("collision_trace_flag") == flag:
            return
        if fresh:  # Never rewrite a pre-existing, manually imported or edited asset.
            mesh.modify()
            body.set_editor_property("collision_trace_flag", flag)
            if (body.get_editor_property("collision_trace_flag") == flag
                    and LIB.save_loaded_asset(mesh, False)):
                return
    except Exception as exc:
        ue.log_warning("WLG ground collision: " + str(exc))
    raise RuntimeError(notice)


def get_mesh(key):
    folder = DEST + "/" + key
    filename = DATA / "Meshes" / (key + ".glb")
    help_text = (f"WLG: expected one Static Mesh in {folder}. Import {filename.name} "
                 "manually into that folder via Content Browser and run the script "
                 "again in a new Empty Level. Keep one mesh per file.")
    # Interchange may choose its own name or subfolder. Identify the mesh by type.
    existing = LIB.list_assets(folder, True, False) if LIB.does_directory_exist(folder) else []
    fresh = not existing
    if existing:
        found = [LIB.load_asset(path) for path in existing]
    else:
        if not filename.is_file():
            raise FileNotFoundError(str(filename))
        task = ue.AssetImportTask()
        for prop, val in {
            "filename": str(filename), "destination_path": folder,
            "automated": True, "replace_existing": False,
            "save": True
        }.items():
            task.set_editor_property(prop, val)
        try:
            ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            found = list(task.get_objects())
        except Exception as exc:
            raise RuntimeError(f"{help_text} ({exc})") from exc
        if not any(isinstance(asset, ue.StaticMesh) for asset in found):
            found = [LIB.load_asset(p) for p in LIB.list_assets(folder, True, False)]
    meshes = [a for a in found if isinstance(a, ue.StaticMesh)]
    if len(meshes) != 1:
        raise RuntimeError(help_text)
    mesh = meshes[0]
    ue.log("WLG: mesh " + key + " " + mesh.get_path_name())
    if not mesh.get_path_name().startswith(folder + "/"):
        raise RuntimeError(help_text)
    if key == "Ground":
        ground_collision(mesh, fresh)
    return mesh


def spawn(cls, label, pos=ZERO, rot=None):
    if rot is None:
        rot = ue.Rotator()
    actor = ACTORS.spawn_actor_from_class(cls, pos, rot)
    if actor is None:
        raise RuntimeError("Cannot create WLG_" + label)
    actor.set_actor_label("WLG_" + label)
    return actor


def populate(key, mesh, group):
    if len(group) == 1:
        loc, rot, scale = group[0]
        actor = spawn(ue.StaticMeshActor, key, loc, rot)
        comp = actor.static_mesh_component
        comp.set_static_mesh(mesh)
        actor.set_actor_scale3d(scale)
        if key in ("Ground", "Cabin", "Mill"):
            comp.set_collision_profile_name("BlockAll")
        elif key.startswith("F_") or key in ("Sled", "SkyDome"):
            # A StaticMeshActor otherwise reapplies its mesh's profile on reload.
            comp.set_collision_profile_name("NoCollision")
            actor.set_actor_enable_collision(False)
        return comp

    # Use editor-owned components so instances persist when the level is reopened.
    actor = spawn(ue.Actor, key)
    subsystem = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
    api = ue.SubobjectDataBlueprintFunctionLibrary
    root = subsystem.k2_gather_subobject_data_for_instance(actor)[0]
    kind = (ue.HierarchicalInstancedStaticMeshComponent if len(group) >= 50
            else ue.InstancedStaticMeshComponent)
    handle, err = subsystem.add_new_subobject(
        ue.AddNewSubobjectParams(parent_handle=root, new_class=kind))
    if not api.is_handle_valid(handle):
        raise RuntimeError(f"WLG {key}: {err}")
    comp = api.get_associated_object(api.get_data(handle))
    if not isinstance(comp, ue.InstancedStaticMeshComponent):
        comp = actor.get_component_by_class(kind)
    if comp is None:
        raise RuntimeError("Cannot resolve component for " + key)
    comp.modify()
    comp.set_static_mesh(mesh)
    # A default convex hull around foliage would block the whole canopy.
    if key.startswith(("Fir", "Pine", "D_", "F_")):
        comp.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    if key in ("D_Hare", "D_Reeds"):
        comp.set_cast_shadow(False)
    if key.startswith("D_") and key not in ("D_Waypost", "D_Fence", "D_Fallen"):
        end = 4800 if key in ("D_Hare", "D_Reeds") else 8400
        comp.set_cull_distances(end-700, end)
    transforms = [ue.Transform(location=p, rotation=r, scale=s) for p, r, s in group]
    comp.add_instances(transforms, False, True, False)
    if comp.get_instance_count() != len(group):
        raise RuntimeError("Incomplete instance batch: " + key)
    return comp


def lamps_material(meshes):
    # Reuse a single warm emitter for tiny bulbs, windows and trail lanterns.
    path = DEST + "/Common/M_WarmGlass"
    mat = LIB.load_asset(path) if LIB.does_asset_exist(path) else None
    if not mat:
        mat = ue.AssetToolsHelpers.get_asset_tools().create_asset(
            "M_WarmGlass", DEST + "/Common", ue.Material, ue.MaterialFactoryNew())
        if not mat:
            raise RuntimeError("Could not create warm glass")
        lib = ue.MaterialEditingLibrary
        node = lib.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, -380, 0)
        node.set_editor_property("constant", ue.LinearColor(5.2, 1.77, .31, 1.))
        if not lib.connect_material_property(node, "", ue.MaterialProperty.MP_EMISSIVE_COLOR):
            raise RuntimeError("No emissive connection")
        lib.recompile_material(mat)
        LIB.save_loaded_asset(mat, False)
    return mat


def light_point(label, p, intensity, radius):
    light = spawn(ue.PointLight, label, p)
    comp = light.get_component_by_class(ue.PointLightComponent)
    comp.set_mobility(ue.ComponentMobility.MOVABLE)
    comp.set_light_color(ue.LinearColor(1.0, 0.39, 0.125, 1))
    comp.set_cast_shadows(False)
    comp.set_attenuation_radius(float(radius))
    comp.set_intensity(float(intensity))
    comp.set_editor_property("max_draw_distance", 5200.0)
    comp.set_editor_property("max_distance_fade_range", 1100.0)


def lighting(groups):
    sun = spawn(ue.DirectionalLight, "WinterSun", ue.Vector(0, 0, 3000),
                ue.Rotator(pitch=-12, yaw=133))
    dc = sun.get_component_by_class(ue.DirectionalLightComponent)
    dc.set_mobility(ue.ComponentMobility.MOVABLE)
    dc.set_intensity(5.5)
    dc.set_light_color(ue.LinearColor(1.0, .736, .54, 1.0))
    dc.set_editor_property("atmosphere_sun_light", True)
    dc.set_editor_property("dynamic_shadow_distance_movable_light", 8800.)
    spawn(ue.SkyAtmosphere, "Sky")
    fog = spawn(ue.ExponentialHeightFog, "DistantHaze")
    fc = fog.get_component_by_class(ue.ExponentialHeightFogComponent)
    fc.set_editor_property("fog_density", 0.025)
    fc.set_editor_property("start_distance", 1450.0)
    sky = spawn(ue.SkyLight, "Ambient", ue.Vector(0, 0, 5000))
    sc = sky.get_component_by_class(ue.SkyLightComponent)
    sc.set_mobility(ue.ComponentMobility.MOVABLE)
    sc.set_intensity(1.55)
    if hasattr(sc, "recapture_sky"):
        sc.recapture_sky()
    for i, (p, r, scale) in enumerate(groups["Marker"]):
        light_point("Path_%02d" % (i+1), ue.Vector(p.x, p.y, p.z + 233), 115., 490.)
    for label, p, power, radius in [
        ("Porch", (-10810, -3800, 505), 165, 630),
        ("Star", (-10705, -4116, 425), 82, 395),
        ("MillYard", (9920, 4600, 1410), 180, 640)]:
        light_point(label, vec(p), power, radius)


def trunks(groups):
    # Narrow invisible cylinders block trunks while letting players pass below branches.
    shapes = []
    for key, group in groups.items():
        if key.startswith(("Fir", "Pine")):
            for p, r, scale in group:
                shapes.append((ue.Vector(p.x, p.y, p.z+115), r, ue.Vector(
                    max(0.13, .33*scale.x), max(.13, .33*scale.y), 3.25)))
    proxy = LIB.load_asset("/Engine/BasicShapes/Cylinder.Cylinder")
    if shapes and proxy:
        comp = populate("TrunkCollision", proxy, shapes)
        comp.set_visibility(False, True)
        comp.set_hidden_in_game(True)
        comp.set_cast_shadow(False)
        comp.set_collision_profile_name("BlockAll")


def build():
    groups, start, yaw = prepare()
    ue.log("WLG: preparing %d groups" % len(groups))
    meshes = {key: get_mesh(key) for key in groups}
    size = meshes["Ground"].get_bounds().box_extent
    ue.log("WLG: terrain extent " + str(size))
    if abs(size.x-19200)>30 or abs(size.y-16000)>30:
        raise RuntimeError("Unexpected landscape axes/scale. Check the glTF import settings.")
    glow = lamps_material(meshes)
    world = SAVING.new_blank_map(False)
    if world is None:
        raise RuntimeError("Cannot create new empty map")
    emission_count = 0
    for key, group in groups.items():
        ue.log("WLG: placing %s x%d" % (key, len(group)))
        comp = populate(key, meshes[key], group)
        for i, slot in enumerate(comp.get_material_slot_names()):
            material = comp.get_material(i)
            if "lamp" in (str(slot) + (material.get_name() if material else "")).lower():
                comp.set_material(i, glow)
                emission_count += 1
    trunks(groups)
    spawn(ue.PlayerStart, "Start", start, ue.Rotator(yaw=yaw))
    lighting(groups)
    ACTORS.set_selected_level_actors([])
    ue.get_editor_subsystem(ue.UnrealEditorSubsystem).set_level_viewport_camera_info(
        ue.Vector(-9860, -3470, 424), ue.Rotator(pitch=4, yaw=-160))
    LIB.make_directory(DEST + "/Maps")
    if not SAVING.save_map(world, MAP):
        raise RuntimeError("WLG: level save failed.")
    ue.log("WLG: SAVED %s; %d placements; %d meshes; %d warm slots." %
           (MAP, sum(map(len, groups.values())), len(groups), emission_count))


if __name__ != 'wlg_shared':
    build()

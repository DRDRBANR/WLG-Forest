"""WLG forest preview • UE 5.9 editor only. Execute this file in a new Empty Level.

Requires Python Editor Script Plugin, Editor Scripting Utilities and the built-in
Interchange GLB importer. Writes new assets only. The level is NOT auto-saved.
"""

import json
import math
from pathlib import Path
import re
from collections import defaultdict

import unreal as ue


DATA = Path(__file__).resolve().parents[1] / "Data"
DEST = "/Game/WLG_Prototype"
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
LIB = ue.EditorAssetLibrary
ZERO = ue.Vector(0, 0, 0)


def vec(values, factor=1.0):
    x, y, z = (float(n) * factor for n in values)
    if not all(map(math.isfinite, (x, y, z))):
        raise ValueError("Invalid coordinates in placements.json")
    return ue.Vector(x, y, z)


def prepare():
    # Ignore only engine-owned infrastructure that may be present in an empty map.
    occupied = [a.get_actor_label() for a in ACTORS.get_all_level_actors()
                if a.get_class().get_name() not in
                ("WorldSettings", "Brush", "DefaultPhysicsVolume", "LevelScriptActor")]
    if occupied:
        raise RuntimeError("WLG: use File > New Level > Empty Level. Found: "
                           + ", ".join(occupied[:4]))
    src = json.loads((DATA / "placements.json").read_text(encoding="utf-8-sig"))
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
    ue.log_warning(notice)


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
        if key == "Ground":
            comp.set_collision_profile_name("BlockAll")
        return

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
    if key.startswith(("Fir", "Pine")):
        comp.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    transforms = [ue.Transform(location=p, rotation=r, scale=s) for p, r, s in group]
    comp.add_instances(transforms, False, True, False)
    if comp.get_instance_count() != len(group):
        raise RuntimeError("Incomplete instance batch: " + key)


def lighting():
    sun = spawn(ue.DirectionalLight, "WinterSun", ue.Vector(0, 0, 3000),
                ue.Rotator(pitch=-16, yaw=133))
    dc = sun.get_component_by_class(ue.DirectionalLightComponent)
    dc.set_mobility(ue.ComponentMobility.MOVABLE)
    dc.set_intensity(6.0)
    dc.set_light_color(ue.LinearColor(1.0, 0.81, 0.68, 1.0))
    dc.set_editor_property("atmosphere_sun_light", True)
    spawn(ue.SkyAtmosphere, "Sky")
    fog = spawn(ue.ExponentialHeightFog, "DistantHaze")
    fc = fog.get_component_by_class(ue.ExponentialHeightFogComponent)
    fc.set_editor_property("fog_density", 0.009)
    fc.set_editor_property("start_distance", 1200.0)
    sky = spawn(ue.SkyLight, "Ambient", ue.Vector(0, 0, 5000))
    sc = sky.get_component_by_class(ue.SkyLightComponent)
    sc.set_mobility(ue.ComponentMobility.MOVABLE)
    sc.set_intensity(1.4)
    if hasattr(sc, "recapture_sky"):
        sc.recapture_sky()


def build():
    groups, start, yaw = prepare()
    # Preflight/import all GLBs before touching the map. No partial scene on import error.
    meshes = {key: get_mesh(key) for key in groups}
    with ue.ScopedEditorTransaction("Build WLG Forest"):
        for key, group in groups.items():
            populate(key, meshes[key], group)
        spawn(ue.PlayerStart, "Start", start, ue.Rotator(yaw=yaw))
        lighting()
    ACTORS.set_selected_level_actors([])
    ue.get_editor_subsystem(ue.UnrealEditorSubsystem).set_level_viewport_camera_info(
        start, ue.Rotator(pitch=-5, yaw=yaw))
    ue.log(f"WLG: {sum(map(len, groups.values()))} placements, {len(groups)} mesh types. "
           "Inspect the level and use File > Save Current Level As.")


build()

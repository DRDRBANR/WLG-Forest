"""Run via Execute Python Script after reopening the generated map. Read-only."""
import json
import math
from pathlib import Path
import unreal as ue


def require(condition, reason):
    if not condition:
        raise RuntimeError("WLG check: " + reason)


def check(world):
    data = Path(__file__).resolve().parents[1] / "Data" / "Boreal"
    name = world.get_name().removeprefix("L_")
    layout = data / ("Layout_" + name + ".json")
    require(layout.is_file(), "Open a generated level with its named layout.")
    doc = json.loads(layout.read_text(encoding="utf-8-sig"))
    level = "L_" + doc["level"]
    require(world.get_name() == level, "Open " + level + " for the current Layout.json.")
    actors = ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor)
    labels = {a.get_actor_label(): a for a in actors}
    starts = [a for a in actors if isinstance(a, ue.PlayerStart)]
    require(len(starts) == 1, "Expected one PlayerStart.")
    start = starts[0].get_actor_location()
    require(all(abs(a - b * 100) < 1 for a, b in zip((start.x, start.y, start.z), doc["start"])),
            "Start moved away from the porch.")
    fog = labels["WLG_BlueHaze"].get_component_by_class(ue.ExponentialHeightFogComponent)
    cutoff = fog.get_editor_property("fog_cutoff_distance")
    require(51000. < cutoff < 150000., "Fog cutoff must be beyond the forest and inside the sky dome.")
    sky = labels["WLG_SkyDome"]
    comp = sky.static_mesh_component
    require(not sky.get_actor_enable_collision(), "The sky actor can collide.")
    require(str(comp.get_collision_profile_name()) == "NoCollision" and
            not comp.get_editor_property("use_default_collision"), "Sky profile can revert on load.")
    meshes = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    require(meshes.get_convex_collision_count(comp.static_mesh) == 0 and
            meshes.get_simple_collision_count(comp.static_mesh) == 0, "Solid sky hull found.")
    require(not meshes.get_nanite_settings(comp.static_mesh).get_editor_property("enabled") and
            meshes.get_lod_build_settings(comp.static_mesh, 0).get_editor_property("use_full_precision_u_vs"),
            "The sky mesh lost its high precision UVs or uses a fallback mesh.")
    for key, count in doc["counts"].items():
        obj = labels["WLG_" + key]
        if count > 1:
            batch = obj.get_component_by_class(ue.InstancedStaticMeshComponent)
            require(batch and batch.get_instance_count() == count, "Missing instances in " + key)
    # Every layout group must get the same crown regardless of its distance
    # to the trail. Old scene labels survive as addresses for custom layouts.
    require("WLG_SnowBank" not in labels and "SnowBank" not in doc["counts"],
            "Found separate snow banks instead of the continuous terrain.")
    require(not any(k.startswith("WLG_Bough") for k in labels), "Old branch overlay is still present.")
    require(labels["WLG_Ground"].static_mesh_component.static_mesh.get_num_triangles(0) == 245760,
            "The continuous metre-grid terrain was simplified.")
    # Both profiles share the maps. A mixed installation must fail inspection.
    dense = (ue.SystemLibrary.get_console_variable_int_value("r.Nanite.ProjectEnabled") == 1)

    def check_spatial(comp, kind):
        mesh = comp.static_mesh
        require(meshes.get_lod_count(mesh) == 1 and mesh.has_valid_nanite_data()
                and mesh.get_num_nanite_triangles() > 100000,
                f"Old Nanite or card model for {kind}")
        require(not comp.get_editor_property("disallow_nanite")
                and comp.get_editor_property("visible_in_ray_tracing")
                and mesh.get_editor_property("support_ray_tracing"), f"Hidden crown {kind}")
        slot = mesh.get_material_index("TaigaNeedle")
        material = comp.get_material(slot)
        require(slot == 1 and material.get_name() == "M_TaigaNeedle"
                and material.get_editor_property("blend_mode") == ue.BlendMode.BLEND_OPAQUE
                and material.get_editor_property("two_sided")
                and ue.MaterialEditingLibrary.has_material_usage(material,ue.MaterialUsage.MATUSAGE_NANITE),
                f"Unexpected leaf cards on {kind}")

    tree_count = 0
    for kind, prefix in (("TaigaFir", "Fir"), ("TaigaPine", "Pine"), ("TaigaYoung", "YoungFir")):
        total = 0
        for key, amount in doc["counts"].items():
            if not key.startswith(prefix):
                continue
            obj = labels["WLG_" + key]
            comp = obj.get_component_by_class(ue.StaticMeshComponent)
            model = comp.static_mesh
            require(model.get_name() == kind, "Old tree in " + key)
            if dense:
                check_spatial(comp, kind)
            else:
                require(meshes.get_lod_count(model) == 2,
                        "Old or incomplete tree in " + key)
                require(model.get_num_triangles(0) > model.get_num_triangles(1) > 160,
                        "Missing reduced canopy for " + key)
                for lod in (0, 1):
                    slot = meshes.get_lod_material_slot(model, lod, 1)
                    mat = comp.get_material(slot)
                    require(mat.get_name() == "M_TaigaNeedle" and mat.get_editor_property("two_sided")
                            and mat.get_editor_property("blend_mode") == ue.BlendMode.BLEND_MASKED,
                            f"Needle material missing from {key} LOD {lod}.")
            total += amount
        if not total:
            continue
        tree_count += total
        detail = labels["WLG_" + kind + "Tips"].get_component_by_class(ue.StaticMeshComponent)
        require(detail.static_mesh.get_name() == kind + "Tips" and not detail.get_owner().get_actor_enable_collision(),
                "Wrong close-up model for " + kind)
        if total > 1:
            require(detail.get_instance_count() == total and
                    detail.get_editor_property("instance_end_cull_distance") == int(100 * doc["needle_range"]),
                    "Missing or uncapped shoots on " + kind)
    festive = labels["WLG_F_NewYearTree"].static_mesh_component
    require(festive.static_mesh.get_name() == "TaigaFestive" and
            festive.get_material(festive.static_mesh.get_material_index("Lamp")).get_name() == "M_Bulb",
            "Porch spruce or its lights are missing.")
    if dense:
        check_spatial(festive, "TaigaFestive")
    lamps = [a.get_component_by_class(ue.PointLightComponent) for a in actors if isinstance(a, ue.PointLight)]
    story_lights = sum(light.get_owner().actor_has_tag("WLG_Story") for light in lamps)
    require(len(lamps) - story_lights == doc["counts"].get("Marker", 0) + 5, "Missing light sources.")
    for light in lamps:
        require(light.get_editor_property("specular_scale") == 0 and
                0 < light.get_editor_property("max_distance_fade_range") < light.get_editor_property("max_draw_distance"),
                "Specular flash or hard cut on a point light.")

    def sweep(a, b, expected):
        # Match the character's simple collision query. Visibility rays miss initial overlaps.
        hit = ue.SystemLibrary.capsule_trace_single_by_profile(
            world, a, b, 40., 96., "Pawn", False, starts, ue.DrawDebugTrace.NONE, True)
        require(hit is not None, f"No hit on {expected} at {a}.")
        result = hit.to_tuple()
        blocking, overlap, point, normal, actor = result[0], result[1], result[5], result[7], result[9]
        actual = actor.get_actor_label() if actor else "none"
        require(blocking and not overlap and actual in (expected if isinstance(expected, tuple) else (expected,)),
                f"Expected {expected} at {a}, hit {actual}, initial overlap={overlap}.")
        return point, normal

    point, normal = sweep(start, start - ue.Vector(0, 0, 500), "WLG_Ground")
    require(abs(point.z - doc["cabin"]["floor"] * 100) < 2 and normal.z > .99, "Uneven start.")
    lake = doc["lake"]
    cx, cy = lake["xy"]
    sx, sy = lake["scale"]
    water = lake["water"] * 100
    for ox, oy in ((0, 0), (-34, 0), (34, 0), (0, -24), (0, 24)):
        p = ue.Vector((cx + sx * ox) * 100, (cy + sy * oy) * 100, water + 180)
        point, normal = sweep(p, p - ue.Vector(0, 0, 400), "WLG_Lake")
        require(abs(point.z - water) < 1 and normal.z > .99, f"Bad ice at {point}.")
    nodes = 0
    for path in doc["paths"]:
        for x, y, z in path:
            p = ue.Vector(x * 100, y * 100, z * 100 + 180)
            # The mill's last stretch of path lie on a 28 cm timber doorstep.
            near_step = math.dist((x, y), doc["mill"]["xy"]) < 9.1
            floor = ("WLG_Ground", "WLG_Mill") if near_step else "WLG_Ground"
            point, normal = sweep(p, p - ue.Vector(0, 0, 400), floor)
            require(abs(point.z - z * 100) < (30 if near_step else 27) and normal.z > .71,
                    f"Unexpected floor at {point}.")
            nodes += 1
    for side, x, y in (("West", -18800, 0), ("East", 18800, 0),
                       ("South", 0, -15600), ("North", 0, 15600)):
        sweep(ue.Vector(x * .97, y * .97, 4300), ue.Vector(x * 1.03, y * 1.03, 4300),
              "WLG_Edge" + side)
    ue.log(f"WLG: PASS {level}. Sky, {tree_count} trees with shoots, {len(lamps)} lights, porch, 5 ice samples, {nodes} trail points, 4 edges.")


if __name__ == "__main__":
    check(ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world())

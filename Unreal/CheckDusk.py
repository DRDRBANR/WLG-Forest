"""Run via Execute Python Script after reopening L_BlueHour. Does not edit the map."""
import unreal as ue


def require(condition, reason):
    if not condition:
        raise RuntimeError("WLG collision check: " + reason)


def check(world):
    require(world.get_name().endswith("L_BlueHour"), "Open L_BlueHour first.")
    actors = ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor)
    starts = [a for a in actors if isinstance(a, ue.PlayerStart)]
    require(len(starts) == 1, "Expected one PlayerStart.")
    start = starts[0].get_actor_location()
    require(abs(start.x + 10600) < 1 and abs(start.y + 3800) < 1, "Start moved away from the porch.")
    sky = next(a for a in actors if a.get_actor_label() == "WLG_SkyDome")
    comp = sky.static_mesh_component
    require(not sky.get_actor_enable_collision(), "The sky actor can collide.")
    require(str(comp.get_collision_profile_name()) == "NoCollision" and
            not comp.get_editor_property("use_default_collision"), "Sky profile can revert on load.")
    meshes = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    require(meshes.get_convex_collision_count(comp.static_mesh) == 0 and
            meshes.get_simple_collision_count(comp.static_mesh) == 0, "Solid sky hull found.")

    def sweep(a, b, expected):
        # A complex visibility ray missed the original bug. Match the simple
        # collision query used by a walking character and check initial overlap.
        hit = ue.SystemLibrary.capsule_trace_single_by_profile(
            world, a, b, 40., 96., "Pawn", False, starts, ue.DrawDebugTrace.NONE, True)
        require(hit is not None, "No hit on " + expected)
        result = hit.to_tuple()
        blocking, overlap, point, normal, actor = result[0], result[1], result[5], result[7], result[9]
        actual = actor.get_actor_label() if actor else "none"
        require(blocking and not overlap and actual == expected,
                f"Expected {expected}, hit {actual}, initial overlap={overlap}.")
        return point, normal

    for p, height in ((start, 240.), (ue.Vector(0, 0, 180), 0.),
                      (ue.Vector(9800, 4600, 1300), 1060.)):
        point, normal = sweep(p, p - ue.Vector(0, 0, 600), "WLG_Ground")
        require(abs(point.z - height) < 2 and normal.z > .71, f"Unexpected floor at {point}.")

    for side, x, y in (("West", -18800, 0), ("East", 18800, 0),
                       ("South", 0, -15600), ("North", 0, 15600)):
        # Probe above treetops so the test is independent of tree placement.
        sweep(ue.Vector(x * .97, y * .97, 4300), ue.Vector(x * 1.03, y * 1.03, 4300),
              "WLG_Edge" + side)
    ue.log("WLG: PASS. Sky, porch, lake, mill and all four map edges.")


if __name__ == "__main__":
    check(ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world())

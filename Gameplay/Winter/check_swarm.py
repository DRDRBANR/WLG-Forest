"""Read-only rig checks for a running L_Story Play session after the crossing."""
import math
import unreal as ue


def require(ok, message):
    if not ok:
        raise RuntimeError("WLG swarm: " + message)


def check(world):
    require(world is not None, "start Play in L_Story")
    rigs = ue.GameplayStatics.get_all_actors_with_tag(world, "WLG_Swarm")
    require(len(rigs) == 1, "expected one travelling sled after the portal")
    rig = rigs[0]

    def group(tag, expected, visible=True):
        items = rig.get_components_by_tag(ue.MeshComponent, "WLG_" + tag)
        require(len(items) == expected, tag + " count")
        for item in items:
            require(item.get_collision_enabled() == ue.CollisionEnabled.NO_COLLISION, tag + " blocks the player")
            if visible:
                require(item.is_visible(), tag + " is hidden")
        return items

    def xyz(v):
        return v.x, v.y, v.z

    sled, = group("Sled", 1)
    forward = xyz(sled.get_forward_vector())
    pullers = group("Puller", 6)
    cords = group("Tether", 6, False) + group("SecondGrip", 6, False)
    attached = rig.actor_has_tag("WLG_Harnessed")
    for flyer in pullers:
        require(isinstance(flyer, ue.SkeletalMeshComponent), "missing puller mesh")
        require(flyer.is_playing(), "puller animation stopped")
        dot = sum(a*b for a, b in zip(forward, xyz(flyer.get_forward_vector())))
        if attached:
            require(dot < -.45, "a puller has turned away from the sled")
    scale = sled.get_world_scale()
    require(abs(scale.x-1.32)<.001, "unexpected FT95 size")
    hitch = xyz(sled.get_world_location()+sled.get_forward_vector()*(103.3*scale.x)
                +sled.get_up_vector()*(21.7*scale.z))
    complete = 0
    for index, cord in enumerate(cords):
        if not cord.is_visible():
            continue
        centre = xyz(cord.get_world_location())
        axis = xyz(cord.get_up_vector())
        half = 50 * cord.get_world_scale().z
        base = tuple(p - v*half for p, v in zip(centre, axis))
        # During pickup each thread grows from the hand to the drawbar.
        if math.dist(hitch, base) < .1:
            complete += 1
        end = tuple(p + v*half for p, v in zip(centre, axis))
        socket = "FX_Contact_L" if index < 6 else "FX_Contact_R"
        grip = xyz(pullers[index % 6].get_socket_location(socket))
        require(math.dist(grip, end) < 1., "a tether is detached from " + socket)
    if attached:
        require(complete == len(cords), "a tether is detached from FX_Tow")
    group("Escort", 13, False)
    rider, = group("Rider", 1)
    require(isinstance(rider, ue.SkeletalMeshComponent) and rider.is_playing(), "missing animated 1001")
    group("Scout", 13, False)
    stars, = rig.get_components_by_tag(ue.InstancedStaticMeshComponent, "WLG_Glow")
    require(stars.get_instance_count()==288+38, "missing sparks")
    trails, = rig.get_components_by_tag(ue.InstancedStaticMeshComponent, "WLG_Trails")
    require(trails.get_instance_count()==38*(12+4), "missing trails")
    road = rig.get_component_by_class(ue.SplineComponent)
    require(road and road.get_number_of_spline_points()>1, "missing road")
    joined = sum(bool(c.is_visible()) for c in group("Violet", 6, False))
    require(joined in (0, 6), "partial merge")
    ue.log(f"WLG_SWARM_CHECK PASS pullers=6 threads={complete} violet={joined}")


if __name__ == "__main__":
    check(ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_game_world())
